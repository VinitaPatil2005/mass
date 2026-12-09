import json
import logging
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, ValidationError

from app.core.ollama_client import ollama_client
from app.graph.state import AgentState

logger = logging.getLogger(__name__)


class EndpointSpec(BaseModel):
    method: str
    path: str
    description: str = ""


class CodeFileSpec(BaseModel):
    filename: str
    purpose: str = ""
    code: str = ""


class BackendCodeOutput(BaseModel):
    framework: str = "FastAPI"
    endpoints: List[EndpointSpec] = Field(default_factory=list)
    dependencies: List[str] = Field(default_factory=list)
    files: List[CodeFileSpec] = Field(default_factory=list)
    design_notes: List[str] = Field(default_factory=list)


SYSTEM_PROMPT = """You are a Senior Backend Developer AI.
Given the user request, requirements, UI/UX spec, and the approved database schema, design and implement a clean, modular backend.
Use the provided database schema directly (do NOT redefine the database schema).
IMPORTANT: To ensure valid JSON with small models, do NOT put raw multi-line code inside JSON strings. Instead, describe each file's "purpose" and key functions/classes concisely.

Respond strictly in valid JSON matching this exact structure:
{
  "framework": "FastAPI + SQLAlchemy + JWT",
  "endpoints": [
    {"method": "POST", "path": "/auth/register", "description": "Register a new user"}
  ],
  "dependencies": ["fastapi", "sqlalchemy", "passlib[bcrypt]", "python-jose"],
  "files": [
    {"filename": "models.py", "purpose": "SQLAlchemy User, Role, and VerificationToken models"},
    {"filename": "routes.py", "purpose": "FastAPI auth, profile, and RBAC admin endpoints"}
  ],
  "design_notes": ["Key security or architecture note"]
}"""


def _build_prompt(state: AgentState) -> str:
    parts = [f"User Request: {state['user_prompt']}"]
    if state.get("requirements"):
        req = state["requirements"]
        parts.append(f"Features: {[f.get('name') for f in req.get('features', [])]}")
    if state.get("ui_ux_spec"):
        screens = [s.get("route") for s in state["ui_ux_spec"].get("screens", [])]
        parts.append(f"UI Routes: {screens}")
    if state.get("database_schema"):
        tables = [
            {
                "table": t.get("name"),
                "columns": [f"{c.get('name')} ({c.get('type')})" for c in t.get("columns", [])],
            }
            for t in state["database_schema"].get("tables", [])
        ]
        parts.append(f"Database Tables:\n{json.dumps(tables, indent=2)}")
    if state.get("human_feedback"):
        parts.append(f"Human Review Feedback (address this):\n{state['human_feedback']}")
    exec_result = state.get("execution_result") or {}
    if exec_result.get("exit_code", 0) != 0:
        err_out = (exec_result.get("stdout") or "") + "\n" + (exec_result.get("stderr") or "")
        parts.append(f"Previous Pytest Failure (FIX THIS):\n{err_out.strip()[:1200]}")
    parts.append("Generate the backend architecture and core code files in valid JSON.")
    return "\n\n".join(parts)


async def backend_developer_node(state: AgentState) -> Dict[str, Any]:
    """Generates backend API structure and core implementation files from the database schema."""
    prompt = _build_prompt(state)

    try:
        raw_response = await ollama_client.generate_json(
            prompt=prompt,
            system_prompt=SYSTEM_PROMPT,
        )

        if isinstance(raw_response, dict):
            try:
                validated = BackendCodeOutput.model_validate(raw_response)
                backend_data: Dict[str, Any] = validated.model_dump()
            except ValidationError as exc:
                logger.warning("BackendCodeOutput validation partial fallback: %s", exc)
                backend_data = raw_response
        else:
            backend_data = BackendCodeOutput(
                design_notes=[f"Unexpected non-dict LLM response: {raw_response}"]
            ).model_dump()

        # Step 2: Generate actual code for each planned file as plain text
        db_schema_str = json.dumps(state.get("database_schema") or {}, indent=2)
        for file_entry in backend_data.get("files", []):
            filename = file_entry.get("filename", "module.py")
            purpose = file_entry.get("purpose", "")
            code_prompt = (
                f"Write clean Python code for `{filename}`.\n"
                f"Purpose: {purpose}\n"
                f"Framework: {backend_data.get('framework', 'FastAPI')}\n"
                f"Database Schema:\n{db_schema_str}\n\n"
                "Return ONLY the Python code, no markdown fences or explanations."
            )
            file_entry["code"] = await ollama_client.generate_text(
                prompt=code_prompt,
                system_prompt="You are a Senior Python Backend Developer. Output only valid Python code.",
            )

        return {"backend_code": backend_data}

    except Exception as e:
        return {
            "backend_code": None,
            "error_logs": [f"[Backend Developer Error]: {str(e)}"],
        }
