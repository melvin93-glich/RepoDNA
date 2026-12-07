from datetime import datetime
import os
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from git import Actor, Repo

from app.api.dependencies import get_cloner
from app.core.config import Settings
from app.main import create_app
from app.services.url_validator import ParsedRepoUrl


def _commit_with_date(
    repo: Repo,
    author_name: str,
    author_email: str,
    iso_date: str,
    message: str,
) -> None:
    actor = Actor(author_name, author_email)
    dt = datetime.fromisoformat(iso_date)
    repo.index.commit(
        message,
        author=actor,
        committer=actor,
        author_date=dt,
        commit_date=dt,
    )


@pytest.fixture()
def sample_git_repo(tmp_path: Path) -> Path:
    repo_dir = tmp_path / "sample_repo"
    repo_dir.mkdir()
    repo = Repo.init(repo_dir)

    # Commit 1: Alice adds Python and JSON files
    (repo_dir / "app.py").write_text("# main\nprint('hello')\n", encoding="utf-8")
    (repo_dir / "config.json").write_text('{"env": "dev"}\n', encoding="utf-8")
    (repo_dir / "obsolete.py").write_text("x = 1\n", encoding="utf-8")
    repo.index.add(["app.py", "config.json", "obsolete.py"])
    _commit_with_date(repo, "Alice", "alice@example.com", "2025-01-01T10:00:00+00:00", "Initial commit")

    # Commit 2: Bob adds JS, CSS, binary, and ignored node_modules
    (repo_dir / "index.js").write_text("// entry\nconst a = 1;\n", encoding="utf-8")
    (repo_dir / "styles.css").write_text("/* style */\nbody { color: red; }\n", encoding="utf-8")
    (repo_dir / "logo.bin").write_bytes(b"\x00\x01\x02\x03")
    nm = repo_dir / "node_modules" / "pkg"
    nm.mkdir(parents=True)
    (nm / "index.js").write_text("module.exports = {};\n", encoding="utf-8")
    repo.index.add(["index.js", "styles.css", "logo.bin", "node_modules/pkg/index.js"])
    _commit_with_date(repo, "Bob", "bob@example.com", "2025-01-10T10:00:00+00:00", "Add frontend and fix layout")

    # Commit 3: Charlie modifies app.py and deletes obsolete.py
    (repo_dir / "app.py").write_text("# main\nprint('hello')\nprint('world')\n", encoding="utf-8")
    repo.index.remove(["obsolete.py"], working_tree=True)
    repo.index.add(["app.py"])
    _commit_with_date(repo, "Charlie", "charlie@example.com", "2025-02-01T10:00:00+00:00", "bugfix: update app")

    # Commit 4: Alice updates index.js with Revert message
    (repo_dir / "index.js").write_text("// entry\nconst a = 2;\n", encoding="utf-8")
    repo.index.add(["index.js"])
    _commit_with_date(repo, "Alice", "alice@example.com", "2025-02-15T10:00:00+00:00", "Revert previous change")

    return repo_dir


class FakeCloner:
    def __init__(self, source_repo: Path, error: Exception | None = None) -> None:
        self._source_repo = source_repo
        self._error = error

    def clone(self, parsed: ParsedRepoUrl, dest: Path) -> Path:
        if self._error is not None:
            raise self._error
        shutil.copytree(self._source_repo, dest)
        return dest


@pytest.fixture()
def test_workspace(tmp_path: Path) -> Path:
    ws = tmp_path / "workspace"
    ws.mkdir()
    return ws


@pytest.fixture()
def client(sample_git_repo: Path, test_workspace: Path) -> TestClient:
    settings = Settings(WORKSPACE_DIR=test_workspace, RETAIN_CLONE_SECONDS=0)
    app = create_app(settings=settings)
    fake_cloner = FakeCloner(sample_git_repo)
    app.dependency_overrides[get_cloner] = lambda: fake_cloner
    with TestClient(app) as c:
        yield c
