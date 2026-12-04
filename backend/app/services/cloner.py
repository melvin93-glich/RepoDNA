import logging
import os
import re
from pathlib import Path
from typing import Protocol

from git import GitCommandError, Repo

from app.core.errors import (
    CloneFailed,
    CloneTimeout,
    NetworkError,
    RepoDNAError,
    RepositoryInaccessible,
    RepositoryTooLarge,
)
from app.services.url_validator import ParsedRepoUrl
from app.utils.fs import dir_size_bytes

logger = logging.getLogger(__name__)

_CREDENTIAL_URL_RE = re.compile(r"https?://[^\s@]+@[^\s]+", re.IGNORECASE)


class ClonerProtocol(Protocol):
    def clone(self, parsed: ParsedRepoUrl, dest: Path) -> Path: ...


def sanitize_error_text(text: str) -> str:
    """Strip any embedded credentials or URLs with credentials from error text."""
    return _CREDENTIAL_URL_RE.sub("https://[REDACTED]", text or "")


def classify_clone_error(stderr: str, timed_out: bool) -> RepoDNAError:
    """Map git clone stderr/timeout to a domain RepoDNAError."""
    if timed_out:
        return CloneTimeout()

    lower = (stderr or "").lower()

    inaccessible_markers = (
        "not found",
        "could not read username",
        "authentication failed",
        "terminal prompts disabled",
        "repository not found",
        "access denied",
        "403",
        "404",
    )
    if any(marker in lower for marker in inaccessible_markers):
        return RepositoryInaccessible()

    network_markers = (
        "could not resolve host",
        "unable to access",
        "connection timed out",
        "connection refused",
        "failed to connect",
        "ssl",
        "network is unreachable",
        "timed out",
    )
    if any(marker in lower for marker in network_markers):
        return NetworkError()

    return CloneFailed()


class RepositoryCloner:
    """Clones public GitHub repositories safely using GitPython."""

    def __init__(self, timeout_seconds: int = 120, max_repo_size_mb: int = 500) -> None:
        self._timeout_seconds = timeout_seconds
        self._max_repo_size_bytes = max_repo_size_mb * 1024 * 1024

    def clone(self, parsed: ParsedRepoUrl, dest: Path) -> Path:
        dest.parent.mkdir(parents=True, exist_ok=True)

        env = os.environ.copy()
        env.update(
            {
                "GIT_TERMINAL_PROMPT": "0",
                "GIT_ASKPASS": "echo",
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_ALLOW_PROTOCOL": "https",
            }
        )

        # Disable hooks and symlinks for safety
        null_hooks = "NUL" if os.name == "nt" else "/dev/null"
        multi_options = [
            "--single-branch",
            "--no-tags",
            "-c",
            f"core.hooksPath={null_hooks}",
            "-c",
            "core.symlinks=false",
        ]
        if os.name == "nt":
            multi_options.extend(["-c", "http.sslBackend=openssl"])

        clone_kwargs: dict = {
            "url": parsed.canonical_url,
            "to_path": dest,
            "env": env,
            "multi_options": multi_options,
            "allow_unsafe_options": True,
        }
        if os.name != "nt":
            clone_kwargs["kill_after_timeout"] = self._timeout_seconds

        try:
            Repo.clone_from(**clone_kwargs)
        except GitCommandError as exc:
            stderr = sanitize_error_text(str(exc.stderr or exc))
            timed_out = "timeout" in stderr.lower() or "killed" in stderr.lower()
            logger.warning("Git clone failed for %s: %s", parsed.canonical_url, stderr)
            raise classify_clone_error(stderr=stderr, timed_out=timed_out) from exc

        size_bytes = dir_size_bytes(dest)
        if size_bytes > self._max_repo_size_bytes:
            raise RepositoryTooLarge(
                f"Repository size ({size_bytes / (1024 * 1024):.1f} MB) exceeds "
                f"limit of {self._max_repo_size_bytes // (1024 * 1024)} MB."
            )

        return dest
