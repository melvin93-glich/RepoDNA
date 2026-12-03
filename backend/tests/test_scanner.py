from pathlib import Path

from app.services.scanner import RepositoryScanner


def test_scanner_ignore_binary_unknown_encoding_and_size(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text("# hi\nprint(1)\n", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("plain text\n", encoding="utf-8")
    (tmp_path / "img.bin").write_bytes(b"\x00\x01\x02")
    (tmp_path / "bad.py").write_bytes(b"x = 1\n# \xff\xfe\n")
    (tmp_path / "big.py").write_text("x = 1\n" * 100, encoding="utf-8")

    ignored = tmp_path / "node_modules"
    ignored.mkdir()
    (ignored / "pkg.js").write_text("const a = 1;\n", encoding="utf-8")

    scanner = RepositoryScanner(
        ignore_dirs=["node_modules"],
        max_files=100,
        max_file_size_bytes=50,
    )
    res = scanner.scan(tmp_path)

    assert "node_modules" in res.ignored_directories_encountered
    assert res.binary_files == 1
    assert res.unknown_files == 1
    assert res.recognized_files == 3  # main.py, bad.py, big.py
    assert res.source_files == 3
    assert all("/" in f.path or "\\" not in f.path for f in res.files)
    assert any("Malformed encoding" in w for w in res.warnings)
    assert any("Skipped line counting for large file" in w for w in res.warnings)


def test_scanner_configurable_ignore_override(tmp_path: Path) -> None:
    nm = tmp_path / "node_modules"
    nm.mkdir()
    (nm / "pkg.js").write_text("const a = 1;\n", encoding="utf-8")

    scanner = RepositoryScanner(ignore_dirs=["custom_ignore"])
    res = scanner.scan(tmp_path)
    assert res.recognized_files == 1
    assert res.files[0].path == "node_modules/pkg.js"
