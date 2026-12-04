import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.code_intelligence.engine import CodeIntelligenceEngine


def test_day2_api_endpoints_and_validation(client: TestClient, test_workspace: Path) -> None:
    resp = client.post(
        "/api/repositories/analyze",
        json={"url": "https://github.com/octocat/Hello-World"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["code_analysis_status"] == "completed"
    assert body["dependency_status"] == "completed"
    repo_id = body["repository_id"]

    # 1. GET /code
    code_resp = client.get(f"/api/repositories/{repo_id}/code?limit=10&offset=0")
    assert code_resp.status_code == 200
    code_data = code_resp.json()
    assert code_data["status"] == "completed"
    assert code_data["total"] >= 1

    # Invalid sort_by -> 422
    bad_sort = client.get(f"/api/repositories/{repo_id}/code?sort_by=bad")
    assert bad_sort.status_code == 422
    assert "error" in bad_sort.json()

    # 2. GET /code/file
    file_resp = client.get(f"/api/repositories/{repo_id}/code/file?path=app.py")
    assert file_resp.status_code == 200
    assert file_resp.json()["language"] == "Python"

    # Unsupported language -> 200 with unsupported_language
    css_resp = client.get(f"/api/repositories/{repo_id}/code/file?path=styles.css")
    assert css_resp.status_code == 200
    assert css_resp.json()["parse_status"] == "unsupported_language"

    # Invalid path -> 400 INVALID_PATH
    for bad_path in ("../secret", "/etc/passwd", "a\\b", ""):
        inv = client.get(f"/api/repositories/{repo_id}/code/file?path={bad_path}")
        assert inv.status_code == 400
        assert inv.json()["error"]["code"] == "INVALID_PATH"

    # Missing file -> 404 FILE_NOT_FOUND
    missing = client.get(f"/api/repositories/{repo_id}/code/file?path=nope.py")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "FILE_NOT_FOUND"

    # 3. GET /dependencies/summary
    dep_sum = client.get(f"/api/repositories/{repo_id}/dependencies/summary")
    assert dep_sum.status_code == 200

    # 4. GET /dependencies/graph
    graph = client.get(f"/api/repositories/{repo_id}/dependencies/graph?include_isolated=true")
    assert graph.status_code == 200
    assert graph.json()["shown_nodes"] >= 1

    # 5. GET /dependencies/file/dependencies & dependents
    f_deps = client.get(
        f"/api/repositories/{repo_id}/dependencies/file/dependencies?path=app.py"
    )
    assert f_deps.status_code == 200
    f_depts = client.get(
        f"/api/repositories/{repo_id}/dependencies/file/dependents?path=app.py"
    )
    assert f_depts.status_code == 200

    # No workspace path leaked
    assert str(test_workspace) not in json.dumps(code_data)
    assert list(test_workspace.iterdir()) == []


def test_day2_failure_isolation(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*_args, **_kwargs):
        raise RuntimeError("simulated tree-sitter crash")

    monkeypatch.setattr(CodeIntelligenceEngine, "analyze", boom)
    resp = client.post(
        "/api/repositories/analyze",
        json={"url": "https://github.com/octocat/Hello-World"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["code_analysis_status"] == "failed"
    assert body["dependency_status"] == "disabled"
    assert any("Code intelligence analysis failed" in w for w in body["warnings"])

    repo_id = body["repository_id"]
    # Day 1 endpoints still work
    assert client.get(f"/api/repositories/{repo_id}/metrics").status_code == 200
    # Day 2 endpoint returns 409 CODE_ANALYSIS_UNAVAILABLE
    code_resp = client.get(f"/api/repositories/{repo_id}/code")
    assert code_resp.status_code == 409
    assert code_resp.json()["error"]["code"] == "CODE_ANALYSIS_UNAVAILABLE"


@pytest.mark.network
def test_live_repodna_repo(tmp_path: Path) -> None:
    settings = Settings(WORKSPACE_DIR=tmp_path / "ws")
    app = create_app(settings=settings)
    with TestClient(app) as c:
        resp = c.post(
            "/api/repositories/analyze",
            json={"url": "https://github.com/melvin93-glich/RepoDNA"},
        )
        assert resp.status_code == 200
        repo_id = resp.json()["repository_id"]
        summary = c.get(f"/api/repositories/{repo_id}/code").json()["summary"]
        langs = {item["language"] for item in summary["by_language"]}
        assert "Python" in langs
        assert "TypeScript" in langs
