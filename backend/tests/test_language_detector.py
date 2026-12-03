import pytest

from app.services.language_detector import detect_language, is_recognized, is_source_file


@pytest.mark.parametrize(
    "filename,expected_name,expected_cat,expected_source",
    [
        ("main.py", "Python", "programming", True),
        ("App.JAVA", "Java", "programming", True),
        ("index.js", "JavaScript", "programming", True),
        ("comp.tsx", "TypeScript", "programming", True),
        ("util.c", "C", "programming", True),
        ("util.h", "C", "programming", True),
        ("engine.cpp", "C++", "programming", True),
        ("server.go", "Go", "programming", True),
        ("lib.rs", "Rust", "programming", True),
        ("index.html", "HTML", "markup", True),
        ("styles.css", "CSS", "style", True),
        ("package.json", "JSON", "data", False),
        ("config.YAML", "YAML", "data", False),
    ],
)
def test_supported_languages(
    filename: str, expected_name: str, expected_cat: str, expected_source: bool
) -> None:
    info = detect_language(filename)
    assert info.name == expected_name
    assert info.category == expected_cat
    assert is_recognized(info) is True
    assert is_source_file(info) is expected_source


def test_unknown_and_no_extension() -> None:
    for name in ("README", "archive.tar.gz", "notes.txt"):
        info = detect_language(name)
        assert info.name == "Unknown"
        assert info.category == "unknown"
        assert is_recognized(info) is False
        assert is_source_file(info) is False
