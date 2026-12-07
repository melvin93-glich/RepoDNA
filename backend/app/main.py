from collections import OrderedDict
from contextlib import asynccontextmanager
from threading import BoundedSemaphore, Lock

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.error_handlers import register_error_handlers
from app.api.routes import router
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.services.cloner import RepositoryCloner
from app.services.snapshot import SnapshotAnalyzer
from app.services.workspace import RepositoryWorkspaceManager
from app.storage.memory import InMemoryRepositoryStore
from app.utils.fs import purge_stale_workspaces


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    configure_logging(cfg.LOG_LEVEL)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        cfg.WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
        purge_stale_workspaces(cfg.WORKSPACE_DIR)
        yield
        _app.state.workspace_manager.clear_all()

    app = FastAPI(
        title=cfg.APP_NAME,
        version=cfg.APP_VERSION,
        lifespan=lifespan,
    )

    store = InMemoryRepositoryStore(max_items=cfg.MAX_STORED_ANALYSES)
    default_cloner = RepositoryCloner(
        timeout_seconds=cfg.CLONE_TIMEOUT_SECONDS,
        max_repo_size_mb=cfg.MAX_REPO_SIZE_MB,
    )
    workspace_manager = RepositoryWorkspaceManager(
        settings=cfg,
        store=store,
        cloner=default_cloner,
    )
    snapshot_analyzer = SnapshotAnalyzer(
        settings=cfg,
        store=store,
        workspace_manager=workspace_manager,
    )

    app.state.settings = cfg
    app.state.store = store
    app.state.analysis_semaphore = BoundedSemaphore(value=cfg.MAX_CONCURRENT_ANALYSES)
    app.state.workspace_manager = workspace_manager
    app.state.snapshot_analyzer = snapshot_analyzer
    app.state.impact_cache = OrderedDict()
    app.state.impact_cache_lock = Lock()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.CORS_ORIGINS,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    register_error_handlers(app)
    app.include_router(router)
    return app


app = create_app()
