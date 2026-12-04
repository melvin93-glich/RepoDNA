# RepoDNA Architecture (Day 1)

## Data Flow
```
Client (React / curl)
  │  POST /api/repositories/analyze {url}
  ▼
FastAPI Route (app/api/routes.py)
  │  BoundedSemaphore (MAX_CONCURRENT_ANALYSES)
  ▼
AnalysisOrchestrator (app/services/orchestrator.py)
  ├── 1. validate_github_url()      ──▶ ParsedRepoUrl
  ├── 2. RepositoryCloner.clone()   ──▶ <WORKSPACE_DIR>/<uuid>/repo (full history, no --depth)
  ├── 3. RepositoryScanner.scan()         ──▶ ScanResult (FileMetrics, language breakdown)
  ├── 4. GitHistoryAnalyzer.analyze()       ─▶ RepoHistory (commit/churn/author stats)
  ├── 5. MetricsEngine.compute()          ──▶ RepositoryMetrics (totals, churn, rankings)
  ├── 6. CodeIntelligenceEngine.analyze() ──▶ CodeAnalysis (Tree-sitter ASTs, complexity)
  ├── 7. DependencyAnalyzer.analyze()     ──▶ DependencyAnalysis (NetworkX DiGraph, PageRank)
  ├── 8. InMemoryRepositoryStore.save()
  └── finally: robust_rmtree(<WORKSPACE_DIR>/<uuid>)
```

## Module Responsibilities
- `app/core/`: Configuration (`config.py`), domain exceptions (`errors.py`), logging (`logging.py`).
- `app/utils/`: Path traversal guard (`paths.py`), Windows-safe recursive delete & directory sizing (`fs.py`).
- `app/storage/`: `RepositoryStore` Protocol (`base.py`) and thread-safe bounded `InMemoryRepositoryStore` (`memory.py`).
- `app/services/`: Independent, HTTP-free domain services (`url_validator.py`, `cloner.py`, `language_detector.py`, `line_counter.py`, `scanner.py`, `git_history.py`, `metrics_engine.py`, `orchestrator.py`).
- `app/schemas/`: Pydantic v2 request/response and internal data models.
- `app/api/`: FastAPI dependency wiring, error handlers, and `/api` routes.

## Design Decisions
- **Full-history clone (no `--depth`):** Needed so `git log --numstat` can compute accurate first-commit dates, contributor counts, and file churn. Tradeoff: slower clones on large repositories.
- **Synchronous analyze endpoint:** Runs in a FastAPI worker thread (`def` route) with a `BoundedSemaphore` to cap concurrency without a background job queue.
- **Clone-then-delete:** Cloned repositories are always deleted in `finally`, and stale directories are purged on startup.
- **In-memory store:** Simple `OrderedDict` behind `RepositoryStore` Protocol so a database implementation can be swapped in later without changing services.

## Formulas
- **Comment ratio:** `comment_lines / max(code_lines + comment_lines, 1)`
- **Total changes (RepoDNA churn):** `additions + deletions` across analyzed commits (RepoDNA's own simple line-based churn definition, not an industry-standard metric).
- **Churn per commit:** `total_changes / max(commits_analyzed, 1)`
- **Change frequency:** `commit_count / max(file_span_days, 1) * 30` (commits per 30 days over the file's own first-to-last modified span).

## Error Model
All domain and validation errors return:
```json
{"error": {"code": "ERROR_CODE", "message": "Human-readable message"}}
```

## Future Extension Points (FUTURE — Not Implemented)
- **Tree-sitter parsing (Day 2):** Plugs in alongside `RepositoryScanner` to extract ASTs and cyclomatic complexity per file.
- **NetworkX dependency graph (Day 3):** Consumes parsed imports/symbols to build a module dependency graph and compute change-impact.
- **ML risk prediction (Day 4):** Consumes `FileMetrics` + `FileHistory` features to score technical debt and defect risk.
- **PostgreSQL + pgvector (Day 6):** Implements `RepositoryStore` Protocol for persistent storage and vector search.
- **RAG & LLM assistant (Day 7):** Queries persisted metrics, graph, and embeddings to answer natural-language questions about the codebase.
