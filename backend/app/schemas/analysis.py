from pydantic import BaseModel

from app.schemas.code import CodeAnalysis
from app.schemas.dependencies import DependencyAnalysis


class AnalyzeRequest(BaseModel):
    url: str


class FileMetrics(BaseModel):
    path: str
    language: str
    category: str
    extension: str
    size_bytes: int
    total_lines: int
    blank_lines: int
    comment_lines: int
    code_lines: int


class FileHistory(BaseModel):
    path: str
    commit_count: int
    author_count: int
    first_modified: str
    last_modified: str
    last_commit_hash: str
    additions: int
    deletions: int
    total_changes: int
    recent_changes: int
    change_frequency: float
    heuristic_fix_commits: int


class ContributorStat(BaseModel):
    email: str
    commits: int


class HeuristicIndicators(BaseModel):
    keyword_counts: dict[str, int]
    indicator_commit_count: int


class RepoHistory(BaseModel):
    history_available: bool
    total_commits: int
    commits_analyzed: int
    truncated: bool
    total_contributors: int
    first_commit_date: str | None
    latest_commit_date: str | None
    age_days: float | None
    active_span_days: float | None
    top_contributors: list[ContributorStat]
    heuristic_indicators: HeuristicIndicators
    files: list[FileHistory]
    notes: str


class LanguageBreakdownItem(BaseModel):
    language: str
    category: str
    files: int
    total_lines: int
    code_lines: int
    blank_lines: int
    comment_lines: int
    size_bytes: int
    share_percent: float


class MetricsTotals(BaseModel):
    total_files: int
    recognized_files: int
    source_files: int
    binary_files: int
    unknown_files: int
    total_lines: int
    blank_lines: int
    comment_lines: int
    code_lines: int
    total_size_bytes: int
    comment_ratio: float


class ChurnMetrics(BaseModel):
    total_additions: int
    total_deletions: int
    total_changes: int
    recent_changes: int
    churn_per_commit: float


class FileRankItem(BaseModel):
    path: str
    value: int


class Rankings(BaseModel):
    largest_source_files: list[FileRankItem]
    most_changed_files: list[FileRankItem] | None
    most_committed_files: list[FileRankItem] | None
    most_authors_files: list[FileRankItem] | None


class RepositoryMetrics(BaseModel):
    totals: MetricsTotals
    language_breakdown: list[LanguageBreakdownItem]
    churn: ChurnMetrics | None
    rankings: Rankings
    definitions: dict[str, str]


class AnalysisResult(BaseModel):
    repository_id: str
    owner: str
    repo: str
    url: str
    analyzed_at: str
    analyzed_commit_sha: str | None = None
    files: list[FileMetrics]
    history: RepoHistory
    metrics: RepositoryMetrics
    warnings: list[str]
    timings_ms: dict[str, int]
    code_analysis: CodeAnalysis | None = None
    dependency_analysis: DependencyAnalysis | None = None
    code_analysis_status: str = "disabled"
    dependency_status: str = "disabled"


class AnalyzeResponse(BaseModel):
    repository_id: str
    status: str = "completed"
    owner: str
    repo: str
    url: str
    analyzed_at: str
    analyzed_commit_sha: str | None = None
    summary: MetricsTotals
    warnings: list[str]
    code_analysis_status: str = "disabled"
    dependency_status: str = "disabled"
    total_functions: int = 0
    total_classes: int = 0
    internal_dependency_edges: int = 0


class RepositoryDetailResponse(BaseModel):
    repository_id: str
    owner: str
    repo: str
    url: str
    analyzed_at: str
    analyzed_commit_sha: str | None = None
    summary: MetricsTotals
    warnings: list[str]
    history_available: bool
    code_analysis_status: str = "disabled"
    dependency_status: str = "disabled"
    total_functions: int = 0
    total_classes: int = 0
    internal_dependency_edges: int = 0


class FilesResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[FileMetrics]


class HistoryResponse(BaseModel):
    history_available: bool
    total_commits: int
    commits_analyzed: int
    truncated: bool
    total_contributors: int
    first_commit_date: str | None
    latest_commit_date: str | None
    age_days: float | None
    active_span_days: float | None
    top_contributors: list[ContributorStat]
    heuristic_indicators: HeuristicIndicators
    notes: str
    total_files: int
    limit: int
    offset: int
    files: list[FileHistory]


class MetricsResponse(RepositoryMetrics):
    pass


class HealthResponse(BaseModel):
    status: str
    version: str
