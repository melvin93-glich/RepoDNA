import logging
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from git import GitCommandError, InvalidGitRepositoryError, Repo

from app.schemas.analysis import (
    ContributorStat,
    FileHistory,
    HeuristicIndicators,
    RepoHistory,
)

logger = logging.getLogger(__name__)

_KEYWORDS: dict[str, re.Pattern[str]] = {
    "bug": re.compile(r"\bbug\b", re.IGNORECASE),
    "fix": re.compile(r"\bfix(?:es|ed)?\b", re.IGNORECASE),
    "bugfix": re.compile(r"\bbugfix\b", re.IGNORECASE),
    "hotfix": re.compile(r"\bhotfix\b", re.IGNORECASE),
    "revert": re.compile(r"\brevert\b", re.IGNORECASE),
}

_HEURISTIC_NOTES = (
    "Heuristic keyword matches only (case-insensitive word-boundary regexes for "
    "bug, fix/fixes/fixed, bugfix, hotfix, revert); not confirmed bugs."
)


def _parse_iso_utc(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _unavailable_history(warning: str | None = None) -> RepoHistory:
    return RepoHistory(
        history_available=False,
        total_commits=0,
        commits_analyzed=0,
        truncated=False,
        total_contributors=0,
        first_commit_date=None,
        latest_commit_date=None,
        age_days=None,
        active_span_days=None,
        top_contributors=[],
        heuristic_indicators=HeuristicIndicators(
            keyword_counts={k: 0 for k in _KEYWORDS},
            indicator_commit_count=0,
        ),
        files=[],
        notes=warning or _HEURISTIC_NOTES,
    )


class GitHistoryAnalyzer:
    """Extracts repository-level and file-level Git history using git log --numstat."""

    def __init__(self, max_commits: int = 20000, recent_churn_days: int = 90) -> None:
        self._max_commits = max_commits
        self._recent_churn_days = recent_churn_days

    def analyze(
        self,
        repo_path: Path,
        current_files: set[str],
        now: datetime | None = None,
    ) -> RepoHistory:
        reference_now = now or datetime.now(timezone.utc)
        if reference_now.tzinfo is None:
            reference_now = reference_now.replace(tzinfo=timezone.utc)

        try:
            repo = Repo(repo_path)
        except (InvalidGitRepositoryError, GitCommandError) as exc:
            logger.warning("Invalid git repository at %s: %s", repo_path, exc)
            return _unavailable_history("Git repository metadata is invalid or unavailable.")

        try:
            total_commits = int(repo.git.rev_list("--count", "HEAD").strip())
        except (GitCommandError, ValueError):
            return _unavailable_history("Repository has no commits on HEAD.")

        if total_commits == 0:
            return _unavailable_history("Repository has 0 commits.")

        try:
            raw_log = repo.git.execute(
                [
                    "git",
                    "-c",
                    "core.quotepath=false",
                    "log",
                    "--no-renames",
                    "--numstat",
                    f"--max-count={self._max_commits}",
                    "--pretty=format:%x1e%H%x1f%aE%x1f%aI%x1f%s",
                ]
            )
        except GitCommandError as exc:
            logger.warning("git log failed: %s", exc)
            return _unavailable_history("Failed to read git commit history.")

        commits_analyzed = 0
        truncated = total_commits > self._max_commits
        contributor_counts: Counter[str] = Counter()
        keyword_counts: dict[str, int] = {k: 0 for k in _KEYWORDS}
        indicator_commit_count = 0

        first_dt: datetime | None = None
        latest_dt: datetime | None = None

        # Per-file accumulators for files in current_files
        file_commits: dict[str, int] = defaultdict(int)
        file_authors: dict[str, set[str]] = defaultdict(set)
        file_first_dt: dict[str, datetime] = {}
        file_last_dt: dict[str, datetime] = {}
        file_last_hash: dict[str, str] = {}
        file_additions: dict[str, int] = defaultdict(int)
        file_deletions: dict[str, int] = defaultdict(int)
        file_recent_changes: dict[str, int] = defaultdict(int)
        file_fix_commits: dict[str, int] = defaultdict(int)

        recent_cutoff_seconds = self._recent_churn_days * 86400

        records = [r for r in raw_log.split("\x1e") if r.strip()]
        for record in records:
            lines = record.splitlines()
            header = lines[0]
            parts = header.split("\x1f", 3)
            if len(parts) < 4:
                continue

            commit_hash, author_email_raw, date_str, subject = parts
            author_email = author_email_raw.strip().lower() or "unknown"
            try:
                commit_dt = _parse_iso_utc(date_str.strip())
            except ValueError:
                continue

            commits_analyzed += 1
            contributor_counts[author_email] += 1

            if first_dt is None or commit_dt < first_dt:
                first_dt = commit_dt
            if latest_dt is None or commit_dt > latest_dt:
                latest_dt = commit_dt

            matched_any_keyword = False
            for kw, pattern in _KEYWORDS.items():
                if pattern.search(subject):
                    keyword_counts[kw] += 1
                    matched_any_keyword = True
            if matched_any_keyword:
                indicator_commit_count += 1

            is_recent = (reference_now - commit_dt).total_seconds() <= recent_cutoff_seconds
            short_hash = commit_hash[:7]

            for stat_line in lines[1:]:
                if not stat_line.strip():
                    continue
                stat_parts = stat_line.split("\t", 2)
                if len(stat_parts) != 3:
                    continue
                add_s, del_s, path_str = stat_parts
                if path_str not in current_files:
                    continue

                added = 0 if add_s == "-" else int(add_s)
                deleted = 0 if del_s == "-" else int(del_s)

                file_commits[path_str] += 1
                file_authors[path_str].add(author_email)
                file_additions[path_str] += added
                file_deletions[path_str] += deleted
                if is_recent:
                    file_recent_changes[path_str] += added + deleted
                if matched_any_keyword:
                    file_fix_commits[path_str] += 1

                if path_str not in file_first_dt or commit_dt < file_first_dt[path_str]:
                    file_first_dt[path_str] = commit_dt
                if path_str not in file_last_dt or commit_dt > file_last_dt[path_str]:
                    file_last_dt[path_str] = commit_dt
                    file_last_hash[path_str] = short_hash

        age_days = (
            max(0.0, (reference_now - first_dt).total_seconds() / 86400.0)
            if first_dt is not None
            else None
        )
        active_span_days = (
            max(0.0, (latest_dt - first_dt).total_seconds() / 86400.0)
            if first_dt is not None and latest_dt is not None
            else None
        )

        top_contributors = [
            ContributorStat(email=email, commits=count)
            for email, count in contributor_counts.most_common(10)
        ]

        file_histories: list[FileHistory] = []
        for path_str in sorted(file_commits.keys()):
            f_first = file_first_dt[path_str]
            f_last = file_last_dt[path_str]
            span_days = max((f_last - f_first).total_seconds() / 86400.0, 1.0)
            c_count = file_commits[path_str]
            adds = file_additions[path_str]
            dels = file_deletions[path_str]
            file_histories.append(
                FileHistory(
                    path=path_str,
                    commit_count=c_count,
                    author_count=len(file_authors[path_str]),
                    first_modified=f_first.isoformat(),
                    last_modified=f_last.isoformat(),
                    last_commit_hash=file_last_hash[path_str],
                    additions=adds,
                    deletions=dels,
                    total_changes=adds + dels,
                    recent_changes=file_recent_changes[path_str],
                    change_frequency=round((c_count / span_days) * 30.0, 2),
                    heuristic_fix_commits=file_fix_commits[path_str],
                )
            )

        return RepoHistory(
            history_available=True,
            total_commits=total_commits,
            commits_analyzed=commits_analyzed,
            truncated=truncated,
            total_contributors=len(contributor_counts),
            first_commit_date=first_dt.isoformat() if first_dt else None,
            latest_commit_date=latest_dt.isoformat() if latest_dt else None,
            age_days=round(age_days, 2) if age_days is not None else None,
            active_span_days=round(active_span_days, 2) if active_span_days is not None else None,
            top_contributors=top_contributors,
            heuristic_indicators=HeuristicIndicators(
                keyword_counts=keyword_counts,
                indicator_commit_count=indicator_commit_count,
            ),
            files=file_histories,
            notes=_HEURISTIC_NOTES,
        )
