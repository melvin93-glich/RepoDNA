from pathlib import Path
from unittest.mock import patch

from app.core.errors import (
    CloneFailed,
    CloneTimeout,
    NetworkError,
    RepositoryInaccessible,
)
from app.services.cloner import RepositoryCloner, classify_clone_error
from app.services.url_validator import validate_github_url


def test_classify_clone_error() -> None:
    assert isinstance(classify_clone_error("", timed_out=True), CloneTimeout)
    assert isinstance(
        classify_clone_error("remote: Repository not found.", timed_out=False),
        RepositoryInaccessible,
    )
    assert isinstance(
        classify_clone_error("fatal: could not read Username for 'https://github.com'", timed_out=False),
        RepositoryInaccessible,
    )
    assert isinstance(
        classify_clone_error("fatal: unable to access 'https://github.com/...': Could not resolve host", timed_out=False),
        NetworkError,
    )
    assert isinstance(
        classify_clone_error("fatal: some unexpected git error", timed_out=False),
        CloneFailed,
    )


def test_cloner_windows_uses_openssl_backend(tmp_path: Path) -> None:
    parsed = validate_github_url("https://github.com/octocat/Hello-World")
    dest = tmp_path / "repo"
    cloner = RepositoryCloner(timeout_seconds=30, max_repo_size_mb=500)

    with (
        patch("app.services.cloner.os.name", "nt"),
        patch("app.services.cloner.Repo.clone_from") as mock_clone,
        patch("app.services.cloner.dir_size_bytes", return_value=1024),
    ):
        cloner.clone(parsed, dest)
        kwargs = mock_clone.call_args.kwargs
        assert "http.sslBackend=openssl" in kwargs["multi_options"]
        assert "kill_after_timeout" not in kwargs


def test_cloner_posix_does_not_add_openssl_backend(tmp_path: Path) -> None:
    parsed = validate_github_url("https://github.com/octocat/Hello-World")
    dest = tmp_path / "repo"
    cloner = RepositoryCloner(timeout_seconds=30, max_repo_size_mb=500)

    with (
        patch("app.services.cloner.os.name", "posix"),
        patch("app.services.cloner.Repo.clone_from") as mock_clone,
        patch("app.services.cloner.dir_size_bytes", return_value=1024),
    ):
        cloner.clone(parsed, dest)
        kwargs = mock_clone.call_args.kwargs
        assert "http.sslBackend=openssl" not in kwargs["multi_options"]
        assert kwargs["kill_after_timeout"] == 30
