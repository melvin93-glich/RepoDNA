import logging
import os
import uuid
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Literal

import networkx as nx
from git import GitCommandError, Repo

from app.core.config import Settings
from app.core.errors import RepositoryTooLarge
from app.schemas.code import CodeAnalysis
from app.schemas.dependencies import DependencyAnalysis
from app.services.code_intelligence.engine import CodeIntelligenceEngine
from app.services.dependency.analyzer import DependencyAnalyzer
from app.services.git_compare.commits import _git_env
from app.services.scanner import RepositoryScanner
from app.services.workspace import RepositoryWorkspaceManager
from app.storage.base import RepositoryStore
from app.utils.fs import dir_size_bytes, robust_rmtree

logger = logging.getLogger(__name__)


@dataclass
class SnapshotAnalysis:
    sha: str
    source: Literal["stored_analysis", "snapshot"]
    code_analysis: CodeAnalysis
    dependency_analysis: DependencyAnalysis
    graph: nx.DiGraph
    file_paths: set[str]


def _build_nx_graph(dep: DependencyAnalysis) -> nx.DiGraph:
    G = nx.DiGraph()
    for n in dep.nodes:
        G.add_node(
            n.id,
            language=n.language,
            pagerank=n.pagerank,
            dependent_count=n.dependent_count,
            dependency_count=n.dependency_count,
        )
    for e in dep.edges:
        G.add_edge(e.source, e.target, import_count=e.import_count, import_lines=e.import_lines)
    return G


class SnapshotAnalyzer:
    """Provides Day 2 CodeAnalysis + DependencyAnalysis + DiGraph for any commit."""

    def __init__(
        self,
        settings: Settings,
        store: RepositoryStore,
        workspace_manager: RepositoryWorkspaceManager,
    ) -> None:
        self._settings = settings
        self._store = store
        self._workspace_manager = workspace_manager
        self._cache_lock = Lock()
        self._cache: OrderedDict[tuple[str, str], SnapshotAnalysis] = OrderedDict()
        self._wt_locks: dict[str, Lock] = {}

    def _get_wt_lock(self, repository_id: str) -> Lock:
        with self._cache_lock:
            if repository_id not in self._wt_locks:
                self._wt_locks[repository_id] = Lock()
            return self._wt_locks[repository_id]

    def get_snapshot(self, repository_id: str, sha: str) -> SnapshotAnalysis:
        key = (repository_id, sha)
        with self._cache_lock:
            cached = self._cache.get(key)
            if cached is not None:
                self._cache.move_to_end(key)
                return cached

        stored = self._store.get(repository_id)
        if (
            stored is not None
            and stored.analyzed_commit_sha == sha
            and stored.code_analysis is not None
            and stored.dependency_analysis is not None
            and stored.code_analysis_status == "completed"
            and stored.dependency_status == "completed"
        ):
            snap = SnapshotAnalysis(
                sha=sha,
                source="stored_analysis",
                code_analysis=stored.code_analysis,
                dependency_analysis=stored.dependency_analysis,
                graph=_build_nx_graph(stored.dependency_analysis),
                file_paths={f.path for f in stored.files},
            )
            self._put_cache(key, snap)
            return snap

        # Rebuild from detached worktree
        wt_lock = self._get_wt_lock(repository_id)
        with wt_lock:
            with self._workspace_manager.acquire(repository_id) as repo_path:
                wt_dir = (
                    self._settings.WORKSPACE_DIR / f"wt_{repository_id}_{uuid.uuid4().hex[:8]}"
                ).resolve()
                repo = Repo(repo_path)
                null_hooks = "NUL" if os.name == "nt" else "/dev/null"
                try:
                    with repo.git.custom_environment(**_git_env()):
                        repo.git.execute(
                            [
                                "git",
                                "-c",
                                f"core.hooksPath={null_hooks}",
                                "-c",
                                "core.symlinks=false",
                                "-c",
                                "protocol.file.allow=never",
                                "worktree",
                                "add",
                                "--detach",
                                "--no-checkout",
                                str(wt_dir),
                                sha,
                            ]
                        )
                    wt_repo = Repo(wt_dir)
                    with wt_repo.git.custom_environment(**_git_env()):
                        wt_repo.git.execute(["git", "checkout", "--force", sha])

                    max_bytes = self._settings.MAX_REPO_SIZE_MB * 1024 * 1024
                    if dir_size_bytes(wt_dir) > max_bytes:
                        raise RepositoryTooLarge("Snapshot checkout exceeds MAX_REPO_SIZE_MB.")

                    scanner = RepositoryScanner(
                        ignore_dirs=self._settings.IGNORE_DIRS,
                        max_files=self._settings.MAX_FILES,
                        max_file_size_bytes=self._settings.MAX_FILE_SIZE_BYTES,
                    )
                    scan_result = scanner.scan(wt_dir)

                    code_engine = CodeIntelligenceEngine(
                        max_parse_file_bytes=self._settings.MAX_PARSE_FILE_BYTES,
                        max_parsed_files=self._settings.MAX_PARSED_FILES,
                        top_n_rankings=self._settings.TOP_N_RANKINGS,
                    )
                    code_analysis = code_engine.analyze(wt_dir, scan_result.files)

                    dep_analyzer = DependencyAnalyzer(top_n_rankings=self._settings.TOP_N_RANKINGS)
                    dep_analysis = dep_analyzer.analyze(code_analysis, root=wt_dir)

                    snap = SnapshotAnalysis(
                        sha=sha,
                        source="snapshot",
                        code_analysis=code_analysis,
                        dependency_analysis=dep_analysis,
                        graph=_build_nx_graph(dep_analysis),
                        file_paths={f.path for f in scan_result.files},
                    )
                    self._put_cache(key, snap)
                    return snap
                finally:
                    try:
                        with repo.git.custom_environment(**_git_env()):
                            repo.git.execute(["git", "worktree", "remove", "--force", str(wt_dir)])
                    except GitCommandError:
                        pass
                    try:
                        with repo.git.custom_environment(**_git_env()):
                            repo.git.execute(["git", "worktree", "prune"])
                    except GitCommandError:
                        pass
                    robust_rmtree(wt_dir)

    def _put_cache(self, key: tuple[str, str], snap: SnapshotAnalysis) -> None:
        max_items = max(1, self._settings.MAX_SNAPSHOT_CACHE)
        with self._cache_lock:
            if key in self._cache:
                self._cache.move_to_end(key)
            self._cache[key] = snap
            while len(self._cache) > max_items:
                self._cache.popitem(last=False)
