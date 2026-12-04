import logging
from collections import Counter, defaultdict
from pathlib import Path

from app.schemas.analysis import FileMetrics
from app.schemas.code import (
    CodeAnalysis,
    CodeAnalysisSummary,
    FileCodeAnalysis,
    FunctionRankItem,
    LanguageCodeStats,
)
from app.services.code_intelligence.java_extractor import extract_java
from app.services.code_intelligence.javascript_extractor import extract_javascript
from app.services.code_intelligence.parsers import ParserRegistry
from app.services.code_intelligence.python_extractor import extract_python
from app.utils.paths import safe_relative

logger = logging.getLogger(__name__)

_SUPPORTED_LANGUAGES = frozenset({"Python", "JavaScript", "TypeScript", "Java"})
_GENERATED_SUFFIXES = (".min.js", ".bundle.js")
_MAX_LINE_LENGTH = 5000

_METHODOLOGY: dict[str, str] = {
    "length_lines": "end_line - start_line + 1 (physical lines spanned, including blanks and comments).",
    "parameter_count": "Declared parameters excluding Python receiver (self/cls); variadic params count as 1 each.",
    "cyclomatic_complexity": "McCabe-style AST count: 1 + decision points in the function's own body (excludes nested named functions).",
    "branch_count": "Conditional branching constructs (if/elif/else-if, switch/match case, ternary) in the function's own body.",
    "loop_count": "for/while/do loops in the function's own body (comprehensions excluded).",
    "max_nesting_depth": "Deepest nesting of control-flow blocks (if, loops, switch/match, try, with); function body is depth 0.",
    "inheritance": "Textual base/interface names as written in source; not resolved to project classes.",
}


def _grammar_for_file(language: str, path_str: str) -> str | None:
    if language == "Python":
        return "python"
    if language == "JavaScript":
        return "javascript"
    if language == "TypeScript":
        return "tsx" if path_str.lower().endswith(".tsx") else "typescript"
    if language == "Java":
        return "java"
    return None


class CodeIntelligenceEngine:
    """Iterates scanned files, parses supported languages with Tree-sitter, and aggregates metrics."""

    def __init__(
        self,
        max_parse_file_bytes: int = 500_000,
        max_parsed_files: int = 5000,
        top_n_rankings: int = 10,
    ) -> None:
        self._max_parse_file_bytes = max_parse_file_bytes
        self._max_parsed_files = max_parsed_files
        self._top_n = top_n_rankings
        self._registry = ParserRegistry()

    def analyze(self, root: Path, scan_files: list[FileMetrics]) -> CodeAnalysis:
        file_results: list[FileCodeAnalysis] = []
        warnings: list[str] = []
        parsed_count = 0
        limit_warned = False

        for fm in scan_files:
            if fm.language not in _SUPPORTED_LANGUAGES:
                file_results.append(
                    FileCodeAnalysis(
                        path=fm.path,
                        language=fm.language,
                        parse_status="unsupported_language",
                        parse_message=f"Language '{fm.language}' is not supported for AST analysis.",
                    )
                )
                continue

            lower_path = fm.path.lower()
            if lower_path.endswith(_GENERATED_SUFFIXES):
                file_results.append(
                    FileCodeAnalysis(
                        path=fm.path,
                        language=fm.language,
                        parse_status="skipped_generated",
                        parse_message="Skipped minified or bundled file.",
                    )
                )
                continue

            if fm.size_bytes > self._max_parse_file_bytes:
                file_results.append(
                    FileCodeAnalysis(
                        path=fm.path,
                        language=fm.language,
                        parse_status="skipped_too_large",
                        parse_message=f"File exceeds MAX_PARSE_FILE_BYTES ({self._max_parse_file_bytes}).",
                    )
                )
                continue

            if parsed_count >= self._max_parsed_files:
                if not limit_warned:
                    warnings.append(
                        f"Reached MAX_PARSED_FILES limit ({self._max_parsed_files}); remaining supported files were skipped."
                    )
                    limit_warned = True
                file_results.append(
                    FileCodeAnalysis(
                        path=fm.path,
                        language=fm.language,
                        parse_status="skipped_limit",
                        parse_message=f"Skipped due to MAX_PARSED_FILES ({self._max_parsed_files}) limit.",
                    )
                )
                continue

            target_path = root / fm.path
            if target_path.is_symlink() or safe_relative(root, target_path) is None:
                file_results.append(
                    FileCodeAnalysis(
                        path=fm.path,
                        language=fm.language,
                        parse_status="read_error",
                        parse_message="Refused unsafe or symlinked file path.",
                    )
                )
                continue

            try:
                raw_bytes = target_path.read_bytes()
            except OSError as exc:
                file_results.append(
                    FileCodeAnalysis(
                        path=fm.path,
                        language=fm.language,
                        parse_status="read_error",
                        parse_message=f"Failed to read file: {exc}",
                    )
                )
                continue

            # Check for generated/minified long lines (> 5000 chars)
            if any(len(line) > _MAX_LINE_LENGTH for line in raw_bytes.splitlines()):
                file_results.append(
                    FileCodeAnalysis(
                        path=fm.path,
                        language=fm.language,
                        parse_status="skipped_generated",
                        parse_message=f"Skipped file containing a line longer than {_MAX_LINE_LENGTH} characters.",
                    )
                )
                continue

            grammar_key = _grammar_for_file(fm.language, fm.path)
            parser = self._registry.get_parser(grammar_key) if grammar_key else None
            if parser is None:
                file_results.append(
                    FileCodeAnalysis(
                        path=fm.path,
                        language=fm.language,
                        parse_status="unsupported_language",
                        parse_message=f"No parser available for '{fm.language}'.",
                    )
                )
                continue

            parsed_count += 1
            try:
                tree = parser.parse(raw_bytes)
                root_node = tree.root_node
                has_error = root_node.has_error
                pkg_name: str | None = None

                if fm.language == "Python":
                    funcs, classes, imports = extract_python(root_node)
                elif fm.language in ("JavaScript", "TypeScript"):
                    funcs, classes, imports = extract_javascript(root_node)
                elif fm.language == "Java":
                    funcs, classes, imports, pkg_name = extract_java(root_node)
                else:
                    funcs, classes, imports = [], [], []

                status = "partial_syntax_errors" if has_error else "ok"
                msg = "File contains syntax errors; extracted results may be incomplete." if has_error else None
                if has_error:
                    warnings.append(f"Syntax errors in {fm.path}; partial AST extracted.")

                max_cc = max((f.cyclomatic_complexity for f in funcs), default=0)
                avg_cc = (
                    round(sum(f.cyclomatic_complexity for f in funcs) / len(funcs), 2)
                    if funcs
                    else None
                )
                max_nest = max((f.max_nesting_depth for f in funcs), default=0)

                file_results.append(
                    FileCodeAnalysis(
                        path=fm.path,
                        language=fm.language,
                        parse_status=status,  # type: ignore[arg-type]
                        parse_message=msg,
                        package_name=pkg_name,
                        functions=funcs,
                        classes=classes,
                        imports=imports,
                        function_count=len(funcs),
                        class_count=len(classes),
                        import_count=len(imports),
                        max_cyclomatic_complexity=max_cc,
                        avg_cyclomatic_complexity=avg_cc,
                        max_nesting_depth=max_nest,
                    )
                )
            except Exception as exc:
                logger.warning("Parser failed for %s: %s", fm.path, exc)
                warnings.append(f"Parser failed for {fm.path}.")
                file_results.append(
                    FileCodeAnalysis(
                        path=fm.path,
                        language=fm.language,
                        parse_status="failed",
                        parse_message="Parser raised an unexpected error.",
                    )
                )

        summary = self._build_summary(file_results, warnings)
        return CodeAnalysis(status="completed", summary=summary, files=file_results)

    def _build_summary(
        self, files: list[FileCodeAnalysis], warnings: list[str]
    ) -> CodeAnalysisSummary:
        status_counts: Counter[str] = Counter(f.parse_status for f in files)
        by_lang_acc: dict[str, dict[str, int]] = defaultdict(
            lambda: {
                "supported": 0,
                "parsed": 0,
                "failed": 0,
                "functions": 0,
                "classes": 0,
                "imports": 0,
            }
        )

        all_funcs: list[tuple[str, str, int, int, int, int]] = []
        total_functions = 0
        total_classes = 0
        total_imports = 0

        for f in files:
            if f.language in _SUPPORTED_LANGUAGES:
                st = by_lang_acc[f.language]
                st["supported"] += 1
                if f.parse_status in ("ok", "partial_syntax_errors"):
                    st["parsed"] += 1
                elif f.parse_status in ("failed", "read_error"):
                    st["failed"] += 1
                st["functions"] += f.function_count
                st["classes"] += f.class_count
                st["imports"] += f.import_count

            total_functions += f.function_count
            total_classes += f.class_count
            total_imports += f.import_count
            for fn in f.functions:
                all_funcs.append(
                    (
                        f.path,
                        fn.qualified_name,
                        fn.start_line,
                        fn.cyclomatic_complexity,
                        fn.length_lines,
                        fn.max_nesting_depth,
                    )
                )

        by_language = [
            LanguageCodeStats(
                language=lang,
                files_supported=d["supported"],
                files_parsed=d["parsed"],
                files_failed=d["failed"],
                functions=d["functions"],
                classes=d["classes"],
                imports=d["imports"],
            )
            for lang, d in sorted(by_lang_acc.items())
        ]

        avg_cc = (
            round(sum(x[3] for x in all_funcs) / len(all_funcs), 2) if all_funcs else None
        )
        max_cc = max((x[3] for x in all_funcs), default=0)

        top_complex = [
            FunctionRankItem(path=x[0], qualified_name=x[1], start_line=x[2], value=x[3])
            for x in sorted(all_funcs, key=lambda x: (-x[3], x[0], x[2]))[: self._top_n]
        ]
        top_longest = [
            FunctionRankItem(path=x[0], qualified_name=x[1], start_line=x[2], value=x[4])
            for x in sorted(all_funcs, key=lambda x: (-x[4], x[0], x[2]))[: self._top_n]
        ]
        top_deepest = [
            FunctionRankItem(path=x[0], qualified_name=x[1], start_line=x[2], value=x[5])
            for x in sorted(all_funcs, key=lambda x: (-x[5], x[0], x[2]))[: self._top_n]
        ]

        supported_files = sum(d["supported"] for d in by_lang_acc.values())
        parsed_files = sum(d["parsed"] for d in by_lang_acc.values())
        failed_files = sum(d["failed"] for d in by_lang_acc.values())

        return CodeAnalysisSummary(
            total_files=len(files),
            supported_files=supported_files,
            parsed_files=parsed_files,
            failed_files=failed_files,
            total_functions=total_functions,
            total_classes=total_classes,
            total_imports=total_imports,
            avg_cyclomatic_complexity=avg_cc,
            max_cyclomatic_complexity=max_cc,
            files_by_parse_status=dict(status_counts),
            by_language=by_language,
            top_complex_functions=top_complex,
            top_longest_functions=top_longest,
            top_deepest_functions=top_deepest,
            warnings=warnings,
            methodology=dict(_METHODOLOGY),
        )
