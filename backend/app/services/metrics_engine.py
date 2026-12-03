from app.schemas.analysis import (
    ChurnMetrics,
    FileRankItem,
    LanguageBreakdownItem,
    MetricsTotals,
    Rankings,
    RepoHistory,
    RepositoryMetrics,
)
from app.services.language_detector import SOURCE_CATEGORIES
from app.services.scanner import ScanResult

_DEFINITIONS: dict[str, str] = {
    "recognized_file": "A non-binary file whose extension maps to a supported language.",
    "source_file": "A recognized file in category programming, markup, or style (excludes JSON/YAML).",
    "comment_ratio": "comment_lines / max(code_lines + comment_lines, 1)",
    "total_changes": "RepoDNA simple line-based churn: additions + deletions across analyzed commits (not an industry-standard metric).",
    "churn_per_commit": "total_changes / max(commits_analyzed, 1)",
    "change_frequency": "commit_count / max(file_span_days, 1) * 30 (commits per 30 days over the file's own first-to-last modified span).",
}


class MetricsEngine:
    """Pure aggregation over ScanResult and RepoHistory."""

    def compute(self, scan: ScanResult, history: RepoHistory) -> RepositoryMetrics:
        total_lines = sum(f.total_lines for f in scan.files)
        blank_lines = sum(f.blank_lines for f in scan.files)
        comment_lines = sum(f.comment_lines for f in scan.files)
        code_lines = sum(f.code_lines for f in scan.files)
        total_size_bytes = sum(f.size_bytes for f in scan.files)
        comment_ratio = round(comment_lines / max(code_lines + comment_lines, 1), 4)

        totals = MetricsTotals(
            total_files=scan.total_files,
            recognized_files=scan.recognized_files,
            source_files=scan.source_files,
            binary_files=scan.binary_files,
            unknown_files=scan.unknown_files,
            total_lines=total_lines,
            blank_lines=blank_lines,
            comment_lines=comment_lines,
            code_lines=code_lines,
            total_size_bytes=total_size_bytes,
            comment_ratio=comment_ratio,
        )

        language_breakdown: list[LanguageBreakdownItem] = []
        for item in scan.language_breakdown.values():
            share = round((item.code_lines / code_lines) * 100.0, 2) if code_lines > 0 else 0.0
            language_breakdown.append(
                LanguageBreakdownItem(
                    language=item.language,
                    category=item.category,
                    files=item.files,
                    total_lines=item.total_lines,
                    code_lines=item.code_lines,
                    blank_lines=item.blank_lines,
                    comment_lines=item.comment_lines,
                    size_bytes=item.size_bytes,
                    share_percent=share,
                )
            )
        language_breakdown.sort(key=lambda x: (-x.code_lines, x.language))

        source_files = [f for f in scan.files if f.category in SOURCE_CATEGORIES]
        largest_source_files = [
            FileRankItem(path=f.path, value=f.code_lines)
            for f in sorted(source_files, key=lambda x: (-x.code_lines, x.path))[:10]
        ]

        if history.history_available:
            total_additions = sum(f.additions for f in history.files)
            total_deletions = sum(f.deletions for f in history.files)
            total_changes = total_additions + total_deletions
            recent_changes = sum(f.recent_changes for f in history.files)
            churn_per_commit = round(total_changes / max(history.commits_analyzed, 1), 2)
            churn: ChurnMetrics | None = ChurnMetrics(
                total_additions=total_additions,
                total_deletions=total_deletions,
                total_changes=total_changes,
                recent_changes=recent_changes,
                churn_per_commit=churn_per_commit,
            )
            most_changed = [
                FileRankItem(path=f.path, value=f.total_changes)
                for f in sorted(history.files, key=lambda x: (-x.total_changes, x.path))[:10]
            ]
            most_committed = [
                FileRankItem(path=f.path, value=f.commit_count)
                for f in sorted(history.files, key=lambda x: (-x.commit_count, x.path))[:10]
            ]
            most_authors = [
                FileRankItem(path=f.path, value=f.author_count)
                for f in sorted(history.files, key=lambda x: (-x.author_count, x.path))[:10]
            ]
        else:
            churn = None
            most_changed = None
            most_committed = None
            most_authors = None

        rankings = Rankings(
            largest_source_files=largest_source_files,
            most_changed_files=most_changed,
            most_committed_files=most_committed,
            most_authors_files=most_authors,
        )

        return RepositoryMetrics(
            totals=totals,
            language_breakdown=language_breakdown,
            churn=churn,
            rankings=rankings,
            definitions=dict(_DEFINITIONS),
        )
