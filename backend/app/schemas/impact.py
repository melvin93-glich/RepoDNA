from typing import Literal

from pydantic import BaseModel, Field


class CommitSummary(BaseModel):
    sha: str
    short_sha: str
    subject: str
    author_name: str
    authored_at: str
    parent_count: int


class CommitsResponse(BaseModel):
    items: list[CommitSummary]
    total: int
    limit: int
    offset: int
    has_more: bool
    analyzed_commit_sha: str | None = None


class CompareRequest(BaseModel):
    base: str
    target: str


class FileChange(BaseModel):
    path: str
    status: Literal["added", "modified", "deleted"]
    category: Literal["ignored", "test", "source", "config", "docs", "other"]
    language: str
    additions: int
    deletions: int
    is_binary: bool = False


class ComparisonSummary(BaseModel):
    files_changed: int
    added: int
    modified: int
    deleted: int
    additions: int
    deletions: int
    binary_files: int
    by_category: dict[str, int]


class ComparisonResponse(BaseModel):
    base: CommitSummary
    target: CommitSummary
    relationship: Literal["identical", "base_is_ancestor", "target_is_ancestor", "diverged"]
    summary: ComparisonSummary
    files: list[FileChange]
    truncated: bool
    warnings: list[str]
    notes: list[str]


class ImpactRequest(BaseModel):
    base: str
    target: str
    max_depth: int = Field(default=3, ge=1, le=6)


class GraphBasisInfo(BaseModel):
    sha: str
    source: Literal["stored_analysis", "snapshot"]


class GraphBasis(BaseModel):
    target: GraphBasisInfo | None = None
    base: GraphBasisInfo | None = None


class ImportEvidenceItem(BaseModel):
    changed_file: str
    import_lines: list[int]


class AffectedFile(BaseModel):
    path: str
    language: str
    impact_level: Literal["direct", "indirect"]
    distance: int
    reached_from: list[str]
    path_chain: list[str]
    import_evidence: list[ImportEvidenceItem] = []
    imports_deleted_file: bool = False
    deleted_files: list[str] = []
    is_test_file: bool = False
    in_cycle: bool = False
    dependents_count: int = 0
    pagerank_percentile: float = 0.0
    reason: str


class Notice(BaseModel):
    code: str
    severity: Literal["info", "warning"]
    message: str
    paths: list[str] | None = None


class ImpactCounts(BaseModel):
    changed_analyzed: int
    direct: int
    indirect: int
    truncated: bool


class ImpactSection(BaseModel):
    status: Literal["ok", "unavailable", "not_applicable"]
    reason: str | None = None
    graph_basis: GraphBasis | None = None
    max_depth: int
    counts: ImpactCounts
    direct: list[AffectedFile]
    indirect: list[AffectedFile]
    notices: list[Notice]


class ChangedFunction(BaseModel):
    path: str
    qualified_name: str
    start_line: int
    end_line: int
    cyclomatic_complexity: int
    max_nesting_depth: int


class ChangedFunctionsSection(BaseModel):
    status: Literal["ok", "unavailable", "not_applicable"]
    reason: str | None = None
    items: list[ChangedFunction]


class RiskFactor(BaseModel):
    id: str
    label: str
    weight: int
    available: bool
    raw_value: float | int | None = None
    raw_unit: str | None = None
    normalized: float | None = None
    points: float | None = None
    explanation: str
    kind: Literal["measured_input"] = "measured_input"


class RiskThresholds(BaseModel):
    medium_from: int = 30
    high_from: int = 60


class RiskAssessment(BaseModel):
    status: Literal["ok", "not_applicable"]
    reason: str | None = None
    score: float | None = None
    category: Literal["Low", "Medium", "High"] | None = None
    thresholds: RiskThresholds = RiskThresholds()
    data_completeness: float
    factors: list[RiskFactor]
    formula_text: str
    disclaimer: str
    limitations: list[str]


class TestTarget(BaseModel):
    path: str
    kind: Literal[
        "existing_test_to_run",
        "changed_source_without_detected_test",
        "high_importance_affected_file",
    ]
    reason: str
    related_changed_files: list[str]


class TestGuidanceSection(BaseModel):
    status: Literal["ok", "unavailable", "not_applicable"]
    test_files_detected: int
    detection_method: str
    targets: list[TestTarget]
    disclaimer: str


class LabelsSection(BaseModel):
    measured: list[str]
    estimated: list[str]


class ImpactResponse(BaseModel):
    comparison: ComparisonResponse
    impact: ImpactSection
    changed_functions: ChangedFunctionsSection
    risk: RiskAssessment
    test_guidance: TestGuidanceSection
    labels: LabelsSection
    warnings: list[str]
    timings_ms: dict[str, int]
