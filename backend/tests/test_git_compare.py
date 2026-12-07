from pathlib import Path

import pytest
from git import Actor, Repo

from app.core.errors import CommitNotFound, InvalidCommit
from app.services.git_compare.commits import list_commits, resolve_commit_sha, validate_commit_sha
from app.services.git_compare.diff import compare_commits, get_changed_line_ranges


@pytest.mark.parametrize(
    "sha",
    ["abcdef1", "0123456789abcdef0123456789abcdef01234567", "A" * 64],
)
def test_validate_commit_sha_valid(sha: str) -> None:
    assert validate_commit_sha(sha) == sha.lower()


@pytest.mark.parametrize(
    "bad",
    ["", "abc", "HEAD~1", "main", "--output=x", "abc..def", "abcdef1 ", "zzzzzzz"],
)
def test_validate_commit_sha_invalid(bad: str) -> None:
    with pytest.raises(InvalidCommit):
        validate_commit_sha(bad)


def test_compare_and_hunks_with_spaces_and_binary(tmp_path: Path) -> None:
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()
    repo = Repo.init(repo_dir)
    actor = Actor("Dev", "dev@example.com")

    (repo_dir / "my file.py").write_text("def a():\n    return 1\n", encoding="utf-8")
    repo.index.add(["my file.py"])
    c1 = repo.index.commit("init", author=actor, committer=actor).hexsha

    (repo_dir / "my file.py").write_text("def a():\n    x = 2\n    return x\n", encoding="utf-8")
    (repo_dir / "img.bin").write_bytes(b"\x00\x01\x02")
    repo.index.add(["my file.py", "img.bin"])
    c2 = repo.index.commit("update file", author=actor, committer=actor).hexsha

    assert resolve_commit_sha(repo, c1[:7]) == c1
    with pytest.raises(CommitNotFound):
        resolve_commit_sha(repo, "deadbeef")

    items, total = list_commits(repo, limit=10, offset=0, q="update")
    assert total == 2
    assert len(items) == 1
    assert items[0].sha == c2

    comp = compare_commits(repo, c1[:7], c2[:7], ignore_dirs=[".git"])
    assert comp.relationship == "base_is_ancestor"
    assert comp.summary.files_changed == 2
    assert comp.summary.binary_files == 1

    ranges, warns = get_changed_line_ranges(repo, c1, c2, ["my file.py"])
    assert not warns
    assert "my file.py" in ranges
    assert len(ranges["my file.py"]) >= 1
