from pathlib import Path

from app.utils.paths import safe_relative


def test_safe_relative_valid(tmp_path: Path) -> None:
    sub = tmp_path / "src"
    sub.mkdir()
    f = sub / "main.py"
    f.write_text("x = 1\n", encoding="utf-8")
    assert safe_relative(tmp_path, f) == "src/main.py"


def test_safe_relative_dotdot_outside(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    outside = tmp_path / "secret.txt"
    outside.write_text("secret", encoding="utf-8")
    traversal = root / ".." / "secret.txt"
    assert safe_relative(root, traversal) is None


def test_safe_relative_symlink_outside(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    link = root / "link.txt"
    try:
        link.symlink_to(outside)
    except OSError:
        # Windows without Developer Mode may disallow symlinks
        return
    assert safe_relative(root, link) is None
