import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_cloner
from app.core.config import Settings
from app.core.errors import RepositoryInaccessible
from app.main import create_app
from tests.conftest import FakeCloner


def test_health(client: TestClient) -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "version" in data


def test_analyze_and_get_endpoints(client: TestClient, test_workspace: Path) -> None:
    resp = client.post(
        "/api/repositories/analyze",
        json={"url": "https://github.com/octocat/Hello-World"},
    )
    assert resp.status_code == 200
    body = resp.json()
    repo_id = body["repository_id"]
    assert body["status"] == "completed"
    assert body["owner"] == "octocat"
    assert body["repo"] == "Hello-World"

    # Workspace must be cleaned up
    assert list(test_workspace.iterdir()) == []

    # Detail
    detail = client.get(f"/api/repositories/{repo_id}")
    assert detail.status_code == 200
    assert detail.json()["history_available"] is True

    # Files with pagination & sorting
    files_resp = client.get(
        f"/api/repositories/{repo_id}/files?limit=2&offset=0&sort_by=code_lines&order=desc"
    )
    assert files_resp.status_code == 200
    files_data = files_resp.json()
    assert files_data["total"] == 4
    assert len(files_data["items"]) == 2

    # Invalid sort_by -> 422 with error envelope
    bad_sort = client.get(f"/api/repositories/{repo_id}/files?sort_by=invalid_col")
    assert bad_sort.status_code == 422
    assert "error" in bad_sort.json()

    # History
    hist_resp = client.get(f"/api/repositories/{repo_id}/history")
    assert hist_resp.status_code == 200
    assert hist_resp.json()["total_commits"] == 4

    # Metrics
    metrics_resp = client.get(f"/api/repositories/{repo_id}/metrics")
    assert metrics_resp.status_code == 200
    metrics_json = json.dumps(metrics_resp.json())
    assert str(test_workspace) not in metrics_json


def test_invalid_url_returns_400(client: TestClient) -> None:
    resp = client.post("/api/repositories/analyze", json={"url": "https://gitlab.com/a/b"})
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "INVALID_URL"


def test_unknown_repository_id_returns_404(client: TestClient) -> None:
    resp = client.get("/api/repositories/0123456789abcdef0123456789abcdef")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "REPOSITORY_NOT_FOUND"


def test_inaccessible_repo_returns_404_and_cleans_workspace(
    sample_git_repo: Path, test_workspace: Path
) -> None:
    settings = Settings(WORKSPACE_DIR=test_workspace, RETAIN_CLONE_SECONDS=0)
    app = create_app(settings=settings)
    app.dependency_overrides[get_cloner] = lambda: FakeCloner(
        sample_git_repo, error=RepositoryInaccessible()
    )
    with TestClient(app) as c:
        resp = c.post(
            "/api/repositories/analyze",
            json={"url": "https://github.com/octocat/does-not-exist"},
        )
        assert resp.status_code == 404
        assert resp.json()["error"]["code"] == "REPOSITORY_INACCESSIBLE"
    assert list(test_workspace.iterdir()) == []


@pytest.mark.network
def test_live_clone_public_repo(tmp_path: Path) -> None:
    settings = Settings(WORKSPACE_DIR=tmp_path / "ws")
    app = create_app(settings=settings)
    with TestClient(app) as c:
        resp = c.post(
            "/api/repositories/analyze",
            json={"url": "https://github.com/octocat/Hello-World"},
        )
        assert resp.status_code == 200
        assert resp.json()["owner"] == "octocat"
