import json
import posixpath
import re
from dataclasses import dataclass
from pathlib import Path

from app.schemas.code import ImportStatement
from app.schemas.dependencies import ResolvedImportRecord
from app.utils.paths import safe_relative

_JS_EXTENSIONS = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")
_TS_SIBLING_MAP = {
    ".js": (".ts", ".tsx"),
    ".jsx": (".tsx", ".ts"),
    ".mjs": (".ts", ".tsx"),
    ".cjs": (".ts", ".tsx"),
}

_LINE_COMMENT_RE = re.compile(r"//[^\n]*")
_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_TRAILING_COMMA_RE = re.compile(r",\s*([}\]])")


@dataclass
class TsConfig:
    config_dir: str
    base_url: str | None
    paths: dict[str, list[str]]


def _parse_lenient_json(text: str) -> dict:
    no_block = _BLOCK_COMMENT_RE.sub("", text)
    no_line = _LINE_COMMENT_RE.sub("", no_block)
    clean = _TRAILING_COMMA_RE.sub(r"\1", no_line)
    data = json.loads(clean)
    return data if isinstance(data, dict) else {}


def load_tsconfig_map(
    root: Path | None,
    known_dirs: set[str],
    warnings: list[str],
) -> dict[str, TsConfig]:
    """Load tsconfig.json / jsconfig.json from known directories (best-effort, data only)."""
    if root is None:
        return {}
    configs: dict[str, TsConfig] = {}
    for d in sorted(known_dirs):
        for fname in ("tsconfig.json", "jsconfig.json"):
            rel = posixpath.join(d, fname) if d else fname
            fp = root / rel
            if not fp.is_file() or fp.is_symlink() or safe_relative(root, fp) is None:
                continue
            try:
                raw = fp.read_text(encoding="utf-8", errors="replace")
                data = _parse_lenient_json(raw)
                opts = data.get("compilerOptions") or {}
                if not isinstance(opts, dict):
                    opts = {}
                base_url = opts.get("baseUrl")
                if not isinstance(base_url, str):
                    base_url = None
                raw_paths = opts.get("paths")
                paths: dict[str, list[str]] = {}
                if isinstance(raw_paths, dict):
                    for k, v in raw_paths.items():
                        if isinstance(k, str) and isinstance(v, list):
                            paths[k] = [str(item) for item in v if isinstance(item, str)]
                configs[d] = TsConfig(config_dir=d, base_url=base_url, paths=paths)
                break
            except Exception as exc:
                warnings.append(f"Failed to parse {rel}: {exc}")
    return configs


def _nearest_tsconfig(source_path: str, configs: dict[str, TsConfig]) -> TsConfig | None:
    cur = posixpath.dirname(source_path)
    while True:
        if cur in configs:
            return configs[cur]
        if not cur:
            break
        cur = posixpath.dirname(cur)
    return None


def _probe_js_path(candidate: str, known_files: set[str]) -> str | None:
    norm = posixpath.normpath(candidate)
    if norm.startswith("../") or norm == "..":
        return None
    if norm in known_files:
        return norm

    # If ends in .js/.jsx/.mjs/.cjs, also try TS siblings
    for ext, siblings in _TS_SIBLING_MAP.items():
        if norm.endswith(ext):
            stem = norm[: -len(ext)]
            for sib in siblings:
                if f"{stem}{sib}" in known_files:
                    return f"{stem}{sib}"

    # Try appending extensions
    for ext in _JS_EXTENSIONS:
        if f"{norm}{ext}" in known_files:
            return f"{norm}{ext}"

    # Try directory index.*
    for ext in _JS_EXTENSIONS:
        idx = posixpath.join(norm, f"index{ext}")
        if idx in known_files:
            return idx

    return None


def _external_package_name(specifier: str) -> str:
    if specifier.startswith("node:"):
        return specifier
    parts = specifier.split("/")
    if specifier.startswith("@") and len(parts) >= 2:
        return f"{parts[0]}/{parts[1]}"
    return parts[0]


def resolve_js_import(
    source_path: str,
    imp: ImportStatement,
    known_files: set[str],
    tsconfigs: dict[str, TsConfig],
) -> list[ResolvedImportRecord]:
    spec = imp.module.strip()
    if not spec:
        return []

    if spec.startswith("./") or spec.startswith("../") or spec in (".", ".."):
        base_dir = posixpath.dirname(source_path)
        joined = posixpath.join(base_dir, spec) if base_dir else spec
        hit = _probe_js_path(joined, known_files)
        if hit:
            return [
                ResolvedImportRecord(
                    source_path=source_path,
                    module=spec,
                    kind=imp.kind,
                    line=imp.line,
                    classification="internal",
                    target_path=hit,
                    resolution_method="relative",
                )
            ]
        return [
            ResolvedImportRecord(
                source_path=source_path,
                module=spec,
                kind=imp.kind,
                line=imp.line,
                classification="unresolved",
                resolution_method="relative",
            )
        ]

    # Try tsconfig paths / baseUrl
    cfg = _nearest_tsconfig(source_path, tsconfigs)
    if cfg is not None:
        base_root = (
            posixpath.normpath(posixpath.join(cfg.config_dir, cfg.base_url))
            if cfg.base_url
            else cfg.config_dir
        )
        if base_root == ".":
            base_root = ""

        for pattern, targets in cfg.paths.items():
            matched_rest: str | None = None
            if "*" in pattern:
                prefix, suffix = pattern.split("*", 1)
                if spec.startswith(prefix) and spec.endswith(suffix):
                    matched_rest = spec[len(prefix) : len(spec) - len(suffix) if suffix else None]
            elif spec == pattern:
                matched_rest = ""

            if matched_rest is not None:
                for tgt in targets:
                    expanded = tgt.replace("*", matched_rest) if "*" in tgt else tgt
                    cand = posixpath.join(base_root, expanded) if base_root else expanded
                    hit = _probe_js_path(cand, known_files)
                    if hit:
                        return [
                            ResolvedImportRecord(
                                source_path=source_path,
                                module=spec,
                                kind=imp.kind,
                                line=imp.line,
                                classification="internal",
                                target_path=hit,
                                resolution_method="tsconfig_paths",
                            )
                        ]
                return [
                    ResolvedImportRecord(
                        source_path=source_path,
                        module=spec,
                        kind=imp.kind,
                        line=imp.line,
                        classification="unresolved",
                        resolution_method="tsconfig_paths",
                    )
                ]

        if cfg.base_url:
            cand = posixpath.join(base_root, spec) if base_root else spec
            hit = _probe_js_path(cand, known_files)
            if hit:
                return [
                    ResolvedImportRecord(
                        source_path=source_path,
                        module=spec,
                        kind=imp.kind,
                        line=imp.line,
                        classification="internal",
                        target_path=hit,
                        resolution_method="tsconfig_baseurl",
                    )
                ]

    return [
        ResolvedImportRecord(
            source_path=source_path,
            module=spec,
            kind=imp.kind,
            line=imp.line,
            classification="external",
            package=_external_package_name(spec),
        )
    ]
