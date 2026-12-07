import posixpath
import re
from collections import Counter
from typing import Literal

from git import GitCommandError, Repo

from app.core.errors import InsufficientHistory
from app.schemas.impact import ComparisonResponse, ComparisonSummary, FileChange
from app.services.git_compare.commits import _git_env, get_commit_summary, resolve_commit_sha
from app.services.language_detector import SOURCE_CATEGORIES, detect_language

_LOCKFILES = frozenset(
    {
        "package-lock.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        "poetry.lock",
        "pipfile.lock",
        "cargo.lock",
        "go.sum",
    }
)
_CONFIG_FILES = frozenset(
    {
        "package.json",
        "pyproject.toml",
        "pom.xml",
        "build.gradle",
        "build.gradle.kts",
        "tsconfig.json",
        "jsconfig.json",
    }
)
_DOC_EXTS = frozenset({".md", ".rst", ".txt"})
_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


def is_test_path(path: str) -> bool:
    """Heuristic test file detector by path/name patterns."""
    norm = path.replace("\\", "/")
    parts = norm.split("/")
    dir_parts = {p.lower() for p in parts[:-1]}
    if dir_parts & {"test", "tests", "__tests__", "spec"}:
        return True
    if "src/test/" in norm.lower():
        return True
    name = parts[-1]
    lower = name.lower()
    if lower == "conftest.py":
        return True
    if lower.startswith("test_") and lower.endswith(".py"):
        return True
    if lower.endswith("_test.py"):
        return True
    for ext in (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"):
        if lower.endswith(f".test{ext}") or lower.endswith(f".spec{ext}"):
            return True
    if name.endswith(("Test.java", "Tests.java", "IT.java")):
        return True
    return False


def categorize_changed_file(
    path: str,
    ignore_dirs: set[str],
) -> Literal["ignored", "test", "source", "config", "docs", "other"]:
    parts = path.split("/")
    if any(p in ignore_dirs for p in parts[:-1]):
        return "ignored"
    basename = parts[-1]
    lower_base = basename.lower()
    if lower_base in _LOCKFILES:
        return "ignored"
    if is_test_path(path):
        return "test"
    lang_info = detect_language(path)
    if lang_info.category in SOURCE_CATEGORIES:
        return "source"
    if (
        lang_info.category == "data"
        or lower_base in _CONFIG_FILES
        or (lower_base.startswith("requirements") and lower_base.endswith(".txt"))
    ):
        return "config"
    ext = posixpath.splitext(lower_base)[1]
    if ext in _DOC_EXTS or path.lower().startswith("docs/"):
        return "docs"
    return "other"


def _is_ancestor(repo: Repo, a: str, b: str) -> bool:
    try:
        with repo.git.custom_environment(**_git_env()):
            repo.git.execute(["git", "merge-base", "--is-ancestor", a, b])
        return True
    except GitCommandError:
        return False


def compare_commits(
    repo: Repo,
    base_raw: str,
    target_raw: str,
    ignore_dirs: list[str] | tuple[str, ...],
    max_compare_files: int = 2000,
) -> ComparisonResponse:
    try:
        with repo.git.custom_environment(**_git_env()):
            total_commits = int(repo.git.execute(["git", "rev-list", "--count", "HEAD"]).strip())
    except (GitCommandError, ValueError) as exc:
        raise InsufficientHistory() from exc

    if total_commits < 2:
        raise InsufficientHistory()

    base_sha = resolve_commit_sha(repo, base_raw)
    target_sha = resolve_commit_sha(repo, target_raw)
    base_summary = get_commit_summary(repo, base_sha)
    target_summary = get_commit_summary(repo, target_sha)

    warnings: list[str] = []
    notes: list[str] = []

    if base_sha == target_sha:
        relationship: Literal["identical", "base_is_ancestor", "target_is_ancestor", "diverged"] = "identical"
        notes.append("Base and target refer to the same commit; no differences.")
        return ComparisonResponse(
            base=base_summary,
            target=target_summary,
            relationship=relationship,
            summary=ComparisonSummary(
                files_changed=0,
                added=0,
                modified=0,
                deleted=0,
                additions=0,
                deletions=0,
                binary_files=0,
                by_category={},
            ),
            files=[],
            truncated=False,
            warnings=warnings,
            notes=notes,
        )

    base_anc = _is_ancestor(repo, base_sha, target_sha)
    target_anc = _is_ancestor(repo, target_sha, base_sha)
    if base_anc:
        relationship = "base_is_ancestor"
    elif target_anc:
        relationship = "target_is_ancestor"
        warnings.append(
            "Target is an ancestor of base (reversed comparison); this is a direct tree comparison."
        )
    else:
        relationship = "diverged"
        warnings.append(
            "Base and target have diverged; this is a direct tree comparison between two commits."
        )

    with repo.git.custom_environment(**_git_env()):
        raw_status = repo.git.execute(
            [
                "git",
                "diff",
                "--name-status",
                "-z",
                "--no-renames",
                "--no-ext-diff",
                "--no-textconv",
                base_sha,
                target_sha,
            ]
        )
        raw_numstat = repo.git.execute(
            [
                "git",
                "diff",
                "--numstat",
                "-z",
                "--no-renames",
                "--no-ext-diff",
                "--no-textconv",
                base_sha,
                target_sha,
            ]
        )

    # Parse -z name-status: status\0path\0
    status_tokens = [t for t in raw_status.split("\x00") if t != ""]
    status_by_path: dict[str, Literal["added", "modified", "deleted"]] = {}
    i = 0
    while i + 1 < len(status_tokens):
        code = status_tokens[i]
        path = status_tokens[i + 1]
        i += 2
        if code == "A":
            status_by_path[path] = "added"
        elif code in ("M", "T"):
            status_by_path[path] = "modified"
        elif code == "D":
            status_by_path[path] = "deleted"
        else:
            warnings.append(f"Ignored diff status '{code}' for {path}.")

    # Parse -z numstat: add\tdel\tpath\0
    numstat_by_path: dict[str, tuple[int, int, bool]] = {}
    for entry in raw_numstat.split("\x00"):
        if not entry:
            continue
        parts = entry.split("\t", 2)
        if len(parts) != 3:
            continue
        add_s, del_s, path = parts
        if add_s == "-" or del_s == "-":
            numstat_by_path[path] = (0, 0, True)
        else:
            numstat_by_path[path] = (int(add_s), int(del_s), False)

    ignore_set = set(ignore_dirs)
    all_changes: list[FileChange] = []
    added_cnt = modified_cnt = deleted_cnt = 0
    total_additions = total_deletions = binary_cnt = 0
    cat_counts: Counter[str] = Counter()

    for path in sorted(status_by_path.keys()):
        st = status_by_path[path]
        adds, dels, is_bin = numstat_by_path.get(path, (0, 0, False))
        lang = detect_language(path).name
        cat = categorize_changed_file(path, ignore_set)

        if st == "added":
            added_cnt += 1
        elif st == "modified":
            modified_cnt += 1
        else:
            deleted_cnt += 1

        total_additions += adds
        total_deletions += dels
        if is_bin:
            binary_cnt += 1
        cat_counts[cat] += 1

        all_changes.append(
            FileChange(
                path=path,
                status=st,
                category=cat,
                language=lang,
                additions=adds,
                deletions=dels,
                is_binary=is_bin,
            )
        )

    truncated = len(all_changes) > max_compare_files
    if truncated:
        warnings.append(
            f"Comparison file list truncated to {max_compare_files} of {len(all_changes)} files."
        )

    return ComparisonResponse(
        base=base_summary,
        target=target_summary,
        relationship=relationship,
        summary=ComparisonSummary(
            files_changed=len(all_changes),
            added=added_cnt,
            modified=modified_cnt,
            deleted=deleted_cnt,
            additions=total_additions,
            deletions=total_deletions,
            binary_files=binary_cnt,
            by_category=dict(cat_counts),
        ),
        files=all_changes[:max_compare_files],
        truncated=truncated,
        warnings=warnings,
        notes=notes,
    )


def get_changed_line_ranges(
    repo: Repo,
    base_sha: str,
    target_sha: str,
    paths: list[str],
    max_diff_bytes: int = 20_000_000,
) -> tuple[dict[str, list[tuple[int, int]]], list[str]]:
    """Return target-side changed line ranges [(start, end)] per file."""
    ranges: dict[str, list[tuple[int, int]]] = {}
    warnings: list[str] = []
    if not paths:
        return ranges, warnings

    batch_size = 100
    for idx in range(0, len(paths), batch_size):
        batch = paths[idx : idx + batch_size]
        cmd = [
            "git",
            "diff",
            "-U0",
            "--no-color",
            "--no-ext-diff",
            "--no-textconv",
            "--no-renames",
            base_sha,
            target_sha,
            "--",
            *batch,
        ]
        with repo.git.custom_environment(**_git_env()):
            raw = repo.git.execute(cmd)

        if len(raw.encode("utf-8", errors="replace")) > max_diff_bytes:
            warnings.append(
                "Diff output exceeded MAX_DIFF_BYTES for a batch; changed-function complexity skipped for those files."
            )
            continue

        current_file: str | None = None
        for line in raw.splitlines():
            if line.startswith("+++ b/"):
                current_file = line[6:].rstrip("\t")
                ranges.setdefault(current_file, [])
            elif line.startswith("+++ /dev/null"):
                current_file = None
            elif line.startswith("@@ ") and current_file is not None:
                m = _HUNK_RE.match(line)
                if m:
                    c = int(m.group(1))
                    d = int(m.group(2)) if m.group(2) is not None else 1
                    if d == 0:
                        ranges[current_file].append((c, c + 1))
                    else:
                        ranges[current_file].append((c, c + d - 1))

    return ranges, warnings
