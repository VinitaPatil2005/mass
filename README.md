# MASS — Multi-Agent Software Engineering System

> Local-first AI software team on Apple Silicon (16GB, macOS) — Ollama + LangGraph + Docker. No paid API required for core SDLC.

**User requirement → SDLC Workflow:**
```
User Requirement
  ↓ Requirement Analyst (structured JSON)
  ↓ Planner (tasks + deps)
  ↓ Architect (modules/APIs/DB)
  ↓ Coder (file ops)
  ↓ Tester (pytest in Docker)
  ┌─────┴─────┐
 FAIL        PASS
  ↓           ↓
 Debugger → Coder   Reviewer (Ruff/Black/Bandit)
                 ↓
           Documentation
```

Feedback loop `Coder → Tester → Debugger → Coder` until pass / `MAX_DEBUG_ITERATIONS` / human.

**Stack:** React+Vite+Tailwind | Python 3.11 FastAPI Pydantic SQLAlchemy | LangGraph | Ollama (`OLLAMA_MODEL` env) | FAISS → Supabase pgvector | **Supabase (cloud Postgres) primary, SQLite fallback** | Docker (code exec) | Pytest Ruff Black Bandit

**DB:** Supabase (cloud Postgres) primary — `DATABASE_URL` Supabase pooled URI + `SUPABASE_URL`/`ANON_KEY`. SQLite fallback `sqlite:///./mass.db` for offline (no Docker). Local Docker `postgres:5433` optional alternative (see `.env.example` comments).

**Quick start** (Supabase):
```bash
brew install python@3.11 ollama colima docker node
brew services start ollama && ollama pull qwen2.5-coder:7b
# Supabase: create project → Connect → copy URI → set DATABASE_URL/SUPABASE_URL in .env
cp .env.example .env  # edit Supabase refs
cd backend && python3.11 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/uvicorn app.main:app --port 8005
cd frontend && npm install && npm run dev  # http://localhost:5173 → proxy 8005
# Offline fallback: set DATABASE_URL=sqlite:///./mass.db (no Supabase needed)
```

**Repo:** `https://github.com/VinitaPatil2005/mass` — Step 1: foundation only (structure + docs). Next steps incremental.
