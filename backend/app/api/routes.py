import re
from threading import BoundedSemaphore
from typing import Literal

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import get_orchestrator, get_semaphore, get_settings_dep, get_store
from app.core.config import Settings
from app.core.errors import RepositoryNotFound, ServerBusy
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
