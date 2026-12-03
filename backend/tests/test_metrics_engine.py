from pathlib import Path

from app.services.git_history import GitHistoryAnalyzer, _unavailable_history
from app.services.metrics_engine import MetricsEngine
from app.services.scanner import RepositoryScanner


def test_metrics_engine_with_history(sample_git_repo: Path) -> None:
    scan = RepositoryScanner(ignore_dirs=[".git", "node_modules"]).scan(sample_git_repo)
    history = GitHistoryAnalyzer().analyze(sample_git_repo, {f.path for f in scan.files})
    metrics = MetricsEngine().compute(scan, history)

    assert metrics.totals.total_files == 5  # app.py, config.json, index.js, styles.css, logo.bin
    assert metrics.totals.binary_files == 1
    assert metrics.totals.recognized_files == 4
    assert metrics.totals.source_files == 3  # excludes config.json
    assert metrics.churn is not None
    assert metrics.churn.total_changes == metrics.churn.total_additions + metrics.churn.total_deletions
    assert metrics.rankings.most_changed_files is not None
    assert len(metrics.rankings.largest_source_files) == 3


def test_metrics_engine_without_history(sample_git_repo: Path) -> None:
    scan = RepositoryScanner(ignore_dirs=[".git", "node_modules"]).scan(sample_git_repo)
    history = _unavailable_history()
    metrics = MetricsEngine().compute(scan, history)

    assert metrics.churn is None
    assert metrics.rankings.most_changed_files is None
    assert metrics.rankings.most_committed_files is None
    assert metrics.rankings.most_authors_files is None
