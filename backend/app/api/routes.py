import json
import uuid
from typing import Any, Dict, Optional
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from app.graph.orchestrator import mass_orchestrator
from app.agents.backend_developer import backend_developer_node
from app.agents.tester import tester_node
from app.agents.documentation import documentation_node
from app.tools.filesystem import list_files as fs_list_files
from app.tools.filesystem import read_file as fs_read_file
from app.tools.filesystem import write_file as fs_write_file

router = APIRouter()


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
    return f"data: {json.dumps(event)}\n\n"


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
            yield f"data: {json.dumps(progress_event)}\n\n"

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
                yield f"data: {json.dumps(data)}\n\n"

    snapshot = mass_orchestrator.get_state(config)
    if snapshot.next:
        yield f"data: {json.dumps({'thread_id': thread_id, 'status': 'waiting_for_review', 'next': list(snapshot.next)})}\n\n"


# --- Workspace file API (used by the IDE frontend to browse/edit generated files) ---


class WorkspaceFileWrite(BaseModel):
    path: str
    content: str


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
