from app.core.errors import (
    CloneFailed,
    CloneTimeout,
    NetworkError,
    RepositoryInaccessible,
)
from app.services.cloner import classify_clone_error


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
