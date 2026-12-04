import posixpath
import sys

from app.schemas.code import ImportStatement
from app.schemas.dependencies import ResolvedImportRecord

_STDLIB_NAMES = getattr(sys, "stdlib_module_names", frozenset())


def _candidate_roots(source_path: str) -> list[str]:
    """Return candidate root directories in priority order (nearest ancestor first, plus src/)."""
    dir_path = posixpath.dirname(source_path)
    roots: list[str] = []
    cur = dir_path
    while True:
        roots.append(cur)
        src_cand = posixpath.join(cur, "src") if cur else "src"
        roots.append(src_cand)
        if not cur:
            break
        cur = posixpath.dirname(cur)
    return roots


def _probe_module(root_dir: str, parts: list[str], known_files: set[str]) -> str | None:
    if not parts:
        return None
    rel_base = posixpath.join(root_dir, *parts) if root_dir else posixpath.join(*parts)
    py_file = f"{rel_base}.py"
    if py_file in known_files:
        return py_file
    init_file = posixpath.join(rel_base, "__init__.py")
    if init_file in known_files:
        return init_file
    return None


def resolve_python_import(
    source_path: str,
    imp: ImportStatement,
    known_files: set[str],
) -> list[ResolvedImportRecord]:
    if imp.is_relative:
        cur_dir = posixpath.dirname(source_path)
        for _ in range(max(0, imp.relative_level - 1)):
            if not cur_dir:
                return [
                    ResolvedImportRecord(
                        source_path=source_path,
                        module=imp.module or ".",
                        kind=imp.kind,
                        line=imp.line,
                        classification="unresolved",
                        resolution_method="relative",
                    )
                ]
            cur_dir = posixpath.dirname(cur_dir)

        mod_parts = [p for p in imp.module.split(".") if p] if imp.module else []
        targets: list[str] = []
        if mod_parts:
            hit = _probe_module(cur_dir, mod_parts, known_files)
            if hit:
                targets.append(hit)
            if imp.kind == "from_import":
                for name in imp.imported_names:
                    if name == "*":
                        continue
                    sub_hit = _probe_module(cur_dir, [*mod_parts, name], known_files)
                    if sub_hit and sub_hit not in targets:
                        targets.append(sub_hit)
        else:
            # from . import x
            for name in imp.imported_names:
                if name == "*":
                    continue
                sub_hit = _probe_module(cur_dir, [name], known_files)
                if sub_hit and sub_hit not in targets:
                    targets.append(sub_hit)
            if not targets:
                init_hit = posixpath.join(cur_dir, "__init__.py") if cur_dir else "__init__.py"
                if init_hit in known_files:
                    targets.append(init_hit)

        if targets:
            return [
                ResolvedImportRecord(
                    source_path=source_path,
                    module=imp.module or ".",
                    kind=imp.kind,
                    line=imp.line,
                    classification="internal",
                    target_path=t,
                    resolution_method="relative",
                )
                for t in targets
            ]
        return [
            ResolvedImportRecord(
                source_path=source_path,
                module=imp.module or ".",
                kind=imp.kind,
                line=imp.line,
                classification="unresolved",
                resolution_method="relative",
            )
        ]

    # Absolute import
    mod_parts = [p for p in imp.module.split(".") if p]
    if not mod_parts:
        return []

    roots = _candidate_roots(source_path)
    targets = []
    method = "absolute"
    for r in roots:
        hit = _probe_module(r, mod_parts, known_files)
        if hit:
            targets.append(hit)
            if imp.kind == "from_import":
                for name in imp.imported_names:
                    if name == "*":
                        continue
                    sub_hit = _probe_module(r, [*mod_parts, name], known_files)
                    if sub_hit and sub_hit not in targets:
                        targets.append(sub_hit)
            break

    if targets:
        return [
            ResolvedImportRecord(
                source_path=source_path,
                module=imp.module,
                kind=imp.kind,
                line=imp.line,
                classification="internal",
                target_path=t,
                resolution_method=method,
            )
            for t in targets
        ]

    top_pkg = mod_parts[0]
    ext_cat = "stdlib" if top_pkg in _STDLIB_NAMES else "third_party"
    return [
        ResolvedImportRecord(
            source_path=source_path,
            module=imp.module,
            kind=imp.kind,
            line=imp.line,
            classification="external",
            package=top_pkg,
            external_category=ext_cat,
        )
    ]
