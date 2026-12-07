# RepoDNA — AI-Powered Codebase Intelligence and Evolution Analysis

RepoDNA analyzes public GitHub repositories to extract language composition, line counts, Git commit history, contributor statistics, and code churn metrics.

## Day 1 & Day 2 Capabilities
- **Day 1:** Strict public GitHub URL validation, safe non-interactive `git clone`, file/language/line scanning, `git log --numstat` history & churn analysis, FastAPI REST API, and React + Tailwind UI.
- **Day 2 (Code Intelligence & Dependency Analysis):**
  - Tree-sitter AST extraction for **Python**, **JavaScript** (`.js/.jsx/.mjs/.cjs`), **TypeScript** (`.ts/.tsx`), and **Java** (`.java`): functions, methods, constructors, classes/interfaces/enums/records, parameters, line ranges, nesting depth, branch/loop counts, McCabe-style cyclomatic complexity, and imports.
  - NetworkX directed dependency graph (`A -> B` means `A` imports `B`) with internal/external/unresolved import classification, degree centrality, PageRank, and circular dependency (SCC) detection.
- **Day 3 (Change Impact & Risk Intelligence):**
  - TTL-bounded, LRU-evicted workspace retention (`RETAIN_CLONE_SECONDS`, `MAX_RETAINED_CLONES`) and detached-worktree snapshot rebuilding for historical commits.
  - Commit listing (`GET /commits`), commit comparison (`POST /compare`), and reverse-BFS dependency impact + touched functions + heuristic risk & test-linkage guidance (`POST /impact`).
  - **Change Impact** page (`/repo/:id/impact`) with two-phase loading, measured vs estimated labels, and `InfoTip` glossary entries.

## Understanding the Results
- **Cyclomatic Complexity:** 1 plus each decision point (`if`, loop, `case`, `catch`, ternary, `and`/`or`/`&&`/`||`/`??`) in the function's own body. Common rule of thumb: 1–10 low, 11–20 moderate, 21+ high (a hint, not a RepoDNA quality verdict).
- **Nesting Depth:** Deepest stacking of control blocks (`if`, loops, `switch`/`match`, `try`, `with`) inside a function.
- **Dependency vs Dependent:** If A imports B, B is a **dependency** of A, and A is a **dependent** of B.
- **PageRank & Degree Centrality:** Graph centrality measures; PageRank scores sum to 1.0 across the graph and highlight foundational files imported by other important files.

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
- **Supported AST languages:** Only Python, JavaScript, TypeScript (incl. TSX), and Java are parsed.
- **Import resolution:** Best-effort; no monorepo workspace aliases, no `tsconfig` `extends`, no webpack/vite/babel aliases, no Python `sys.path` manipulation, Java same-package usage without `import` is not detected, and dynamic/non-literal imports are ignored.
- **Textual inheritance & no call graph:** Class inheritance is textual (not resolved to project classes) and no call graph is built.
- **Complexity & functions:** AST-based McCabe-style count may differ slightly from other tools; anonymous inline callbacks are not separate function units.
- **In-memory storage:** Analysis results are lost on server restart (bounded to `MAX_STORED_ANALYSES`).
