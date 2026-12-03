from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class LanguageInfo:
    name: str
    category: str  # programming | markup | style | data | unknown


SOURCE_CATEGORIES: frozenset[str] = frozenset({"programming", "markup", "style"})

# Note: `.h` is mapped to C (heuristic; C++ headers may also use `.h`).
EXTENSION_MAP: dict[str, LanguageInfo] = {
    ".py": LanguageInfo("Python", "programming"),
    ".java": LanguageInfo("Java", "programming"),
    ".js": LanguageInfo("JavaScript", "programming"),
    ".jsx": LanguageInfo("JavaScript", "programming"),
    ".mjs": LanguageInfo("JavaScript", "programming"),
    ".cjs": LanguageInfo("JavaScript", "programming"),
    ".ts": LanguageInfo("TypeScript", "programming"),
    ".tsx": LanguageInfo("TypeScript", "programming"),
    ".c": LanguageInfo("C", "programming"),
    ".h": LanguageInfo("C", "programming"),
    ".cpp": LanguageInfo("C++", "programming"),
    ".cc": LanguageInfo("C++", "programming"),
    ".cxx": LanguageInfo("C++", "programming"),
    ".hpp": LanguageInfo("C++", "programming"),
    ".hh": LanguageInfo("C++", "programming"),
    ".hxx": LanguageInfo("C++", "programming"),
    ".go": LanguageInfo("Go", "programming"),
    ".rs": LanguageInfo("Rust", "programming"),
    ".html": LanguageInfo("HTML", "markup"),
    ".htm": LanguageInfo("HTML", "markup"),
    ".css": LanguageInfo("CSS", "style"),
    ".json": LanguageInfo("JSON", "data"),
    ".yml": LanguageInfo("YAML", "data"),
    ".yaml": LanguageInfo("YAML", "data"),
}

UNKNOWN_LANGUAGE = LanguageInfo("Unknown", "unknown")


def detect_language(path: Path | str) -> LanguageInfo:
    """Detect language and category by case-insensitive file extension."""
    ext = Path(path).suffix.lower()
    if not ext:
        return UNKNOWN_LANGUAGE
    return EXTENSION_MAP.get(ext, UNKNOWN_LANGUAGE)


def is_recognized(info: LanguageInfo) -> bool:
    return info.name != "Unknown"


def is_source_file(info: LanguageInfo) -> bool:
    return is_recognized(info) and info.category in SOURCE_CATEGORIES
