import re
from dataclasses import dataclass
from urllib.parse import urlparse

from app.core.errors import InvalidRepositoryUrl

_OWNER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
_REPO_RE = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
_CONTROL_OR_SPACE_RE = re.compile(r"[\s\x00-\x1f\x7f]")
_MAX_URL_LENGTH = 300


@dataclass(frozen=True)
class ParsedRepoUrl:
    owner: str
    repo: str
    canonical_url: str


def validate_github_url(raw: str) -> ParsedRepoUrl:
    """Validate and normalize a public GitHub repository URL.

    Accepts https://github.com/<owner>/<repo> (also http:// and www.github.com,
    with optional trailing / or .git) and normalizes to https://github.com/<owner>/<repo>.
    """
    if not isinstance(raw, str):
        raise InvalidRepositoryUrl("Repository URL must be a string.")

    cleaned = raw.strip()
    if not cleaned:
        raise InvalidRepositoryUrl("Repository URL cannot be empty.")

    if len(cleaned) > _MAX_URL_LENGTH:
        raise InvalidRepositoryUrl(f"Repository URL exceeds {_MAX_URL_LENGTH} characters.")

    if _CONTROL_OR_SPACE_RE.search(cleaned):
        raise InvalidRepositoryUrl("Repository URL must not contain whitespace or control characters.")

    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in {"https", "http"}:
        raise InvalidRepositoryUrl("Only http:// or https:// GitHub URLs are supported.")

    if parsed.username is not None or parsed.password is not None:
        raise InvalidRepositoryUrl("Repository URL must not contain embedded credentials.")

    if parsed.port is not None:
        raise InvalidRepositoryUrl("Repository URL must not specify a port.")

    if parsed.query or parsed.fragment or parsed.params:
        raise InvalidRepositoryUrl("Repository URL must not contain query strings or fragments.")

    host = (parsed.hostname or "").lower()
    if host not in {"github.com", "www.github.com"}:
        raise InvalidRepositoryUrl("Only github.com repository URLs are supported.")

    path = parsed.path.rstrip("/")
    parts = [p for p in path.split("/") if p]
    if len(parts) != 2:
        raise InvalidRepositoryUrl("URL must be in the form https://github.com/<owner>/<repo>.")

    owner, repo = parts
    if repo.endswith(".git"):
        repo = repo[:-4]

    if repo in {"", ".", ".."}:
        raise InvalidRepositoryUrl("Invalid repository name.")

    if not _OWNER_RE.match(owner):
        raise InvalidRepositoryUrl("Invalid GitHub owner name.")

    if not _REPO_RE.match(repo):
        raise InvalidRepositoryUrl("Invalid GitHub repository name.")

    canonical_url = f"https://github.com/{owner}/{repo}"
    return ParsedRepoUrl(owner=owner, repo=repo, canonical_url=canonical_url)
