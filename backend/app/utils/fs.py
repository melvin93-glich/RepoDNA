import os
import shutil
import stat
from pathlib import Path
from typing import Callable


def _handle_remove_readonly(func: Callable, path: str, exc_info: tuple) -> None:
    """Clear read-only bit (common on Windows .git pack/index files) and retry."""
    try:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
        func(path)
    except OSError:
        pass


def robust_rmtree(path: Path) -> None:
    """Recursively delete a directory tree, handling Windows read-only files."""
    if not path.exists():
        return
    shutil.rmtree(path, onerror=_handle_remove_readonly)


def dir_size_bytes(path: Path) -> int:
    """Compute total size in bytes of all regular files under `path` without following symlinks."""
    total = 0
    for root, dirs, files in os.walk(path, followlinks=False):
        dirs[:] = [d for d in dirs if not (Path(root) / d).is_symlink()]
        for name in files:
            fp = Path(root) / name
            if fp.is_symlink():
                continue
            try:
                total += fp.stat(follow_symlinks=False).st_size
            except OSError:
                continue
    return total


def purge_stale_workspaces(workspace_dir: Path) -> None:
    """Remove leftover subdirectories in `workspace_dir` from crashed runs."""
    if not workspace_dir.exists():
        return
    for entry in workspace_dir.iterdir():
        if entry.is_dir():
            robust_rmtree(entry)
