import re
from threading import BoundedSemaphore
from typing import Literal

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import get_orchestrator, get_semaphore, get_settings_dep, get_store
from app.core.config import Settings
from app.core.errors import (
    CodeAnalysisUnavailable,
    DependencyAnalysisUnavailable,
    FileNotFoundInAnalysis,
    InvalidPath,
    RepositoryNotFound,
    ServerBusy,
)
from app.schemas.analysis import (
    AnalysisResult,
    AnalyzeRequest,
    AnalyzeResponse,
    FilesResponse,
    HealthResponse,
    HistoryResponse,
    MetricsResponse,
    RepositoryDetailResponse,
)
from app.schemas.code import (
    AnnotatedImportStatement,
    CodeAnalysisResponse,
    FileCodeAnalysisResponse,
    FileCodeSummary,
)
from app.schemas.dependencies import (
    DependencyGraphEdgeOut,
    DependencyGraphNodeOut,
    DependencyGraphResponse,
    DependencySummary,
    ExternalImportGroup,
    FileDependenciesResponse,
    FileDependencyItem,
    FileDependentsResponse,
    UnresolvedImportItem,
)
from app.services.orchestrator import AnalysisOrchestrator
from app.storage.base import RepositoryStore

router = APIRouter(prefix="/api")

_HEX32_RE = re.compile(r"^[0-9a-f]{32}$")


def _get_result_or_404(repository_id: str, store: RepositoryStore) -> AnalysisResult:
    if not _HEX32_RE.match(repository_id):
        raise RepositoryNotFound()
    result = store.get(repository_id)
    if result is None:
        raise RepositoryNotFound()
    return result


def _validate_query_path(path: str) -> str:
    if (
        not path
        or len(path) > 1024
        or path.startswith("/")
        or "\\" in path
        or "\x00" in path
        or ".." in path.split("/")
    ):
        raise InvalidPath()
    return path


@router.get("/health", response_model=HealthResponse)
def health(settings: Settings = Depends(get_settings_dep)) -> HealthResponse:
    return HealthResponse(status="ok", version=settings.APP_VERSION)


@router.post("/repositories/analyze", response_model=AnalyzeResponse)
def analyze_repository(
    payload: AnalyzeRequest,
    orchestrator: AnalysisOrchestrator = Depends(get_orchestrator),
    semaphore: BoundedSemaphore = Depends(get_semaphore),
) -> AnalyzeResponse:
    if not semaphore.acquire(blocking=False):
        raise ServerBusy()
    try:
        result = orchestrator.analyze(payload.url)
    finally:
        semaphore.release()

    return AnalyzeResponse(
        repository_id=result.repository_id,
        status="completed",
        owner=result.owner,
        repo=result.repo,
        url=result.url,
        analyzed_at=result.analyzed_at,
        summary=result.metrics.totals,
        warnings=result.warnings,
        code_analysis_status=result.code_analysis_status,
        dependency_status=result.dependency_status,
        total_functions=(
            result.code_analysis.summary.total_functions if result.code_analysis else 0
        ),
        total_classes=(
            result.code_analysis.summary.total_classes if result.code_analysis else 0
        ),
        internal_dependency_edges=(
            result.dependency_analysis.summary.edge_count if result.dependency_analysis else 0
        ),
    )


@router.get("/repositories/{repository_id}", response_model=RepositoryDetailResponse)
def get_repository_detail(
    repository_id: str,
    store: RepositoryStore = Depends(get_store),
) -> RepositoryDetailResponse:
    result = _get_result_or_404(repository_id, store)
    return RepositoryDetailResponse(
        repository_id=result.repository_id,
        owner=result.owner,
        repo=result.repo,
        url=result.url,
        analyzed_at=result.analyzed_at,
        summary=result.metrics.totals,
        warnings=result.warnings,
        history_available=result.history.history_available,
        code_analysis_status=result.code_analysis_status,
        dependency_status=result.dependency_status,
        total_functions=(
            result.code_analysis.summary.total_functions if result.code_analysis else 0
        ),
        total_classes=(
            result.code_analysis.summary.total_classes if result.code_analysis else 0
        ),
        internal_dependency_edges=(
            result.dependency_analysis.summary.edge_count if result.dependency_analysis else 0
        ),
    )


@router.get("/repositories/{repository_id}/files", response_model=FilesResponse)
def get_repository_files(
    repository_id: str,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    language: str | None = Query(default=None),
    sort_by: Literal["path", "code_lines", "total_lines", "size_bytes"] = Query(default="path"),
    order: Literal["asc", "desc"] = Query(default="asc"),
    store: RepositoryStore = Depends(get_store),
) -> FilesResponse:
    result = _get_result_or_404(repository_id, store)
    items = result.files
    if language:
        lang_lower = language.lower()
        items = [f for f in items if f.language.lower() == lang_lower]

    reverse = order == "desc"
    items_sorted = sorted(items, key=lambda f: getattr(f, sort_by), reverse=reverse)
    total = len(items_sorted)
    page = items_sorted[offset : offset + limit]
    return FilesResponse(total=total, limit=limit, offset=offset, items=page)


@router.get("/repositories/{repository_id}/history", response_model=HistoryResponse)
def get_repository_history(
    repository_id: str,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    sort_by: Literal[
        "commit_count",
        "total_changes",
        "recent_changes",
        "author_count",
        "last_modified",
    ] = Query(default="commit_count"),
    order: Literal["asc", "desc"] = Query(default="desc"),
    store: RepositoryStore = Depends(get_store),
) -> HistoryResponse:
    result = _get_result_or_404(repository_id, store)
    h = result.history
    reverse = order == "desc"
    sorted_files = sorted(h.files, key=lambda f: getattr(f, sort_by), reverse=reverse)
    total_files = len(sorted_files)
    page = sorted_files[offset : offset + limit]

    return HistoryResponse(
        history_available=h.history_available,
        total_commits=h.total_commits,
        commits_analyzed=h.commits_analyzed,
        truncated=h.truncated,
        total_contributors=h.total_contributors,
        first_commit_date=h.first_commit_date,
        latest_commit_date=h.latest_commit_date,
        age_days=h.age_days,
        active_span_days=h.active_span_days,
        top_contributors=h.top_contributors,
        heuristic_indicators=h.heuristic_indicators,
        notes=h.notes,
        total_files=total_files,
        limit=limit,
        offset=offset,
        files=page,
    )


@router.get("/repositories/{repository_id}/metrics", response_model=MetricsResponse)
def get_repository_metrics(
    repository_id: str,
    store: RepositoryStore = Depends(get_store),
) -> MetricsResponse:
    result = _get_result_or_404(repository_id, store)
    return MetricsResponse(**result.metrics.model_dump())


def _require_code_analysis(result: AnalysisResult):
    if result.code_analysis is None or result.code_analysis_status != "completed":
        raise CodeAnalysisUnavailable(
            f"Code analysis is {result.code_analysis_status} for this repository."
        )
    return result.code_analysis


def _require_dependency_analysis(result: AnalysisResult):
    if result.dependency_analysis is None or result.dependency_status != "completed":
        raise DependencyAnalysisUnavailable(
            f"Dependency analysis is {result.dependency_status} for this repository."
        )
    return result.dependency_analysis


@router.get("/repositories/{repository_id}/code", response_model=CodeAnalysisResponse)
def get_repository_code(
    repository_id: str,
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    language: str | None = Query(default=None),
    parse_status: str | None = Query(default=None),
    sort_by: Literal[
        "path",
        "max_cyclomatic_complexity",
        "function_count",
        "class_count",
        "import_count",
        "max_nesting_depth",
    ] = Query(default="path"),
    order: Literal["asc", "desc"] = Query(default="asc"),
    store: RepositoryStore = Depends(get_store),
) -> CodeAnalysisResponse:
    result = _get_result_or_404(repository_id, store)
    ca = _require_code_analysis(result)

    items = ca.files
    if language:
        lang_l = language.lower()
        items = [f for f in items if f.language.lower() == lang_l]
    if parse_status:
        items = [f for f in items if f.parse_status == parse_status]

    reverse = order == "desc"
    sorted_items = sorted(items, key=lambda f: getattr(f, sort_by), reverse=reverse)
    total = len(sorted_items)
    page = sorted_items[offset : offset + limit]

    summaries = [
        FileCodeSummary(
            path=f.path,
            language=f.language,
            parse_status=f.parse_status,
            parse_message=f.parse_message,
            function_count=f.function_count,
            class_count=f.class_count,
            import_count=f.import_count,
            max_cyclomatic_complexity=f.max_cyclomatic_complexity,
            avg_cyclomatic_complexity=f.avg_cyclomatic_complexity,
            max_nesting_depth=f.max_nesting_depth,
        )
        for f in page
    ]
    return CodeAnalysisResponse(
        status=ca.status,
        summary=ca.summary,
        total=total,
        limit=limit,
        offset=offset,
        items=summaries,
    )


@router.get("/repositories/{repository_id}/code/file", response_model=FileCodeAnalysisResponse)
def get_repository_code_file(
    repository_id: str,
    path: str = Query(...),
    store: RepositoryStore = Depends(get_store),
) -> FileCodeAnalysisResponse:
    clean_path = _validate_query_path(path)
    result = _get_result_or_404(repository_id, store)
    ca = _require_code_analysis(result)

    file_rec = next((f for f in ca.files if f.path == clean_path), None)
    if file_rec is None:
        raise FileNotFoundInAnalysis()

    dep_records = (
        result.dependency_analysis.imports_by_file.get(clean_path, [])
        if result.dependency_analysis is not None
        else []
    )
    rec_by_key = {(r.line, r.module, r.kind): r for r in dep_records}

    annotated_imports: list[AnnotatedImportStatement] = []
    for imp in file_rec.imports:
        matched = rec_by_key.get((imp.line, imp.module, imp.kind))
        annotated_imports.append(
            AnnotatedImportStatement(
                **imp.model_dump(),
                classification=matched.classification if matched else "unresolved",
                target_path=matched.target_path if matched else None,
                package=matched.package if matched else None,
                external_category=matched.external_category if matched else None,
            )
        )

    return FileCodeAnalysisResponse(
        path=file_rec.path,
        language=file_rec.language,
        parse_status=file_rec.parse_status,
        parse_message=file_rec.parse_message,
        functions=file_rec.functions,
        classes=file_rec.classes,
        imports=annotated_imports,
        function_count=file_rec.function_count,
        class_count=file_rec.class_count,
        import_count=file_rec.import_count,
        max_cyclomatic_complexity=file_rec.max_cyclomatic_complexity,
        avg_cyclomatic_complexity=file_rec.avg_cyclomatic_complexity,
        max_nesting_depth=file_rec.max_nesting_depth,
        methodology=ca.summary.methodology,
    )


@router.get("/repositories/{repository_id}/dependencies/summary", response_model=DependencySummary)
def get_dependencies_summary(
    repository_id: str,
    store: RepositoryStore = Depends(get_store),
) -> DependencySummary:
    result = _get_result_or_404(repository_id, store)
    da = _require_dependency_analysis(result)
    return da.summary


@router.get("/repositories/{repository_id}/dependencies/graph", response_model=DependencyGraphResponse)
def get_dependencies_graph(
    repository_id: str,
    max_nodes: int | None = Query(default=None, ge=1),
    include_isolated: bool = Query(default=False),
    language: str | None = Query(default=None),
    focus: str | None = Query(default=None),
    settings: Settings = Depends(get_settings_dep),
    store: RepositoryStore = Depends(get_store),
) -> DependencyGraphResponse:
    result = _get_result_or_404(repository_id, store)
    da = _require_dependency_analysis(result)

    cap = min(max_nodes or settings.GRAPH_DEFAULT_MAX_NODES, settings.GRAPH_MAX_NODES_LIMIT)
    all_nodes = da.nodes
    if language:
        lang_l = language.lower()
        all_nodes = [n for n in all_nodes if n.language.lower() == lang_l]

    if not include_isolated and focus is None:
        all_nodes = [n for n in all_nodes if n.dependency_count > 0 or n.dependent_count > 0]

    total_nodes = len(all_nodes)
    node_map = {n.id: n for n in da.nodes}

    if focus is not None:
        clean_focus = _validate_query_path(focus)
        if clean_focus not in node_map:
            if any(f.path == clean_focus for f in result.files):
                return DependencyGraphResponse(
                    nodes=[],
                    edges=[],
                    total_nodes=total_nodes,
                    shown_nodes=0,
                    total_edges=len(da.edges),
                    shown_edges=0,
                    truncated=False,
                )
            raise FileNotFoundInAnalysis()
        neighbours = {clean_focus}
        for edge in da.edges:
            if edge.source == clean_focus:
                neighbours.add(edge.target)
            elif edge.target == clean_focus:
                neighbours.add(edge.source)
        selected_nodes = [node_map[nid] for nid in sorted(neighbours) if nid in node_map]
        truncated = len(selected_nodes) > cap
        if truncated:
            selected_nodes = sorted(
                selected_nodes,
                key=lambda n: (n.id != clean_focus, -(n.dependency_count + n.dependent_count), n.id),
            )[:cap]
    else:
        truncated = total_nodes > cap
        selected_nodes = sorted(
            all_nodes,
            key=lambda n: (-(n.dependency_count + n.dependent_count), n.id),
        )[:cap]

    shown_ids = {n.id for n in selected_nodes}
    shown_edges = [
        DependencyGraphEdgeOut(source=e.source, target=e.target, import_count=e.import_count)
        for e in da.edges
        if e.source in shown_ids and e.target in shown_ids
    ]

    return DependencyGraphResponse(
        nodes=[DependencyGraphNodeOut(**n.model_dump()) for n in selected_nodes],
        edges=shown_edges,
        total_nodes=total_nodes,
        shown_nodes=len(selected_nodes),
        total_edges=len(da.edges),
        shown_edges=len(shown_edges),
        truncated=truncated,
        truncation_note=(
            f"Showing {len(selected_nodes)} of {total_nodes} files (most connected)."
            if truncated
            else None
        ),
    )


@router.get(
    "/repositories/{repository_id}/dependencies/file/dependencies",
    response_model=FileDependenciesResponse,
)
def get_file_dependencies(
    repository_id: str,
    path: str = Query(...),
    store: RepositoryStore = Depends(get_store),
) -> FileDependenciesResponse:
    clean_path = _validate_query_path(path)
    result = _get_result_or_404(repository_id, store)
    da = _require_dependency_analysis(result)

    node = next((n for n in da.nodes if n.id == clean_path), None)
    if node is None:
        if any(f.path == clean_path for f in result.files):
            return FileDependenciesResponse(
                path=clean_path,
                node=None,
                items=[],
                external_imports=[],
                unresolved_imports=[],
                note="File is in an unsupported language and is not part of the dependency graph.",
            )
        raise FileNotFoundInAnalysis()

    node_by_id = {n.id: n for n in da.nodes}
    items = [
        FileDependencyItem(
            path=e.target,
            language=node_by_id[e.target].language if e.target in node_by_id else "Unknown",
            import_count=e.import_count,
            import_lines=e.import_lines,
        )
        for e in da.edges
        if e.source == clean_path
    ]

    ext_counts: dict[tuple[str, str | None], int] = {}
    unresolved: list[UnresolvedImportItem] = []
    for rec in da.imports_by_file.get(clean_path, []):
        if rec.classification == "external" and rec.package:
            key = (rec.package, rec.external_category)
            ext_counts[key] = ext_counts.get(key, 0) + 1
        elif rec.classification == "unresolved":
            unresolved.append(
                UnresolvedImportItem(module=rec.module, kind=rec.kind, line=rec.line)
            )

    ext_groups = [
        ExternalImportGroup(package=pkg, category=cat, import_count=cnt)  # type: ignore[arg-type]
        for (pkg, cat), cnt in sorted(ext_counts.items(), key=lambda x: (-x[1], x[0][0]))
    ]

    return FileDependenciesResponse(
        path=clean_path,
        node=node,
        items=items,
        external_imports=ext_groups,
        unresolved_imports=unresolved,
    )


@router.get(
    "/repositories/{repository_id}/dependencies/file/dependents",
    response_model=FileDependentsResponse,
)
def get_file_dependents(
    repository_id: str,
    path: str = Query(...),
    store: RepositoryStore = Depends(get_store),
) -> FileDependentsResponse:
    clean_path = _validate_query_path(path)
    result = _get_result_or_404(repository_id, store)
    da = _require_dependency_analysis(result)

    node = next((n for n in da.nodes if n.id == clean_path), None)
    if node is None:
        if any(f.path == clean_path for f in result.files):
            return FileDependentsResponse(
                path=clean_path,
                node=None,
                items=[],
                note="File is in an unsupported language and is not part of the dependency graph.",
            )
        raise FileNotFoundInAnalysis()

    node_by_id = {n.id: n for n in da.nodes}
    items = [
        FileDependencyItem(
            path=e.source,
            language=node_by_id[e.source].language if e.source in node_by_id else "Unknown",
            import_count=e.import_count,
            import_lines=e.import_lines,
        )
        for e in da.edges
        if e.target == clean_path
    ]

    return FileDependentsResponse(path=clean_path, node=node, items=items)
