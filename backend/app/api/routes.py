import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from app.graph.orchestrator import mass_orchestrator
from app.agents.backend_developer import backend_developer_node
from app.agents.tester import tester_node
from app.agents.documentation import documentation_node
from app.services.workspace import (
    list_workspaces,
    read_workspace_meta,
    update_workspace_meta,
    workspace_root,
)
from app.tools.filesystem import list_files as fs_list_files
from app.tools.filesystem import read_file as fs_read_file
from app.tools.filesystem import write_file as fs_write_file

router = APIRouter()

# Threads alive in this server process: thread_id -> "running" | "waiting_for_review".
# The checkpointer is in-memory, so this map resets with the server.
_ACTIVE_THREADS: Dict[str, str] = {}

# Replayable SSE frames per thread, so a browser refresh can restore the IDE
# progress view. Mirrors the lifetime of the in-memory checkpointer.
_THREAD_EVENTS: Dict[str, list] = {}
_MAX_THREAD_EVENTS = 500

# Agents, in pipeline order, and the state key each one fills in.
_AGENT_STATE_KEYS = [
    ("requirement_analyst", "requirements"),
    ("uiux_designer", "ui_ux_spec"),
    ("database_designer", "database_schema"),
    ("backend_developer", "backend_code"),
    ("tester", "test_suite"),
    ("security_auditor", "security_report"),
    ("documentation", "documentation"),
]


def _frame(thread_id: str, payload: Dict[str, Any]) -> str:
    """Serialize one SSE frame and keep it for replay after a reload."""
    payload.setdefault("ts", datetime.now(timezone.utc).astimezone().strftime("%H:%M:%S"))
    history = _THREAD_EVENTS.setdefault(thread_id, [])
    history.append(payload)
    if len(history) > _MAX_THREAD_EVENTS:
        del history[: len(history) - _MAX_THREAD_EVENTS]
    return f"data: {json.dumps(payload)}\n\n"


def _start_workspace_meta(task_id: str, prompt: str) -> None:
    meta = read_workspace_meta(task_id)
    fields: Dict[str, Any] = {"prompt": prompt, "status": "running"}
    if not meta.get("created_at"):
        fields["created_at"] = datetime.now(timezone.utc).isoformat()
    update_workspace_meta(task_id, **fields)


class ExecutionRequest(BaseModel):
    user_prompt: str
    thread_id: Optional[str] = None


class ReviewRequest(BaseModel):
    thread_id: str
    approved: bool
    feedback: Optional[str] = None


class BackendDeveloperTestRequest(BaseModel):
    user_prompt: str
    requirements: Optional[Dict[str, Any]] = None
    ui_ux_spec: Optional[Dict[str, Any]] = None
    database_schema: Optional[Dict[str, Any]] = None
    human_feedback: Optional[str] = None


class TesterTestRequest(BaseModel):
    user_prompt: str
    requirements: Optional[Dict[str, Any]] = None
    backend_code: Optional[Dict[str, Any]] = None
    human_feedback: Optional[str] = None


class DocumentationTestRequest(BaseModel):
    user_prompt: str
    requirements: Optional[Dict[str, Any]] = None
    database_schema: Optional[Dict[str, Any]] = None
    backend_code: Optional[Dict[str, Any]] = None
    security_report: Optional[Dict[str, Any]] = None
    human_feedback: Optional[str] = None


AGENT_PAYLOAD_KEYS = {
    "requirement_analyst": ["requirements"],
    "uiux_designer": ["ui_ux_spec", "generated_files", "tool_results"],
    "database_designer": ["database_schema", "generated_files", "tool_results"],
    "backend_developer": ["backend_code", "generated_code", "generated_files", "tool_results"],
    "tester": ["test_suite", "execution_result", "bug_report", "tool_results"],
    "security_auditor": ["security_report", "tool_results"],
    "documentation": ["documentation", "is_complete", "generated_files", "tool_results"],
}


def _tool_event(thread_id: str, node_name: str, entry: Dict[str, Any]) -> str:
    """SSE frame describing one tool invocation (file write, command run, ...)."""
    detail = entry.get("error") or entry.get("warning") or ""
    if not detail and entry.get("entries"):
        detail = "; ".join(str(e) for e in entry["entries"][:5])
    if not detail and entry.get("diff"):
        detail = entry["diff"][:500]
    event = {
        "thread_id": thread_id,
        "agent": node_name,
        "status": "tool",
        "tool": entry.get("tool"),
        "ok": bool(entry.get("ok")),
        "exit_code": entry.get("exit_code"),
        "detail": detail,
    }
    return _frame(thread_id, event)


def _extract_payload(node_name: str, node_output: Dict[str, Any]) -> Dict[str, Any]:
    keys = AGENT_PAYLOAD_KEYS.get(node_name)
    if not keys or not isinstance(node_output, dict):
        return node_output if isinstance(node_output, dict) else {"output": node_output}
    return {k: node_output.get(k) for k in keys if k in node_output}


async def _stream_graph(input_state: Optional[Dict[str, Any]], thread_id: str):
    config = {"configurable": {"thread_id": thread_id}}
    yield f"data: {json.dumps({'thread_id': thread_id, 'status': 'log', 'message': 'Orchestrator started execution...'})}\n\n"
    async for event in mass_orchestrator.astream(input_state, config=config):
        for node_name, node_output in event.items():
            if node_name == "__interrupt__":
                continue
            yield f"data: {json.dumps({'thread_id': thread_id, 'agent': node_name, 'status': 'log', 'message': f'[{node_name}] Completed'})}\n\n"
            if node_name == "tester" and isinstance(node_output, dict):
                exec_res = node_output.get("execution_result") or {}
                if exec_res.get("exit_code", 0) != 0:
                    err_snippet = (exec_res.get("stdout") or exec_res.get("stderr") or "").strip()[-300:]
                    yield f"data: {json.dumps({'thread_id': thread_id, 'agent': 'tester', 'status': 'progress', 'step': 'Pytest failed — backtracking to backend_developer to fix', 'detail': err_snippet})}\n\n"
                else:
                    yield f"data: {json.dumps({'thread_id': thread_id, 'agent': 'tester', 'status': 'progress', 'step': 'All pytest cases passed', 'detail': None})}\n\n"
            data = {
                "thread_id": thread_id,
                "agent": node_name,
                "status": "completed",
                "data": _extract_payload(node_name, node_output),
            }
            yield f"data: {json.dumps(data)}\n\n"

    snapshot = mass_orchestrator.get_state(config)
    if snapshot.next:
        next_nodes = list(snapshot.next)
        yield f"data: {json.dumps({'thread_id': thread_id, 'status': 'log', 'message': f'Paused for human review before: {next_nodes}'})}\n\n"
        yield f"data: {json.dumps({'thread_id': thread_id, 'status': 'waiting_for_review', 'next': next_nodes})}\n\n"


@router.post("/api/orchestrate/stream")
async def stream_orchestration(request: ExecutionRequest):
    thread_id = request.thread_id or str(uuid.uuid4())
    _ACTIVE_THREADS[thread_id] = "running"
    _start_workspace_meta(thread_id, request.user_prompt)
    initial_state = {
        "task_id": thread_id,
        "user_prompt": request.user_prompt,
        "debug_attempts": 0,
        "error_logs": [],
        "is_complete": False,
        "review_approved": None,
        "human_feedback": None,
    }
    return StreamingResponse(_stream_graph(initial_state, thread_id), media_type="text/event-stream")


@router.post("/api/orchestrate/review")
async def submit_review(request: ReviewRequest):
    config = {"configurable": {"thread_id": request.thread_id}}
    snapshot = mass_orchestrator.get_state(config)
    if not snapshot.values or "user_prompt" not in snapshot.values:
        raise HTTPException(
            status_code=404,
            detail=f"Thread '{request.thread_id}' not found (server may have reloaded). Start a new run via /api/orchestrate/stream.",
        )
    mass_orchestrator.update_state(
        config,
        {
            "review_approved": request.approved,
            "human_feedback": request.feedback,
        },
    )
    return StreamingResponse(_stream_graph(None, request.thread_id), media_type="text/event-stream")


@router.post("/api/agents/backend-developer")
async def test_backend_developer(request: BackendDeveloperTestRequest):
    state = {
        "task_id": "direct-test",
        "user_prompt": request.user_prompt,
        "requirements": request.requirements,
        "ui_ux_spec": request.ui_ux_spec,
        "database_schema": request.database_schema,
        "human_feedback": request.human_feedback,
        "debug_attempts": 0,
        "error_logs": [],
        "is_complete": False,
    }
    return await backend_developer_node(state)


@router.post("/api/agents/tester")
async def test_tester_agent(request: TesterTestRequest):
    state = {
        "task_id": "direct-test",
        "user_prompt": request.user_prompt,
        "requirements": request.requirements,
        "backend_code": request.backend_code,
        "human_feedback": request.human_feedback,
        "debug_attempts": 0,
        "error_logs": [],
        "is_complete": False,
    }
    return await tester_node(state)


@router.post("/api/agents/documentation")
async def test_documentation_agent(request: DocumentationTestRequest):
    state = {
        "task_id": "direct-test",
        "user_prompt": request.user_prompt,
        "requirements": request.requirements,
        "database_schema": request.database_schema,
        "backend_code": request.backend_code,
        "security_report": request.security_report,
        "human_feedback": request.human_feedback,
        "debug_attempts": 0,
        "error_logs": [],
        "is_complete": False,
    }
    return await documentation_node(state)
    

async def _stream_graph(input_state: Optional[Dict[str, Any]], thread_id: str):
    config = {"configurable": {"thread_id": thread_id}}
    _ACTIVE_THREADS[thread_id] = "running"
    update_workspace_meta(thread_id, status="running")

    try:
        async for mode, chunk in mass_orchestrator.astream(
            input_state,
            config=config,
            stream_mode=["updates", "custom"],
        ):
            if mode == "custom" and isinstance(chunk, dict):
                progress_event = {
                    "thread_id": thread_id,
                    "agent": chunk.get("agent", "system"),
                    "status": "progress",
                    "step": chunk.get("step", "Processing..."),
                    "detail": chunk.get("detail", ""),
                }
                yield _frame(thread_id, progress_event)

            elif mode == "updates" and isinstance(chunk, dict):
                for node_name, node_output in chunk.items():
                    if node_name == "__interrupt__":
                        continue
                    if isinstance(node_output, dict):
                        for entry in node_output.get("tool_results") or []:
                            if isinstance(entry, dict):
                                yield _tool_event(thread_id, node_name, entry)
                    data = {
                        "thread_id": thread_id,
                        "agent": node_name,
                        "status": "completed",
                        "data": _extract_payload(node_name, node_output),
                    }
                    yield _frame(thread_id, data)
    finally:
        # Record whether the graph paused at a human gate or finished, so the
        # dashboard can tell ongoing projects from completed ones.
        status = "completed"
        try:
            if mass_orchestrator.get_state(config).next:
                status = "waiting_for_review"
        except Exception:
            pass
        if status == "completed":
            _ACTIVE_THREADS.pop(thread_id, None)
        else:
            _ACTIVE_THREADS[thread_id] = status
        update_workspace_meta(thread_id, status=status)

    snapshot = mass_orchestrator.get_state(config)
    if snapshot.next:
        yield _frame(
            thread_id,
            {"thread_id": thread_id, "status": "waiting_for_review", "next": list(snapshot.next)},
        )


@router.get("/api/orchestrate/state/{thread_id}")
async def orchestration_state(thread_id: str):
    """Graph snapshot plus replayable events, used to restore the IDE after reload."""
    config = {"configurable": {"thread_id": thread_id}}
    snapshot = mass_orchestrator.get_state(config)
    values = getattr(snapshot, "values", None) or {}
    next_nodes = list(getattr(snapshot, "next", None) or ())
    active = _ACTIVE_THREADS.get(thread_id)
    completed = [agent for agent, key in _AGENT_STATE_KEYS if values.get(key)]
    return {
        "thread_id": thread_id,
        "exists": bool(values),
        "active": bool(active),
        "status": active or ("waiting_for_review" if next_nodes else "idle"),
        "next": next_nodes,
        "prompt": values.get("user_prompt"),
        "is_complete": values.get("is_complete"),
        "completed_agents": completed,
        "events": _THREAD_EVENTS.get(thread_id, []),
    }


# --- Workspace file API (used by the IDE frontend to browse/edit generated files) ---


class WorkspaceFileWrite(BaseModel):
    path: str
    content: str


@router.get("/api/workspace/projects")
async def workspace_projects():
    """Every generated project on disk, newest first, for the dashboard."""
    projects = list_workspaces()
    for project in projects:
        active_status = _ACTIVE_THREADS.get(project["task_id"])
        project["active"] = bool(active_status)
        if active_status:
            project["status"] = active_status
    return {"projects": projects, "workspace_root": str(workspace_root())}


@router.get("/api/workspace/{task_id}/files")
async def workspace_files(task_id: str):
    result = fs_list_files(task_id)
    if not result.ok:
        raise HTTPException(status_code=400, detail=result.error)
    return {"task_id": task_id, "files": result.entries}


@router.get("/api/workspace/{task_id}/file")
async def workspace_read_file(task_id: str, path: str):
    result = fs_read_file(task_id, path)
    if not result.ok:
        raise HTTPException(status_code=404, detail=result.error)
    return {"task_id": task_id, "path": path, "content": result.stdout}


@router.put("/api/workspace/{task_id}/file")
async def workspace_write_file(task_id: str, payload: WorkspaceFileWrite):
    result = fs_write_file(task_id, payload.path, payload.content, overwrite=True)
    if not result.ok:
        raise HTTPException(status_code=400, detail=result.error)
    return {"task_id": task_id, "path": payload.path, "saved": True}
