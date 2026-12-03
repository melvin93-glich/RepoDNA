from datetime import datetime, timezone
from pathlib import Path

from git import Actor, Repo

from app.services.git_history import GitHistoryAnalyzer


def test_git_history_analysis(sample_git_repo: Path) -> None:
    analyzer = GitHistoryAnalyzer(max_commits=100, recent_churn_days=30)
    current_files = {"app.py", "config.json", "index.js", "styles.css", "logo.bin"}
    now = datetime(2025, 2, 20, 10, 0, 0, tzinfo=timezone.utc)

    history = analyzer.analyze(sample_git_repo, current_files, now=now)

    assert history.history_available is True
    assert history.total_commits == 4
    assert history.commits_analyzed == 4
    assert history.truncated is False
    assert history.total_contributors == 3
    assert history.first_commit_date == "2025-01-01T10:00:00+00:00"
    assert history.latest_commit_date == "2025-02-15T10:00:00+00:00"
    assert history.age_days == 50.0
    assert history.active_span_days == 45.0

    # Heuristic keywords: "fix", "bugfix", "Revert" -> 3 commits
    assert history.heuristic_indicators.indicator_commit_count == 3
    assert history.heuristic_indicators.keyword_counts["fix"] == 1
    assert history.heuristic_indicators.keyword_counts["bugfix"] == 1
    assert history.heuristic_indicators.keyword_counts["revert"] == 1

    by_path = {f.path: f for f in history.files}
    assert "obsolete.py" not in by_path  # deleted file excluded from per-file
    assert by_path["app.py"].commit_count == 2
    assert by_path["app.py"].author_count == 2
    assert by_path["app.py"].additions == 3
    assert by_path["app.py"].deletions == 0
    assert by_path["app.py"].recent_changes == 1  # only commit 3 is within 30 days of Feb 20
    assert by_path["logo.bin"].commit_count == 1
    assert by_path["logo.bin"].total_changes == 0  # binary '-' numstat


def test_git_history_word_boundary_no_false_positive(tmp_path: Path) -> None:
    repo_dir = tmp_path / "wb_repo"
    repo_dir.mkdir()
    repo = Repo.init(repo_dir)
    (repo_dir / "a.py").write_text("x = 1\n", encoding="utf-8")
    repo.index.add(["a.py"])
    actor = Actor("Dev", "dev@example.com")
    repo.index.commit("Add prefix and suffix helpers", author=actor, committer=actor)

    analyzer = GitHistoryAnalyzer()
    history = analyzer.analyze(repo_dir, {"a.py"})
    assert history.heuristic_indicators.keyword_counts["fix"] == 0
    assert history.heuristic_indicators.indicator_commit_count == 0


def test_git_history_empty_repo(tmp_path: Path) -> None:
    repo_dir = tmp_path / "empty_repo"
    repo_dir.mkdir()
    Repo.init(repo_dir)

    analyzer = GitHistoryAnalyzer()
    history = analyzer.analyze(repo_dir, set())
    assert history.history_available is False
    assert history.total_commits == 0
