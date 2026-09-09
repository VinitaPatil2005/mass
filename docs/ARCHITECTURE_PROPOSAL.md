# ARCHITECTURE_PROPOSAL — MASS (Step 1 placeholder)

> Full 12-section doc will expand incrementally. This placeholder defines shared decisions for Step 1.

**Objective:** Local multi-agent SDLC demonstrating specialized agents, shared state, orchestration, planning, code gen, testing, debugging loop, review, RAG, safe execution, HiTL, Git, docs.

**LangGraph state** `AgentState` (TypedDict): `project_id, user_requirement, requirements, tasks, architecture, generated_files, test_results, review_results, iteration_count, max_iterations, status, human_approval_required, messages`

**Graph:** `requirement → planner → architect → coder → tester → {debugger→coder | reviewer→documentation}` + `human_gate` interrupts (requirements/architecture)

**DB (SQL — Supabase primary, SQLite fallback):** Supabase cloud Postgres (`postgresql+psycopg2://` pooled URI, `SUPABASE_URL/ANON_KEY`) via SQLAlchemy 2.0 + Alembic; SQLite `sqlite:///./mass.db` fallback for offline. Tables: `projects, requirements, tasks, architectures, generated_files, agent_runs, agent_messages, test_runs, test_results, review_results, documentation, evaluation_results`

**RAG:** `knowledge_base/*.md → chunk(800/100) → local embeddings → FAISS (now) → Supabase pgvector (later) → retriever(top_k=5) → agent prompt`

**Docker:** `python:3.11-slim --network none --memory 512m --pids-limit 128 --read-only`, mount only temp project, `CODE_EXECUTION_TIMEOUT`

**Next:** Step 2 will add `backend/app/core/config.py` + `database/session.py` + `main.py` health.
