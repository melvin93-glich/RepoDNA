import pytest

from app.core.errors import InvalidRepositoryUrl
from app.services.url_validator import validate_github_url


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("https://github.com/octocat/Hello-World", "https://github.com/octocat/Hello-World"),
        ("https://github.com/octocat/Hello-World/", "https://github.com/octocat/Hello-World"),
        ("https://github.com/octocat/Hello-World.git", "https://github.com/octocat/Hello-World"),
        ("http://github.com/octocat/Hello-World", "https://github.com/octocat/Hello-World"),
        ("https://www.github.com/octocat/Hello-World", "https://github.com/octocat/Hello-World"),
        ("  https://github.com/octocat/Hello.World_1  ", "https://github.com/octocat/Hello.World_1"),
    ],
)
def test_valid_urls(raw: str, expected: str) -> None:
    parsed = validate_github_url(raw)
    assert parsed.canonical_url == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "https://gitlab.com/octocat/Hello-World",
        "https://github.com.evil.com/octocat/Hello-World",
        "https://evilgithub.com/octocat/Hello-World",
        "https://user:pass@github.com/octocat/Hello-World",
        "https://github.com:443/octocat/Hello-World",
        "https://github.com/octocat/Hello-World/tree/main",
        "https://github.com/octocat/Hello-World?tab=readme",
        "https://github.com/octocat/Hello-World#readme",
        "git@github.com:octocat/Hello-World.git",
        "ssh://git@github.com/octocat/Hello-World.git",
        "file:///tmp/repo",
        "https://github.com/octocat/Hello World",
        "https://github.com/octocat/Hello;rm",
        "https://github.com/octocat/$(id)",
        "https://github.com/octocat/`id`",
        "https://github.com/octocat/..",
        "https://github.com/octocat/.",
        "https://github.com/" + "a" * 300,
    ],
)
def test_invalid_urls(raw: str) -> None:
    with pytest.raises(InvalidRepositoryUrl):
        validate_github_url(raw)


def test_non_string_url() -> None:
    with pytest.raises(InvalidRepositoryUrl):
        validate_github_url(None)  # type: ignore[arg-type]
