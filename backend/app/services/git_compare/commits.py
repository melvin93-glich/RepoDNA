import re
from datetime import datetime, timezone

from git import GitCommandError, Repo

from app.core.errors import CommitNotFound, InsufficientHistory, InvalidCommit
from app.schemas.impact import CommitSummary

_HEX_SHA_RE = re.compile(r"^(?:[0-9a-fA-F]{7,40}|[0-9a-fA-F]{64})$")


def _git_env() -> dict[str, str]:
    return {
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_ASKPASS": "echo",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_LITERAL_PATHSPECS": "1",
    }


def validate_commit_sha(raw: str) -> str:
    if not isinstance(raw, str):
        raise InvalidCommit()
    if not _HEX_SHA_RE.match(raw):
        raise InvalidCommit()
    return raw.lower()


def resolve_commit_sha(repo: Repo, raw: str) -> str:
    sha = validate_commit_sha(raw)
    try:
        with repo.git.custom_environment(**_git_env()):
            resolved = repo.git.execute(
                ["git", "rev-parse", "--verify", "--end-of-options", f"{sha}^{{commit}}"]
            ).strip()
            return resolved.lower()
    except GitCommandError as exc:
        stderr = str(exc.stderr or exc).lower()
        if "ambiguous" in stderr:
            raise CommitNotFound(
                f"Ambiguous short commit SHA '{sha}'. Please provide more characters."
            ) from exc
        raise CommitNotFound(f"Commit '{sha}' not found in repository.") from exc


def get_commit_summary(repo: Repo, full_sha: str) -> CommitSummary:
    with repo.git.custom_environment(**_git_env()):
        raw = repo.git.execute(
            [
                "git",
                "log",
                "-n",
                "1",
                "--no-color",
                "--pretty=format:%H%x1f%aN%x1f%aI%x1f%P%x1f%s",
                full_sha,
            ]
        )
    parts = raw.strip().split("\x1f", 4)
    if len(parts) < 5:
        raise CommitNotFound(f"Commit '{full_sha}' not found.")
    sha, author_name, date_str, parents_str, subject = parts
    dt = datetime.fromisoformat(date_str.strip())
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    parent_count = len([p for p in parents_str.split() if p])
    return CommitSummary(
        sha=sha,
        short_sha=sha[:7],
        subject=subject[:200],
        author_name=author_name.strip(),
        authored_at=dt.isoformat(),
        parent_count=parent_count,
    )


def list_commits(
    repo: Repo,
    limit: int = 50,
    offset: int = 0,
    q: str | None = None,
) -> tuple[list[CommitSummary], int]:
    try:
        with repo.git.custom_environment(**_git_env()):
            total = int(repo.git.execute(["git", "rev-list", "--count", "HEAD"]).strip())
    except (GitCommandError, ValueError) as exc:
        raise InsufficientHistory("Repository has no commits on HEAD.") from exc

    if total == 0:
        raise InsufficientHistory("Repository has 0 commits.")

    cmd = [
        "git",
        "log",
        "--no-color",
        f"--max-count={limit}",
        f"--skip={offset}",
        "--pretty=format:%x1e%H%x1f%aN%x1f%aI%x1f%P%x1f%s",
    ]
    if q is not None and q.strip():
        clean_q = q.strip()[:100]
        cmd.extend(["--fixed-strings", "--regexp-ignore-case", f"--grep={clean_q}"])

    with repo.git.custom_environment(**_git_env()):
        raw = repo.git.execute(cmd)

    items: list[CommitSummary] = []
    for rec in raw.split("\x1e"):
        if not rec.strip():
            continue
        parts = rec.strip().split("\x1f", 4)
        if len(parts) < 5:
            continue
        sha, author_name, date_str, parents_str, subject = parts
        try:
            dt = datetime.fromisoformat(date_str.strip())
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            else:
                dt = dt.astimezone(timezone.utc)
        except ValueError:
            continue
        parent_count = len([p for p in parents_str.split() if p])
        items.append(
            CommitSummary(
                sha=sha,
                short_sha=sha[:7],
                subject=subject[:200],
                author_name=author_name.strip(),
                authored_at=dt.isoformat(),
                parent_count=parent_count,
            )
        )
    return items, total
