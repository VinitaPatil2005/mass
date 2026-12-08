import sys
import json
import asyncio
import uuid
from typing import Optional, Dict, Any
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from pydantic import BaseModel

from app.database.session import get_db, engine, Base
from app.database.models import GenerationLog
from app.core.ollama_client import ollama_client
from app.graph.orchestrator import mass_orchestrator
from app.agents.uiux_designer import uiux_designer_node
from app.api.routes import router as api_router
from app.agents.security_auditor import security_auditor_node
from app.agents.requirement_analyst import requirement_analyst_node

app = FastAPI(
    title="MASS — Multi-Agent Software Engineering System API",
    version="1.0.0"
)

app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class PromptRequest(BaseModel):
    prompt: str
    system_prompt: Optional[str] = None


class ExecutionRequest(BaseModel):
    user_prompt: str


class UIUXTestRequest(BaseModel):
    user_prompt: str
    requirements: Optional[Dict[str, Any]] = None
    database_schema: Optional[Dict[str, Any]] = None
    human_feedback: Optional[str] = None

class SecurityTestRequest(BaseModel):
    user_prompt: str
    requirements: Optional[Dict[str, Any]] = None
    database_schema: Optional[Dict[str, Any]] = None
    backend_code: Optional[Dict[str, Any]] = None
    human_feedback: Optional[str] = None

class RequirementTestRequest(BaseModel):
    user_prompt: str
    human_feedback: Optional[str] = None


@app.on_event("startup")
async def startup():
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


@app.get("/")
async def root():
    return {"message": "MASS API is running"}


@app.get("/api/health")
@app.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    db_ok = False
    try:
        res = await db.execute(text("SELECT 1"))
        db_ok = res.scalar() == 1
    except Exception:
        db_ok = False

    ollama_ok = await ollama_client.check_health()

    return {
        "status": "healthy" if (db_ok and ollama_ok) else "degraded",
        "services": {
            "database_supabase": "connected" if db_ok else "disconnected",
            "ollama_runtime": "connected" if ollama_ok else "disconnected"
        }
    }


@app.post("/api/generate")
async def generate_code(
    request: PromptRequest,
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    try:
        result = await ollama_client.generate_json(
            prompt=request.prompt,
            system_prompt=request.system_prompt
        )

        extracted_code = result.get("code", "") if isinstance(result, dict) else str(result)

        log_entry = GenerationLog(
            prompt=request.prompt,
            system_prompt=request.system_prompt,
            generated_code=extracted_code,
            execution_status="generated"
        )
        db.add(log_entry)
        await db.commit()
        await db.refresh(log_entry)

        return {
            "status": "success",
            "log_id": str(log_entry.id),
            "data": result
        }
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/agents/requirements")
async def test_requirement_analyst_agent(
    request: RequirementTestRequest,
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Isolated endpoint to test the Requirement Analyst agent node directly."""
    task_id = str(uuid.uuid4())

    mock_state: Dict[str, Any] = {
        "task_id": task_id,
        "user_prompt": request.user_prompt,
        "human_feedback": request.human_feedback,
        "requirements": None,
        "error_logs": [],
        "is_complete": False,
    }

    try:
        updated_state = await requirement_analyst_node(mock_state)
        requirements = updated_state.get("requirements")

        if not requirements and updated_state.get("error_logs"):
            raise RuntimeError(updated_state["error_logs"][-1])

        log_entry = GenerationLog(
            prompt=request.user_prompt,
            generated_code=json.dumps(requirements) if requirements else "",
            execution_status="requirements_generated" if requirements else "failed",
        )
        db.add(log_entry)
        await db.commit()
        await db.refresh(log_entry)

        return {
            "status": "success",
            "task_id": task_id,
            "log_id": str(log_entry.id),
            "requirements": requirements,
        }   
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/agents/uiux")
async def test_uiux_agent(
    request: UIUXTestRequest,
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Isolated endpoint to test the UI/UX Designer agent node directly."""
    task_id = str(uuid.uuid4())

    mock_state: Dict[str, Any] = {
        "task_id": task_id,
        "user_prompt": request.user_prompt,
        "requirements": request.requirements,
        "database_schema": request.database_schema,
        "human_feedback": request.human_feedback,
        "ui_ux_spec": None,
        "error_logs": [],
        "is_complete": False
    }

    try:
        updated_state = await uiux_designer_node(mock_state)
        uiux_spec = updated_state.get("ui_ux_spec")

        log_entry = GenerationLog(
            prompt=request.user_prompt,
            generated_code=json.dumps(uiux_spec) if uiux_spec else "",
            execution_status="uiux_generated" if uiux_spec else "failed"
        )
        db.add(log_entry)
        await db.commit()
        await db.refresh(log_entry)

        return {
            "status": "success",
            "task_id": task_id,
            "log_id": str(log_entry.id),
            "ui_ux_spec": uiux_spec
        }
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/agents/security")
async def test_security_auditor_agent(
    request: SecurityTestRequest,
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Isolated endpoint to test the Security Auditor agent node directly."""
    task_id = str(uuid.uuid4())

    mock_state: Dict[str, Any] = {
        "task_id": task_id,
        "user_prompt": request.user_prompt,
        "requirements": request.requirements,
        "database_schema": request.database_schema,
        "backend_code": request.backend_code,
        "human_feedback": request.human_feedback,
        "security_report": None,
        "error_logs": [],
        "is_complete": False,
    }

    try:
        updated_state = await security_auditor_node(mock_state)
        security_report = updated_state.get("security_report")

        if not security_report and updated_state.get("error_logs"):
            raise RuntimeError(updated_state["error_logs"][-1])

        log_entry = GenerationLog(
            prompt=request.user_prompt,
            generated_code=json.dumps(security_report) if security_report else "",
            execution_status="security_audited" if security_report else "failed",
        )
        db.add(log_entry)
        await db.commit()
        await db.refresh(log_entry)

        return {
            "status": "success",
            "task_id": task_id,
            "log_id": str(log_entry.id),
            "security_report": security_report,
        }
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    


@app.post("/api/orchestrate")
async def orchestrate_agents(
    request: ExecutionRequest,
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    task_id = str(uuid.uuid4())

    initial_state = {
        "task_id": task_id,
        "user_prompt": request.user_prompt,
        "requirements": None,
        "architecture_plan": None,
        "generated_code": "",
        "execution_result": None,
        "debug_attempts": 0,
        "error_logs": [],
        "is_complete": False
    }

    try:
        final_state = await mass_orchestrator.ainvoke(
            initial_state,
            config={"configurable": {"db": db}}
        )

        log_entry = GenerationLog(
            prompt=request.user_prompt,
            generated_code=final_state.get("generated_code"),
            execution_status="success" if final_state.get("is_complete") else "failed"
        )
        db.add(log_entry)
        await db.commit()

        return {
            "status": "success",
            "task_id": task_id,
            "orchestration_output": final_state
        }
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))