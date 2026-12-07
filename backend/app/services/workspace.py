import logging
import time
from collections import OrderedDict
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Iterator

from app.core.config import Settings
from app.core.errors import RepoDNAError, WorkspaceUnavailable
from app.services.cloner import ClonerProtocol
from app.services.url_validator import validate_github_url
from app.storage.base import RepositoryStore
from app.utils.fs import robust_rmtree

logger = logging.getLogger(__name__)


@dataclass
class _RetainedEntry:
    repo_path: Path
    workspace_root: Path
    last_used: float


class RepositoryWorkspaceManager:
    """Manages TTL-bounded, LRU-evicted retained clones under WORKSPACE_DIR."""

    def __init__(
        self,
        settings: Settings,
        store: RepositoryStore,
        cloner: ClonerProtocol,
    ) -> None:
        self._settings = settings
        self._store = store
        self._cloner = cloner
        self._lock = Lock()
        self._repo_locks: dict[str, Lock] = {}
        self._retained: OrderedDict[str, _RetainedEntry] = OrderedDict()

    def _get_repo_lock(self, repository_id: str) -> Lock:
        with self._lock:
            if repository_id not in self._repo_locks:
                self._repo_locks[repository_id] = Lock()
            return self._repo_locks[repository_id]

    def _is_inside_workspace(self, path: Path) -> bool:
        try:
            ws = self._settings.WORKSPACE_DIR.resolve()
            resolved = path.resolve()
            resolved.relative_to(ws)
            return True
        except (OSError, ValueError):
            return False

    def sweep_expired(self) -> None:
        ttl = self._settings.RETAIN_CLONE_SECONDS
        now = time.monotonic()
        to_delete: list[Path] = []
        with self._lock:
            expired_ids = [
                rid
                for rid, entry in self._retained.items()
                if ttl <= 0 or (now - entry.last_used) > ttl
            ]
            for rid in expired_ids:
                entry = self._retained.pop(rid)
                to_delete.append(entry.workspace_root)
        for ws_root in to_delete:
            if self._is_inside_workspace(ws_root):
                robust_rmtree(ws_root)

    def clear_all(self) -> None:
        to_delete: list[Path] = []
        with self._lock:
            for entry in self._retained.values():
                to_delete.append(entry.workspace_root)
            self._retained.clear()
        for ws_root in to_delete:
            if self._is_inside_workspace(ws_root):
                robust_rmtree(ws_root)

    def retain(self, repository_id: str, repo_path: Path) -> None:
        workspace_root = repo_path.parent
        if self._settings.RETAIN_CLONE_SECONDS <= 0 or self._settings.MAX_RETAINED_CLONES <= 0:
            if self._is_inside_workspace(workspace_root):
                robust_rmtree(workspace_root)
            return

        if not self._is_inside_workspace(workspace_root):
            return

        to_delete: list[Path] = []
        with self._lock:
            if repository_id in self._retained:
                old = self._retained.pop(repository_id)
                if old.workspace_root != workspace_root:
                    to_delete.append(old.workspace_root)
            self._retained[repository_id] = _RetainedEntry(
                repo_path=repo_path,
                workspace_root=workspace_root,
                last_used=time.monotonic(),
            )
            self._retained.move_to_end(repository_id)
            while len(self._retained) > self._settings.MAX_RETAINED_CLONES:
                _, evicted = self._retained.popitem(last=False)
                to_delete.append(evicted.workspace_root)

        for ws_root in to_delete:
            if self._is_inside_workspace(ws_root):
                robust_rmtree(ws_root)

    @contextmanager
    def acquire(self, repository_id: str) -> Iterator[Path]:
        self.sweep_expired()
        repo_lock = self._get_repo_lock(repository_id)
        with repo_lock:
            existing: _RetainedEntry | None = None
            with self._lock:
                entry = self._retained.get(repository_id)
                if entry is not None and entry.repo_path.exists():
                    entry.last_used = time.monotonic()
                    self._retained.move_to_end(repository_id)
                    existing = entry

            if existing is not None:
                yield existing.repo_path
                return

            stored = self._store.get(repository_id)
            if stored is None:
                raise WorkspaceUnavailable("Repository analysis not found for workspace acquisition.")

            parsed = validate_github_url(stored.url)
            workspace_root = self._settings.WORKSPACE_DIR / f"{repository_id}_reclone"
            repo_dest = workspace_root / "repo"
            robust_rmtree(workspace_root)

            try:
                self._cloner.clone(parsed, repo_dest)
            except RepoDNAError:
                robust_rmtree(workspace_root)
                raise
            except Exception as exc:
                robust_rmtree(workspace_root)
                logger.warning("Re-clone failed for %s: %s", repository_id, exc)
                raise WorkspaceUnavailable() from exc

            if self._settings.RETAIN_CLONE_SECONDS > 0 and self._settings.MAX_RETAINED_CLONES > 0:
                self.retain(repository_id, repo_dest)
                yield repo_dest
            else:
                try:
                    yield repo_dest
                finally:
                    robust_rmtree(workspace_root)
