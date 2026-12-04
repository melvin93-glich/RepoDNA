import posixpath
from pathlib import Path

from app.schemas.code import CodeAnalysis, FileCodeAnalysis
from app.schemas.dependencies import DependencyAnalysis, ResolvedImportRecord
from app.services.dependency.graph_builder import build_dependency_graph
from app.services.dependency.resolver_java import build_java_index, resolve_java_import
from app.services.dependency.resolver_js import load_tsconfig_map, resolve_js_import
from app.services.dependency.resolver_python import resolve_python_import

_SUPPORTED_LANGUAGES = frozenset({"Python", "JavaScript", "TypeScript", "Java"})


class DependencyAnalyzer:
    """Resolves imports across supported languages and builds the internal dependency graph."""

    def __init__(self, top_n_rankings: int = 10) -> None:
        self._top_n = top_n_rankings

    def analyze(
        self,
        code_analysis: CodeAnalysis,
        root: Path | None = None,
    ) -> DependencyAnalysis:
        supported_files: list[FileCodeAnalysis] = [
            f for f in code_analysis.files if f.language in _SUPPORTED_LANGUAGES
        ]
        known_files = {f.path for f in supported_files}
        known_dirs = {posixpath.dirname(p) for p in known_files} | {""}

        warnings: list[str] = []
        tsconfigs = load_tsconfig_map(root, known_dirs, warnings)
        fqn_to_path, pkg_to_paths = build_java_index(supported_files)

        imports_by_file: dict[str, list[ResolvedImportRecord]] = {}
        for f in supported_files:
            file_recs: list[ResolvedImportRecord] = []
            for imp in f.imports:
                if f.language == "Python":
                    file_recs.extend(resolve_python_import(f.path, imp, known_files))
                elif f.language in ("JavaScript", "TypeScript"):
                    file_recs.extend(resolve_js_import(f.path, imp, known_files, tsconfigs))
                elif f.language == "Java":
                    file_recs.extend(
                        resolve_java_import(f.path, imp, fqn_to_path, pkg_to_paths)
                    )
            imports_by_file[f.path] = file_recs

        nodes, edges, summary = build_dependency_graph(
            supported_files, imports_by_file, warnings, top_n=self._top_n
        )
        return DependencyAnalysis(
            status="completed",
            summary=summary,
            nodes=nodes,
            edges=edges,
            imports_by_file=imports_by_file,
        )
