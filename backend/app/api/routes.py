import json
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from app.graph.orchestrator import mass_orchestrator

router = APIRouter()

class ExecutionRequest(BaseModel):
    user_prompt: str

@router.post("/api/orchestrate/stream")
async def stream_orchestration(request: ExecutionRequest):
    initial_state = {
        "user_prompt": request.user_prompt,
        "debug_attempts": 0,
        "error_logs": [],
        "is_complete": False
    }

    async def event_generator():
        async for event in mass_orchestrator.astream(initial_state):
            for node_name, node_output in event.items():
                # Extract the exact payload key for each specific agent
                if node_name == "planner":
                    payload = {
                        "architecture_plan": node_output.get("architecture_plan"),
                        "requirements": node_output.get("requirements")
                    }
                elif node_name == "code_generator":
                    payload = {
                        "generated_code": node_output.get("generated_code"),
                        "debug_attempts": node_output.get("debug_attempts")
                    }
                elif node_name == "executor":
                    payload = {
                        "execution_result": node_output.get("execution_result"),
                        "is_complete": node_output.get("is_complete"),
                        "error_logs": node_output.get("error_logs", [])[-1:] # Show latest error if failed
                    }
                else:
                    payload = node_output

                data = {
                    "agent": node_name,
                    "status": "completed",
                    "data": payload
                }
                yield f"data: {json.dumps(data)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")