from typing import Literal

from pydantic import BaseModel


class ResolvedImportRecord(BaseModel):
    source_path: str
    module: str
    kind: str
    line: int
    classification: Literal["internal", "external", "unresolved"]
    target_path: str | None = None
    package: str | None = None
    external_category: Literal["stdlib", "third_party"] | None = None
    resolution_method: str | None = None


class DependencyNode(BaseModel):
    id: str
    label: str
    directory: str
    language: str
    dependency_count: int
    dependent_count: int
    degree_centrality: float
    pagerank: float


class DependencyEdge(BaseModel):
    source: str
    target: str
    import_count: int
    import_lines: list[int] = []


class CircularDependencyGroup(BaseModel):
    size: int
    files: list[str]


class ExternalPackageStat(BaseModel):
    package: str
    category: Literal["stdlib", "third_party"] | None = None
    importing_file_count: int
    import_count: int


class DependencyRankItem(BaseModel):
    path: str
    language: str
    value: float


class DependencySummary(BaseModel):
    node_count: int
    edge_count: int
    isolated_file_count: int
    weakly_connected_components: int
    density: float
    circular_dependency_group_count: int
    circular_dependency_groups: list[CircularDependencyGroup]
    total_internal_imports: int
    total_external_imports: int
    total_unresolved_imports: int
    top_external_packages: list[ExternalPackageStat]
    most_dependents: list[DependencyRankItem]
    most_dependencies: list[DependencyRankItem]
    highest_degree_centrality: list[DependencyRankItem]
    highest_pagerank: list[DependencyRankItem]
    warnings: list[str]
    definitions: dict[str, str]


class DependencyAnalysis(BaseModel):
    status: Literal["completed", "failed", "disabled"]
    summary: DependencySummary
    nodes: list[DependencyNode]
    edges: list[DependencyEdge]
    imports_by_file: dict[str, list[ResolvedImportRecord]]


class DependencyGraphNodeOut(BaseModel):
    id: str
    label: str
    directory: str
    language: str
    dependency_count: int
    dependent_count: int
    degree_centrality: float
    pagerank: float


class DependencyGraphEdgeOut(BaseModel):
    source: str
    target: str
    import_count: int


class DependencyGraphResponse(BaseModel):
    nodes: list[DependencyGraphNodeOut]
    edges: list[DependencyGraphEdgeOut]
    total_nodes: int
    shown_nodes: int
    total_edges: int
    shown_edges: int
    truncated: bool
    truncation_note: str | None = None


class FileDependencyItem(BaseModel):
    path: str
    language: str
    import_count: int
    import_lines: list[int]


class ExternalImportGroup(BaseModel):
    package: str
    category: Literal["stdlib", "third_party"] | None = None
    import_count: int


class UnresolvedImportItem(BaseModel):
    module: str
    kind: str
    line: int


class FileDependenciesResponse(BaseModel):
    path: str
    node: DependencyNode | None = None
    items: list[FileDependencyItem]
    external_imports: list[ExternalImportGroup]
    unresolved_imports: list[UnresolvedImportItem]
    note: str | None = None


class FileDependentsResponse(BaseModel):
    path: str
    node: DependencyNode | None = None
    items: list[FileDependencyItem]
    note: str | None = None
