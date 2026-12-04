from app.schemas.code import FileCodeAnalysis, ImportStatement
from app.schemas.dependencies import ResolvedImportRecord


def build_java_index(files: list[FileCodeAnalysis]) -> tuple[dict[str, str], dict[str, list[str]]]:
    """Return (fqn_to_path, package_to_paths) for parsed Java files."""
    fqn_to_path: dict[str, str] = {}
    pkg_to_paths: dict[str, list[str]] = {}
    for f in files:
        if f.language != "Java":
            continue
        pkg = f.package_name or ""
        if pkg:
            pkg_to_paths.setdefault(pkg, []).append(f.path)
        for cls in f.classes:
            fqn = f"{pkg}.{cls.name}" if pkg else cls.name
            fqn_to_path[fqn] = f.path
    return fqn_to_path, pkg_to_paths


def resolve_java_import(
    source_path: str,
    imp: ImportStatement,
    fqn_to_path: dict[str, str],
    pkg_to_paths: dict[str, list[str]],
) -> list[ResolvedImportRecord]:
    mod = imp.module.strip()
    if not mod:
        return []

    if imp.is_wildcard:
        pkg = mod[:-2] if mod.endswith(".*") else mod
        targets = pkg_to_paths.get(pkg, [])
        if targets:
            return [
                ResolvedImportRecord(
                    source_path=source_path,
                    module=mod,
                    kind=imp.kind,
                    line=imp.line,
                    classification="internal",
                    target_path=t,
                    resolution_method="java_wildcard",
                )
                for t in targets
            ]
    else:
        lookup = mod.rsplit(".", 1)[0] if imp.kind == "static_import" and "." in mod else mod
        target = fqn_to_path.get(lookup)
        if target:
            return [
                ResolvedImportRecord(
                    source_path=source_path,
                    module=mod,
                    kind=imp.kind,
                    line=imp.line,
                    classification="internal",
                    target_path=target,
                    resolution_method="java_fqn",
                )
            ]

    parts = [p for p in mod.split(".") if p and p != "*"]
    pkg_label = ".".join(parts[:2]) if len(parts) >= 2 else (parts[0] if parts else mod)
    return [
        ResolvedImportRecord(
            source_path=source_path,
            module=mod,
            kind=imp.kind,
            line=imp.line,
            classification="external",
            package=pkg_label,
        )
    ]
