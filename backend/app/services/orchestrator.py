import logging
import time
import uuid
from datetime import datetime, timezone

from app.core.config import Settings
from app.core.errors import AnalysisFailed, RepoDNAError
from app.schemas.analysis import AnalysisResult
from app.services.cloner import ClonerProtocol
from app.services.git_history import GitHistoryAnalyzer, _unavailable_history
from app.services.metrics_engine import MetricsEngine
from app.services.scanner import RepositoryScanner
from app.services.url_validator import validate_github_url
from app.storage.base import RepositoryStore
from app.utils.fs import robust_rmtree

logger = logging.getLogger(__name__)


class AnalysisOrchestrator:
    """Coordinates validation, cloning, scanning, git history, metrics, and cleanup."""

    def __init__(
        self,
        cloner: ClonerProtocol,
        scanner: RepositoryScanner,
        history_analyzer: GitHistoryAnalyzer,
        metrics_engine: MetricsEngine,
        store: RepositoryStore,
        settings: Settings,
    ) -> None:
        self._cloner = cloner
        self._scanner = scanner
        self._history_analyzer = history_analyzer
        self._metrics_engine = metrics_engine
        self._store = store
        self._settings = settings

    def analyze(self, raw_url: str) -> AnalysisResult:
        parsed = validate_github_url(raw_url)
        repo_id = uuid.uuid4().hex
        workspace_root = self._settings.WORKSPACE_DIR / repo_id
        repo_dest = workspace_root / "repo"
        timings_ms: dict[str, int] = {}

        try:
            t0 = time.perf_counter()
            self._cloner.clone(parsed, repo_dest)
            timings_ms["clone"] = int((time.perf_counter() - t0) * 1000)

            t1 = time.perf_counter()
            scan_result = self._scanner.scan(repo_dest)
            timings_ms["scan"] = int((time.perf_counter() - t1) * 1000)

            warnings = list(scan_result.warnings)
            current_files = {f.path for f in scan_result.files}

            t2 = time.perf_counter()
            try:
                history = self._history_analyzer.analyze(repo_dest, current_files)
                if not history.history_available:
                    warnings.append(history.notes)
            except Exception as exc:
                logger.warning("Git history analysis failed for %s: %s", parsed.canonical_url, exc)
                history = _unavailable_history("Git history analysis failed; partial results returned.")
                warnings.append("Git history unavailable; partial results returned.")
            timings_ms["history"] = int((time.perf_counter() - t2) * 1000)

            t3 = time.perf_counter()
            metrics = self._metrics_engine.compute(scan_result, history)
            timings_ms["metrics"] = int((time.perf_counter() - t3) * 1000)

            result = AnalysisResult(
                repository_id=repo_id,
                owner=parsed.owner,
                repo=parsed.repo,
                url=parsed.canonical_url,
                analyzed_at=datetime.now(timezone.utc).isoformat(),
                files=scan_result.files,
                history=history,
                metrics=metrics,
                warnings=warnings,
                timings_ms=timings_ms,
            )
            self._store.save(result)
            return result
        except RepoDNAError:
            raise
        except Exception as exc:
            logger.exception("Unexpected error analyzing %s", parsed.canonical_url)
            raise AnalysisFailed() from exc
        finally:
            robust_rmtree(workspace_root)
