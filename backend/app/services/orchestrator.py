import logging
import time
import uuid
from datetime import datetime, timezone

from git import GitCommandError, InvalidGitRepositoryError, Repo

from app.core.config import Settings
from app.core.errors import AnalysisFailed, RepoDNAError
from app.schemas.analysis import AnalysisResult
from app.services.cloner import ClonerProtocol
from app.services.code_intelligence.engine import CodeIntelligenceEngine
from app.services.dependency.analyzer import DependencyAnalyzer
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
        code_engine: CodeIntelligenceEngine | None = None,
        dependency_analyzer: DependencyAnalyzer | None = None,
        workspace_manager: object | None = None,
    ) -> None:
        self._cloner = cloner
        self._scanner = scanner
        self._history_analyzer = history_analyzer
        self._metrics_engine = metrics_engine
        self._store = store
        self._settings = settings
        self._code_engine = code_engine
        self._dependency_analyzer = dependency_analyzer
        self._workspace_manager = workspace_manager

    def analyze(self, raw_url: str) -> AnalysisResult:
        parsed = validate_github_url(raw_url)
        repo_id = uuid.uuid4().hex
        workspace_root = self._settings.WORKSPACE_DIR / repo_id
        repo_dest = workspace_root / "repo"
        timings_ms: dict[str, int] = {}
        retained = False

        try:
            t0 = time.perf_counter()
            self._cloner.clone(parsed, repo_dest)
            timings_ms["clone"] = int((time.perf_counter() - t0) * 1000)

            analyzed_commit_sha: str | None = None
            try:
                analyzed_commit_sha = Repo(repo_dest).head.commit.hexsha
            except (InvalidGitRepositoryError, GitCommandError, ValueError):
                analyzed_commit_sha = None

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

            code_analysis = None
            dependency_analysis = None
            code_status = "disabled"
            dep_status = "disabled"

            if self._settings.CODE_ANALYSIS_ENABLED and self._code_engine is not None:
                t4 = time.perf_counter()
                try:
                    code_analysis = self._code_engine.analyze(repo_dest, scan_result.files)
                    code_status = "completed"
                    warnings.extend(code_analysis.summary.warnings)
                except Exception:
                    logger.exception("Code intelligence failed for %s", parsed.canonical_url)
                    code_status = "failed"
                    warnings.append("Code intelligence analysis failed; Day 1 results returned.")
                timings_ms["code_analysis"] = int((time.perf_counter() - t4) * 1000)

                if code_analysis is not None and self._dependency_analyzer is not None:
                    t5 = time.perf_counter()
                    try:
                        dependency_analysis = self._dependency_analyzer.analyze(
                            code_analysis, root=repo_dest
                        )
                        dep_status = "completed"
                        warnings.extend(dependency_analysis.summary.warnings)
                    except Exception:
                        logger.exception("Dependency analysis failed for %s", parsed.canonical_url)
                        dep_status = "failed"
                        warnings.append("Dependency analysis failed; partial results returned.")
                    timings_ms["dependency_analysis"] = int((time.perf_counter() - t5) * 1000)

            result = AnalysisResult(
                repository_id=repo_id,
                owner=parsed.owner,
                repo=parsed.repo,
                url=parsed.canonical_url,
                analyzed_at=datetime.now(timezone.utc).isoformat(),
                analyzed_commit_sha=analyzed_commit_sha,
                files=scan_result.files,
                history=history,
                metrics=metrics,
                warnings=warnings,
                timings_ms=timings_ms,
                code_analysis=code_analysis,
                dependency_analysis=dependency_analysis,
                code_analysis_status=code_status,
                dependency_status=dep_status,
            )
            self._store.save(result)
            if (
                self._workspace_manager is not None
                and self._settings.RETAIN_CLONE_SECONDS > 0
                and self._settings.MAX_RETAINED_CLONES > 0
            ):
                self._workspace_manager.retain(repo_id, repo_dest)  # type: ignore[attr-defined]
                retained = True
            return result
        except RepoDNAError:
            raise
        except Exception as exc:
            logger.exception("Unexpected error analyzing %s", parsed.canonical_url)
            raise AnalysisFailed() from exc
        finally:
            if not retained:
                robust_rmtree(workspace_root)
