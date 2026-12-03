import os
from dataclasses import dataclass, field
from pathlib import Path

from app.schemas.analysis import FileMetrics, LanguageBreakdownItem
from app.services.language_detector import detect_language, is_recognized, is_source_file
from app.services.line_counter import count_lines
from app.utils.paths import safe_relative

_BINARY_CHECK_BYTES = 8192


@dataclass
class ScanResult:
    total_files: int = 0
    ignored_directories_encountered: list[str] = field(default_factory=list)
    binary_files: int = 0
    recognized_files: int = 0
    source_files: int = 0
    unknown_files: int = 0
    extension_counts: dict[str, int] = field(default_factory=dict)
    language_breakdown: dict[str, LanguageBreakdownItem] = field(default_factory=dict)
    files: list[FileMetrics] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _is_binary_file(path: Path) -> bool:
    with path.open("rb") as f:
        chunk = f.read(_BINARY_CHECK_BYTES)
    return b"\x00" in chunk


class RepositoryScanner:
    """Walks a cloned repository, detects languages, and counts lines safely."""

    def __init__(
        self,
        ignore_dirs: list[str] | tuple[str, ...],
        max_files: int = 50000,
        max_file_size_bytes: int = 1_000_000,
    ) -> None:
        self._ignore_dirs = set(ignore_dirs)
        self._max_files = max_files
        self._max_file_size_bytes = max_file_size_bytes

    def scan(self, root: Path) -> ScanResult:
        result = ScanResult()
        ignored_seen: set[str] = set()
        limit_reached = False

        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            kept_dirs: list[str] = []
            for d in dirnames:
                if d in self._ignore_dirs:
                    ignored_seen.add(d)
                    continue
                if (Path(dirpath) / d).is_symlink():
                    continue
                kept_dirs.append(d)
            dirnames[:] = kept_dirs

            for filename in filenames:
                if result.total_files >= self._max_files:
                    limit_reached = True
                    break

                file_path = Path(dirpath) / filename
                if file_path.is_symlink():
                    continue

                rel_path = safe_relative(root, file_path)
                if rel_path is None:
                    result.warnings.append(f"Skipped unsafe path outside root: {filename}")
                    continue

                try:
                    size_bytes = file_path.stat(follow_symlinks=False).st_size
                    is_binary = _is_binary_file(file_path)
                except OSError as exc:
                    result.warnings.append(f"Unreadable file {rel_path}: {exc}")
                    continue

                result.total_files += 1
                ext = file_path.suffix.lower() or "<none>"
                result.extension_counts[ext] = result.extension_counts.get(ext, 0) + 1

                if is_binary:
                    result.binary_files += 1
                    continue

                lang_info = detect_language(file_path)
                if not is_recognized(lang_info):
                    result.unknown_files += 1
                    continue

                result.recognized_files += 1
                if is_source_file(lang_info):
                    result.source_files += 1

                if size_bytes > self._max_file_size_bytes:
                    result.warnings.append(
                        f"Skipped line counting for large file ({size_bytes} bytes): {rel_path}"
                    )
                    total_lines = blank_lines = comment_lines = code_lines = 0
                else:
                    try:
                        text = file_path.read_text(encoding="utf-8", errors="replace")
                    except OSError as exc:
                        result.warnings.append(f"Failed to read {rel_path}: {exc}")
                        continue

                    if "\ufffd" in text:
                        result.warnings.append(
                            f"Malformed encoding in {rel_path}; line counts are approximate."
                        )

                    counts = count_lines(text, lang_info.name)
                    total_lines = counts.total
                    blank_lines = counts.blank
                    comment_lines = counts.comment
                    code_lines = counts.code

                file_metric = FileMetrics(
                    path=rel_path,
                    language=lang_info.name,
                    category=lang_info.category,
                    extension=ext,
                    size_bytes=size_bytes,
                    total_lines=total_lines,
                    blank_lines=blank_lines,
                    comment_lines=comment_lines,
                    code_lines=code_lines,
                )
                result.files.append(file_metric)

                lb = result.language_breakdown.get(lang_info.name)
                if lb is None:
                    result.language_breakdown[lang_info.name] = LanguageBreakdownItem(
                        language=lang_info.name,
                        category=lang_info.category,
                        files=1,
                        total_lines=total_lines,
                        code_lines=code_lines,
                        blank_lines=blank_lines,
                        comment_lines=comment_lines,
                        size_bytes=size_bytes,
                        share_percent=0.0,
                    )
                else:
                    lb.files += 1
                    lb.total_lines += total_lines
                    lb.code_lines += code_lines
                    lb.blank_lines += blank_lines
                    lb.comment_lines += comment_lines
                    lb.size_bytes += size_bytes

            if limit_reached:
                result.warnings.append(
                    f"Reached MAX_FILES limit ({self._max_files}); remaining files were not scanned."
                )
                break

        result.ignored_directories_encountered = sorted(ignored_seen)
        return result
