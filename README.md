# RepoDNA — AI-Powered Codebase Intelligence and Evolution Analysis

RepoDNA analyzes public GitHub repositories to extract language composition, line counts, Git commit history, contributor statistics, and code churn metrics.

## Day 1 Capabilities
- Strict public GitHub URL validation and normalization
- Safe, non-interactive `git clone` (`--single-branch --no-tags`, full history, hooks & symlinks disabled)
- File scanning with ignore-directory pruning, binary detection, encoding fallback, and path-traversal protection
- Language detection (12 languages: Python, Java, JavaScript, TypeScript, C, C++, Go, Rust, HTML, CSS, JSON, YAML) and line counting (total, blank, comment, code)
- Git history analysis (`git log --numstat`) with contributor counts, file-level churn, recent churn window, and heuristic fix-keyword indicators
- FastAPI REST API with OpenAPI docs at `/docs`
- Minimal React + TypeScript + Tailwind CSS UI

## Stack
- **Backend:** Python 3.11+, FastAPI, Uvicorn, Pydantic v2, pydantic-settings, GitPython
- **Frontend:** React, TypeScript, Vite, Tailwind CSS v4
- **Testing:** pytest, httpx

## Prerequisites
- Python 3.11+
- Node.js 20+
- Git on `PATH`

## Backend Setup & Start
```powershell
cd backend
python3.11 -m venv .venv
.\.venv\Scripts\pip install -r requirements-dev.txt
.\.venv\Scripts\uvicorn app.main:app --reload --port 8000
```

## Frontend Setup & Start
```powershell
cd frontend
npm install
npm run dev
```

## Analyzing a Repository
- **UI:** Open `http://localhost:5173`, enter a public GitHub URL (e.g. `https://github.com/octocat/Hello-World`), and click **Analyze Repository**.
- **curl:**
```bash
curl -X POST http://localhost:8000/api/repositories/analyze \
  -H "Content-Type: application/json" \
  -d '{"url": "https://github.com/octocat/Hello-World"}'
```

## Running Tests
```powershell
cd backend
.\.venv\Scripts\pytest -q
```
Network-dependent integration tests are deselected by default (`pytest.ini`). Run them explicitly with `pytest -m network`.

## Configuration
All settings are environment-driven via `pydantic-settings` (see `backend/.env.example`):

| Variable | Default | Description |
|---|---|---|
| `WORKSPACE_DIR` | `./.workspace` | Temporary clone directory |
| `CLONE_TIMEOUT_SECONDS` | `120` | Git clone timeout |
| `MAX_REPO_SIZE_MB` | `500` | Max cloned repo size |
| `MAX_FILES` | `50000` | Max files scanned |
| `MAX_FILE_SIZE_BYTES` | `1000000` | Max file size for line counting |
| `MAX_COMMITS` | `20000` | Max commits parsed from history |
| `RECENT_CHURN_DAYS` | `90` | Window for recent churn |
| `MAX_CONCURRENT_ANALYSES` | `2` | Max concurrent analyses (returns 429 if exceeded) |
| `IGNORE_DIRS` | `.git,node_modules,...` | Comma-separated directories to skip |
| `CORS_ORIGINS` | `http://localhost:5173` | Allowed CORS origins |
| `MAX_STORED_ANALYSES` | `50` | Max in-memory results before eviction |
| `LOG_LEVEL` | `INFO` | Logging level |

## Security Notes
- Repository code is never executed.
- No shell interpolation is used for URLs or Git commands.
- Git credential prompts, hooks, and symlinks are disabled during clone.
- Path traversal is blocked via `safe_relative()`, and symlinks are skipped during scanning.
- Contributor emails are surfaced only in top-10 contributor summaries; consider anonymizing in multi-tenant deployments.

## Known Limitations
- **In-memory storage:** Analysis results are lost on server restart (bounded to `MAX_STORED_ANALYSES`).
- **Heuristic line counter:** Comment markers inside string literals are not recognized, Python docstrings are counted as code, and Rust nested block comments are not handled.
- **`.h` extension:** Mapped to C (ambiguous with C++ headers).
- **Merge commits:** Carry no `--numstat` by default, so they count as commits but contribute no line changes.
- **Keyword indicators:** Commit-message matches (`bug`, `fix`, `bugfix`, `hotfix`, `revert`) are heuristic keyword matches, not confirmed bugs.
- **Synchronous analysis:** `POST /api/repositories/analyze` blocks the worker thread until clone and analysis complete.
