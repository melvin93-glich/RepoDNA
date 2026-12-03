from pathlib import Path


def safe_relative(root: Path, path: Path) -> str | None:
    """Resolve `path` and ensure it is strictly inside `root`.

    Returns a POSIX-style relative path string, or None if `path` is outside `root`
    or cannot be safely resolved.
    """
    try:
        resolved_root = root.resolve(strict=True)
        resolved_path = path.resolve(strict=True)
        rel = resolved_path.relative_to(resolved_root)
    except (OSError, ValueError):
        return None
    if not rel.parts:
        return None
    return rel.as_posix()
