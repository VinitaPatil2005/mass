# MASS — Multi-Agent Software Engineering System

> **Local-first, cost-effective AI software team on Apple Silicon (16GB, macOS).** Eight specialized agents collaborate via LangGraph + Ollama to turn natural-language requirements into tested, reviewed, documented software — no OpenAI/Anthropic API required for core SDLC.

[![Stack](https://img.shields.io/badge/stack-React%20%7C%20FastAPI%20%7C%20LangGraph%20%7C%20Ollama-blue)](#-technology-stack) [![DB](https://img.shields.io/badge/SQL-Supabase%20%7C%20SQLite-green)](#-database) [![LLM](https://img.shields.io/badge/LLM-Ollama%20local-orange)](#-configuration) [![License](https://img.shields.io/badge/license-MIT-lightgrey)](#)

---

## 1. Problem Statement

Manual SDLC is slow, fragmented, and requires cross-role expertise. Single-prompt LLM chatbots generate code without role separation, planning, verification, or traceability. **MASS** demonstrates true multi-agent collaboration: specialized agents with shared state, orchestration, RAG, safe execution, human-in-the-loop, and Git traceability — all runnable locally on a 16GB Mac via Ollama.

## 2. Objectives

* Turn natural-language requirement into **structured requirements → tasks → architecture → code → tests → debug loop → review → docs**
* Enforce **specialized agents** (not one chatbot) with `AgentState` and LangGraph conditional edges
* Run **local LLM** (`OLLAMA_MODEL` env, e.g. `qwen2.5-coder:7b` ~4.7GB Q4) + local embeddings; provider pluggable
* **Safe execution**: generated code never on host, only ephemeral Docker `python:3.11-slim`
* **Human-in-the-loop**: approve `requirements` and `architecture` before coding
* **Evaluation**: `single-agent vs multi-agent` on same requirement with metrics

## 3. Proposed Workflow

```
User: "Build task management app with auth, task CRUD, assignment, status, search, admin dashboard"

USER REQUIREMENT
  ↓ Requirement Analyst → {project_name, FR/NFR, user_stories, acceptance_criteria, ambiguities} [Pydantic JSON]
  ↓ [human approval ①]
  ↓ Planner → TASK-001..00N {title, deps DAG, priority, complexity, affected_files}
  ↓ Architect → {modules, api_endpoints, database_entities, folder_structure, tech_stack, decisions}
  ↓ [human approval ②]
  ↓ Coder (read/write/modify with file tools, git commit per task)
  ↓ Tester (generate pytest → Docker run → parse {total, passed, failed})
  ┌─────┴─────┐
 FAIL         PASS
  ↓            ↓
 Debugger → Coder  Reviewer (Ruff/Black/Bandit + LLM)
  ↓            ↓
 Coder → Tester → Documentation (README + API + setup + summary)
  ↓
 Final Project (git history) + Metrics
```

Loop `Coder → Tester → Debugger → Coder` until `tests fail == 0` or `iteration_count >= MAX_DEBUG_ITERATIONS` or human intervenes.

```mermaid
graph TD
    R[Requirement Analyst] --> H1{Human Gate}
    H1 -->|approve| P[Planner]
    P --> A[Architect]
    A --> H2{Human Gate}
    H2 -->|approve| C[Coder]
    C --> T[Tester]
    T -->|failed & iter<max| D[Debugger]
    D --> C
    T -->|passed| V[Reviewer]
    V --> Doc[Documentation]
```

## 4. Agents

| Agent | Responsibility | Tools | Output |
|---|---|---|---|
| **Requirement Analyst** | FR/NFR, stories, criteria, constraints, ambiguities | LLM + fallback heuristic | `RequirementAgentOutput` Pydantic |
| **Planner** | Tasks, deps, priority, complexity, file scope | LLM | `TASK-001` list |
| **Architect** | Modules, `method path req/resp` endpoints, DB entities/relations, folder tree, decisions | `list_files` | `ArchitectAgentOutput` |
| **Coder** | Incremental `read_file` before `modify_file`, `write_file`, `search_files` | file_tools + git_service | files + `feat:` commits |
| **Tester** | Generate `pytest` (unit+API), run via Docker, parse JUnit | `execution_service` | `{total, passed, failed, failures}` |
| **Debugger** | Root-cause from `traceback + source + requirement`, minimal patch | `read_file` | patch → Coder |
| **Reviewer** | `Ruff/Black/Bandit` outputs + LLM style/arch check | deterministic tools | `{overall_score, issues, security_issues}` |
| **Documentation** | `README.md`, `setup`, `architecture`, `API`, `summary` | `read_file` | markdown |

Prompts isolated in `backend/app/agents/prompts/*.jinja`, agents call `app/core/llm.py:get_llm()` (no hard-coded model).

## 5. Technology Stack

| Layer | Choice | Why 16GB |
|---|---|---|
| Frontend | **React 18 + Vite 6 + Tailwind 3** + React Router + Zustand + Recharts | Fast HMR, small bundle |
| Backend | **Python 3.11 + FastAPI 0.115 + Pydantic v2 + SQLAlchemy 2.0 + Alembic** | Type hints, `from_attributes`, sync SQLite fallback |
| Orchestrator | **LangGraph 1.x `StateGraph`** + `add_messages` | `AgentState` TypedDict, conditional edges, `interrupt_before` human gate |
| LLM | **Ollama** `qwen2.5-coder:7b` (Q4 ~4.7GB) or `3b` (~1.9GB) via `OLLAMA_MODEL` env | Local, streaming, `num_ctx=8192` |
| Embeddings | **Local** `sentence-transformers/all-MiniLM-L6-v2` 384d or `Ollama nomic-embed-text` | No API, FAISS → Supabase `pgvector` later |
| RAG | **FAISS `IndexFlatIP`** (now) → **Supabase pgvector / Chroma** (later) `VectorStore` interface | `knowledge_base/*.md → chunk 800/100 → embed → top_k=5` |
| **SQL** | **Supabase (cloud Postgres) primary**, **SQLite `sqlite:///./mass.db` fallback**, local `postgres:5433` optional via `docker-compose.yml` | Cloud convenient, offline fallback, `psycopg2-binary` + `aiosqlite` |
| Code Exec | **Docker** `python:3.11-slim --network none --memory 512m --cpus 1 --pids-limit 128 --read-only` | Never on host, `CODE_EXECUTION_TIMEOUT=60` |
| Quality | **Ruff, Black, Bandit** | Deterministic before LLM review |
| Git | **GitPython** per `generated_projects/<id>` repo | `feat: ... (agent: coder)` traceability |

## 6. Database (SQL — Supabase)

**`DATABASE_URL` switch in `.env.example:6`:**
```env
DATABASE_URL=postgresql+psycopg2://postgres.<ref>:<pwd>@<host>:5432/postgres?sslmode=require  # Supabase pooled
# DATABASE_URL=sqlite:///./mass.db                                              # offline
# DATABASE_URL=postgresql+psycopg2://mass:mass@localhost:5433/mass              # local Docker
SUPABASE_URL=https://<ref>.supabase.co
```

**Tables** `backend/app/models/*.py`:
`projects(id, name, user_requirement, status, current_stage, iteration_count)`, `requirements(project_id FK, project_name, FR/NFR jsonb, stories, criteria, ambiguities)`, `tasks(task_id TASK-001, title, deps jsonb, affected_files)`, `architectures(modules, api_endpoints, database_entities, folder_structure)`, `generated_files(file_path, content, commit_hash)`, `agent_runs(agent_name, status, duration_ms)`, `agent_messages`, `test_runs`, `test_results`, `review_results(overall_score, security_issues)`, `documentation`, `evaluation_results(mode single/multi, metrics jsonb)` — indexed `project_id`.

## 7. RAG Pipeline

```
knowledge_base/*.md (FastAPI, React, Postgres, Pytest, security guidelines)
  ↓ RecursiveCharacterTextSplitter 800/100
  ↓ local embeddings (MiniLM 384d)
  ↓ FAISS IndexFlatIP (persist FAISS_INDEX_PATH) → Supabase pgvector (future)
  ↓ retriever top_k=5 → injected as "Relevant Context" in agent prompt
```

Agents retrieve *before* generation; entire KB never sent to LLM. Interface `VectorStore` → `FAISSVectorStore` / `ChromaVectorStore`.

## 8. Safe Code Execution

Generated code is **untrusted**. `app/services/execution_service.py`:
```bash
docker run --rm --network none --memory 512m --cpus 1 --pids-limit 128 --read-only --tmpfs /tmp \
  -v <tmp_workspace>:/workspace:ro -w /workspace python:3.11-slim \
  bash -c "pip install -q -r requirements.txt; pytest -q --junitxml=/tmp/junit.xml"
```
Capture `stdout/stderr` + `junit.xml` → `{total, passed, failed, failures}`. Timeout `CODE_EXECUTION_TIMEOUT`, whitelist `ALLOWED_PIP_PACKAGES`, no `--privileged`, no `docker.sock`, no secrets. Limitations documented in `docker/execution/README.md`.

## 9. Project Structure

```
mass/
├── frontend/src/{components,pages,services,hooks,types}
├── backend/app/{main.py,api,agents,orchestrator,models,schemas,services,tools,rag,database,core}
├── generated_projects/<id>/.git  (per-project git)
├── knowledge_base/
├── docker/execution/
├── docs/ARCHITECTURE_PROPOSAL.md
├── docker-compose.yml  # local Postgres optional
└── .env.example
```

## 10. Configuration

No hard-coded model. All via `.env.example`:
```
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5-coder:7b  # or 3b for tighter RAM
DATABASE_URL=postgresql+...supabase...  # or sqlite
MAX_DEBUG_ITERATIONS=3
HUMAN_APPROVAL_REQUIRED=true
FAISS_INDEX_PATH=./data/faiss_index
BACKEND_PORT=8005
VITE_API_BASE_URL=http://localhost:8005/api
```
`app/core/config.py:1` `Settings(BaseSettings)` + `app/core/llm.py:19` `get_llm()` makes provider pluggable.

## 11. Backend API (OpenAPI at `/docs`)

```
POST   /api/projects              {user_requirement, name?}
GET    /api/projects / {id}
POST   /api/projects/{id}/start  → requirement→planner→architect (human gate)
GET    /api/projects/{id}/requirements /tasks /architecture /files /agents /activity /tests /reviews /documentation
POST   /api/projects/{id}/approve {stage}  POST /{id}/reject {feedback}
POST   /api/projects/{id}/evaluate {mode single|multi}
GET    /api/health  GET /api/ollama/health
```

## 12. Frontend

12 pages: `Dashboard, CreateProject, ProjectDetails, AgentActivity, Requirements, Architecture, Tasks, GeneratedCode, TestResults, CodeReview, Logs, Documentation`. Dashboard shows `status, current_task, tests 20/20, debug iterations, quality score, security findings`. Live `ActivityPanel` polls `GET /activity` every 2s (`[10:31] Requirement completed`).

## 13. Quick Start (Supabase)

```bash
# 1. Prereqs
brew install python@3.11 ollama colima docker node
brew services start ollama && ollama pull qwen2.5-coder:7b  # or 3b

# 2. Supabase: supabase.com → New Project → Connect → copy pooled URI
cp .env.example .env  # set DATABASE_URL, SUPABASE_URL, SUPABASE_ANON_KEY

# 3. Backend (SQLite fallback works without Supabase: set DATABASE_URL=sqlite:///./mass.db)
cd backend
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8005 --reload --reload-exclude "$(pwd)/generated_projects"
# --reload-exclude keeps agent-written project files from triggering reloads
# → http://localhost:8005/docs  health: /api/health

# 4. Frontend
cd frontend && npm install && npm run dev
# → http://localhost:5173  (proxy → 8005)

# 5. Docker for tests (if using Tester)
colima start --cpu 4 --memory 8 --disk 60  # if not running
```

## 14. Testing & Evaluation

```bash
cd backend && .venv/bin/pytest -v  # mocks LLM, no Ollama needed
# single vs multi
curl -X POST http://localhost:8005/api/projects/{id}/evaluate -d '{"mode":"multi"}'
# metrics: requirements_satisfied, tasks_generated, tests_passed, bugs_fixed, debugging_iterations, code_quality_score, security_findings, human_interventions, total_execution_time
```

## 15. Limitations & Roadmap

16GB: 7B Q4 ~4-6 tok/s on M5, 13B OOM, long context degrades (RAG mitigates). Generated projects starter CRUD quality, not prod-hardened. Roadmap: Coder file tools → Tester Docker → Debugger loop → Reviewer → RAG pgvector → full React dashboard.

**Author:** VinitaPatil2005 `vinitapatil053@gmail.com` — Final-year project. License MIT.
