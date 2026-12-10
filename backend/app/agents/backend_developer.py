import json
import logging
import re
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, ValidationError

from app.core.ollama_client import ollama_client
from app.graph.state import AgentState
from app.services.tool_executor import execute_tool, tool_result_summary
from app.services.workspace import WorkspaceError, commit_entry, commit_workspace, get_workspace
from app.tools.schemas import ToolCall
from app.tools.terminal import run_command

logger = logging.getLogger(__name__)

AGENT_NAME = "backend_developer"


class EndpointSpec(BaseModel):
    method: str
    path: str
    description: str = ""


class CodeFileSpec(BaseModel):
    path: str = ""
    filename: str = ""
    purpose: str = ""
    code: str = ""


class BackendCodeOutput(BaseModel):
    framework: str = "FastAPI"
    endpoints: List[EndpointSpec] = Field(default_factory=list)
    dependencies: List[str] = Field(default_factory=list)
    folder_tree: List[str] = Field(default_factory=list)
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
  "folder_tree": [
    "app/",
    "app/main.py",
    "app/models.py",
    "app/routes/auth.py"
  ],
  "files": [
    {"path": "app/models.py", "purpose": "SQLAlchemy User, Role, and VerificationToken models"},
    {"path": "app/routes/auth.py", "purpose": "FastAPI auth, profile, and RBAC admin endpoints"}
  ],
  "design_notes": ["Key security or architecture note"]
}"""


def _strip_fences(code: str) -> str:
    code = re.sub(r"^```[\w+-]*\s*\n?", "", code.strip())
    code = re.sub(r"\n?```\s*$", "", code.strip())
    return code


def _build_prompt(state: AgentState) -> str:
    parts = [f"User Request: {state['user_prompt']}"]
    if state.get("requirements"):
        req = state["requirements"]
        features = req.get("features", [])
        names = [f.get("name") if isinstance(f, dict) else f for f in features]
        parts.append(f"Features: {names}")
    if state.get("ui_ux_spec"):
        screens = [s.get("route") for s in state["ui_ux_spec"].get("screens", []) if isinstance(s, dict)]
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
    if state.get("bug_report"):
        parts.append(
            "TEST FAILURE REPORT (fix these files, then the tests are re-run):\n"
            f"{json.dumps(state['bug_report'], indent=2)}"
        )
    else:
        exec_result = state.get("execution_result") or {}
        if exec_result.get("exit_code") not in (None, 0):
            err_out = (exec_result.get("stdout") or "") + "\n" + (exec_result.get("stderr") or "")
            parts.append(f"Previous Pytest Failure (FIX THIS):\n{err_out.strip()[:1200]}")
    parts.append("Generate the backend architecture and core code files in valid JSON.")
    return "\n\n".join(parts)


def _file_path(entry: Dict[str, Any]) -> str:
    path = str(entry.get("path") or entry.get("filename") or "").strip()
    while path.startswith("./"):
        path = path[2:]
    return path


async def _materialize(
    task_id: str, backend_data: Dict[str, Any]
) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[str]]:
    """Write every generated file into the task workspace and syntax-check it."""
    generated: List[Dict[str, Any]] = []
    tool_log: List[Dict[str, Any]] = []
    errors: List[str] = []

    db_schema_str = json.dumps(backend_data.get("database_schema") or {}, indent=2) if backend_data.get("database_schema") else ""
    python_paths: List[str] = []

    for file_entry in backend_data.get("files", []):
        path = _file_path(file_entry)
        if not path:
            errors.append("[Backend Developer]: generated file has no path; skipped")
            continue

        code = file_entry.get("code") or ""
        if not code.strip():
            code_prompt = (
                f"Write clean Python code for `{path}`.\n"
                f"Purpose: {file_entry.get('purpose', '')}\n"
                f"Framework: {backend_data.get('framework', 'FastAPI')}\n"
                f"Database Schema:\n{db_schema_str}\n\n"
                "Return ONLY the Python code, no markdown fences or explanations."
            )
            code = await ollama_client.generate_text(
                prompt=code_prompt,
                system_prompt="You are a Senior Python Backend Developer. Output only valid Python code.",
            )
        code = _strip_fences(code)
        file_entry["code"] = code

        result = await execute_tool(
            ToolCall(
                agent=AGENT_NAME,
                tool="write_file",
                task_id=task_id,
                args={"path": path, "content": code, "overwrite": True},
            )
        )
        tool_log.append(tool_result_summary(result))
        if not result.ok:
            errors.append(f"[Backend Developer]: failed to write {path}: {result.error}")
            continue
        generated.append({"path": path, "chars": len(code)})
        if path.endswith(".py"):
            python_paths.append(path)

    if python_paths:
        compile_result = await run_command(
            task_id, "python -m py_compile " + " ".join(python_paths), agent=AGENT_NAME
        )
        tool_log.append(tool_result_summary(compile_result))
        if not compile_result.ok:
            tail = (compile_result.stdout or compile_result.stderr or "").strip()[-1500:]
            errors.append(f"[Backend Developer]: syntax check failed:\n{tail}")

    return generated, tool_log, errors


async def backend_developer_node(state: AgentState) -> Dict[str, Any]:
    """Generates backend API structure and materializes the files in the workspace."""
    prompt = _build_prompt(state)
    task_id = state.get("task_id") or "default"

    try:
        raw_response = await ollama_client.generate_json(
            prompt=prompt,
            system_prompt=SYSTEM_PROMPT,
        )

        if isinstance(raw_response, dict):
            try:
                validated = BackendCodeOutput.model_validate(raw_response)
                backend_data: Dict[str, Any] = validated.model_dump()
                backend_data["files"] = [f for f in backend_data["files"] if _file_path(f)]
            except ValidationError as exc:
                logger.warning("BackendCodeOutput validation partial fallback: %s", exc)
                backend_data = raw_response
        else:
            backend_data = BackendCodeOutput(
                design_notes=[f"Unexpected non-dict LLM response: {raw_response}"]
            ).model_dump()

        if state.get("database_schema"):
            backend_data["database_schema"] = state["database_schema"]

        workspace = get_workspace(task_id)
        generated, tool_log, errors = await _materialize(task_id, backend_data)

        commit_hash = await commit_workspace(task_id, "Generate backend project files")
        if commit_hash:
            tool_log.append(commit_entry(commit_hash))

        update: Dict[str, Any] = {
            "backend_code": backend_data,
            "workspace_path": str(workspace),
            "generated_files": generated,
            "tool_results": tool_log,
        }
        if errors:
            update["error_logs"] = errors
        return update

    except WorkspaceError as e:
        return {"backend_code": None, "error_logs": [f"[Backend Developer Workspace Error]: {e}"]}
    except Exception as e:
        return {
            "backend_code": None,
            "error_logs": [f"[Backend Developer Error]: {str(e)}"],
        }
