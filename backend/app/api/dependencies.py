from threading import BoundedSemaphore

from fastapi import Depends, Request

from app.core.config import Settings
from app.services.cloner import ClonerProtocol, RepositoryCloner
from app.services.code_intelligence.engine import CodeIntelligenceEngine
from app.services.dependency.analyzer import DependencyAnalyzer
from app.services.git_history import GitHistoryAnalyzer
from app.services.metrics_engine import MetricsEngine
from app.services.orchestrator import AnalysisOrchestrator
from app.services.scanner import RepositoryScanner
from app.services.snapshot import SnapshotAnalyzer
from app.services.workspace import RepositoryWorkspaceManager
from app.storage.base import RepositoryStore


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings


def get_store(request: Request) -> RepositoryStore:
    return request.app.state.store


def get_cloner(settings: Settings = Depends(get_settings_dep)) -> ClonerProtocol:
    return RepositoryCloner(
        timeout_seconds=settings.CLONE_TIMEOUT_SECONDS,
        max_repo_size_mb=settings.MAX_REPO_SIZE_MB,
    )


def get_semaphore(request: Request) -> BoundedSemaphore:
    return request.app.state.analysis_semaphore


def get_workspace_manager(request: Request) -> RepositoryWorkspaceManager:
    return request.app.state.workspace_manager


def get_snapshot_analyzer(request: Request) -> SnapshotAnalyzer:
    return request.app.state.snapshot_analyzer


def get_orchestrator(
    settings: Settings = Depends(get_settings_dep),
    store: RepositoryStore = Depends(get_store),
    cloner: ClonerProtocol = Depends(get_cloner),
    workspace_manager: RepositoryWorkspaceManager = Depends(get_workspace_manager),
) -> AnalysisOrchestrator:
    # Keep workspace_manager's cloner in sync with DI overrides (e.g. FakeCloner in tests)
    workspace_manager._cloner = cloner
    scanner = RepositoryScanner(
        ignore_dirs=settings.IGNORE_DIRS,
        max_files=settings.MAX_FILES,
        max_file_size_bytes=settings.MAX_FILE_SIZE_BYTES,
    )
    history_analyzer = GitHistoryAnalyzer(
        max_commits=settings.MAX_COMMITS,
        recent_churn_days=settings.RECENT_CHURN_DAYS,
    )
    metrics_engine = MetricsEngine()
    code_engine = CodeIntelligenceEngine(
        max_parse_file_bytes=settings.MAX_PARSE_FILE_BYTES,
        max_parsed_files=settings.MAX_PARSED_FILES,
        top_n_rankings=settings.TOP_N_RANKINGS,
    )
    dependency_analyzer = DependencyAnalyzer(top_n_rankings=settings.TOP_N_RANKINGS)
    return AnalysisOrchestrator(
        cloner=cloner,
        scanner=scanner,
        history_analyzer=history_analyzer,
        metrics_engine=metrics_engine,
        store=store,
        settings=settings,
        code_engine=code_engine,
        dependency_analyzer=dependency_analyzer,
        workspace_manager=workspace_manager,
    )
