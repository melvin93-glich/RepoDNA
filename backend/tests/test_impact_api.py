import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from git import Actor, Repo

from app.api.dependencies import get_cloner
from app.core.config import Settings
from app.main import create_app
from app.services.snapshot import SnapshotAnalyzer
from tests.conftest import FakeCloner


def _build_impact_fixture_repo(tmp_path: Path) -> tuple[Path, dict[str, str]]:
    repo_dir = tmp_path / "impact_repo"
    repo_dir.mkdir()
    repo = Repo.init(repo_dir)
    actor = Actor("Dev", "dev@example.com")

    # c1: a->b->c, d->a, test_a->a, e<->f (cycle), README.md
    (repo_dir / "c.py").write_text("def c_fn():\n    return 1\n", encoding="utf-8")
    (repo_dir / "b.py").write_text("import c\ndef b_fn():\n    return c.c_fn()\n", encoding="utf-8")
    (repo_dir / "a.py").write_text("import b\ndef a_fn():\n    return b.b_fn()\n", encoding="utf-8")
    (repo_dir / "d.py").write_text("import a\ndef d_fn():\n    return a.a_fn()\n", encoding="utf-8")
    (repo_dir / "test_a.py").write_text("import a\ndef test_one():\n    assert a.a_fn() == 1\n", encoding="utf-8")
    (repo_dir / "e.py").write_text("import f\n", encoding="utf-8")
    (repo_dir / "f.py").write_text("import e\n", encoding="utf-8")
    (repo_dir / "README.md").write_text("# Demo\n", encoding="utf-8")
    repo.index.add(["c.py", "b.py", "a.py", "d.py", "test_a.py", "e.py", "f.py", "README.md"])
    c1 = repo.index.commit("c1 init", author=actor, committer=actor).hexsha

    # c2: modify c.py with branching
    (repo_dir / "c.py").write_text(
        "def c_fn(x=1):\n    if x > 0:\n        if x > 5:\n            return 5\n        return x\n    return 0\n",
        encoding="utf-8",
    )
    repo.index.add(["c.py"])
    c2 = repo.index.commit("c2 modify c", author=actor, committer=actor).hexsha

    # c3: add g.py importing c
    (repo_dir / "g.py").write_text("import c\n", encoding="utf-8")
    repo.index.add(["g.py"])
    c3 = repo.index.commit("c3 add g", author=actor, committer=actor).hexsha

    # c4: delete b.py while a.py still imports it
    repo.index.remove(["b.py"], working_tree=True)
    c4 = repo.index.commit("c4 delete b", author=actor, committer=actor).hexsha

    # c5: docs-only
    (repo_dir / "README.md").write_text("# Demo updated\n", encoding="utf-8")
    repo.index.add(["README.md"])
    c5 = repo.index.commit("c5 docs", author=actor, committer=actor).hexsha

    return repo_dir, {"c1": c1, "c2": c2, "c3": c3, "c4": c4, "c5": c5}


def test_day3_impact_and_retention(tmp_path: Path) -> None:
    repo_dir, shas = _build_impact_fixture_repo(tmp_path)
    ws = tmp_path / "ws"
    ws.mkdir()
    settings = Settings(WORKSPACE_DIR=ws, RETAIN_CLONE_SECONDS=60, MAX_RETAINED_CLONES=2)
    app = create_app(settings=settings)
    app.dependency_overrides[get_cloner] = lambda: FakeCloner(repo_dir)

    with TestClient(app) as client:
        res = client.post(
            "/api/repositories/analyze",
            json={"url": "https://github.com/octocat/Hello-World"},
        )
        assert res.status_code == 200
        repo_id = res.json()["repository_id"]
        assert res.json()["analyzed_commit_sha"] == shas["c5"]
        # Clone should be retained
        assert len(list(ws.iterdir())) == 1

        # Commits
        commits_resp = client.get(f"/api/repositories/{repo_id}/commits?limit=10")
        assert commits_resp.status_code == 200
        assert commits_resp.json()["total"] == 5

        # Compare c1 -> c2
        comp_resp = client.post(
            f"/api/repositories/{repo_id}/compare",
            json={"base": shas["c1"][:7], "target": shas["c2"][:7]},
        )
        assert comp_resp.status_code == 200
        assert comp_resp.json()["relationship"] == "base_is_ancestor"

        # Impact c1 -> c2 (rebuilt snapshot since c2 != c5)
        imp_resp = client.post(
            f"/api/repositories/{repo_id}/impact",
            json={"base": shas["c1"][:7], "target": shas["c2"][:7], "max_depth": 3},
        )
        assert imp_resp.status_code == 200
        imp = imp_resp.json()
        assert imp["impact"]["status"] == "ok"
        assert imp["impact"]["graph_basis"]["target"]["source"] == "snapshot"
        direct_paths = {f["path"] for f in imp["impact"]["direct"]}
        indirect_paths = {f["path"] for f in imp["impact"]["indirect"]}
        assert direct_paths == {"b.py"}
        assert indirect_paths == {"a.py", "d.py", "test_a.py"}
        assert len(imp["changed_functions"]["items"]) >= 1
        assert imp["risk"]["status"] == "ok"
        assert str(ws) not in json.dumps(imp)

        # Deleted file c3 -> c4: a.py imported deleted b.py at c3
        del_imp = client.post(
            f"/api/repositories/{repo_id}/impact",
            json={"base": shas["c3"][:7], "target": shas["c4"][:7], "max_depth": 2},
        ).json()
        assert any(f["path"] == "a.py" and f["imports_deleted_file"] for f in del_imp["impact"]["direct"])

        # Docs-only c4 -> c5
        docs_imp = client.post(
            f"/api/repositories/{repo_id}/impact",
            json={"base": shas["c4"][:7], "target": shas["c5"][:7]},
        ).json()
        assert docs_imp["impact"]["status"] == "not_applicable"

        # Error cases
        assert (
            client.post(
                f"/api/repositories/{repo_id}/compare",
                json={"base": "HEAD~1", "target": shas["c2"]},
            ).json()["error"]["code"]
            == "INVALID_COMMIT"
        )
        assert (
            client.post(
                f"/api/repositories/{repo_id}/compare",
                json={"base": "deadbeef", "target": shas["c2"]},
            ).json()["error"]["code"]
            == "COMMIT_NOT_FOUND"
        )


def test_day3_partial_failure_keeps_comparison(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo_dir, shas = _build_impact_fixture_repo(tmp_path)
    ws = tmp_path / "ws"
    ws.mkdir()
    settings = Settings(WORKSPACE_DIR=ws, RETAIN_CLONE_SECONDS=0)
    app = create_app(settings=settings)
    app.dependency_overrides[get_cloner] = lambda: FakeCloner(repo_dir)

    def boom(*_args, **_kwargs):
        raise RuntimeError("snapshot error")

    monkeypatch.setattr(SnapshotAnalyzer, "get_snapshot", boom)
    with TestClient(app) as client:
        repo_id = client.post(
            "/api/repositories/analyze",
            json={"url": "https://github.com/octocat/Hello-World"},
        ).json()["repository_id"]
        resp = client.post(
            f"/api/repositories/{repo_id}/impact",
            json={"base": shas["c1"][:7], "target": shas["c2"][:7]},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["impact"]["status"] == "unavailable"
        assert body["comparison"]["summary"]["files_changed"] == 1
