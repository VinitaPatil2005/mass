import json
from app.core.ollama_client import ollama_client
from app.graph.state import AgentState

SYSTEM_PROMPT = """You are a Senior Backend Developer AI.
Generate clean, modular backend implementation details based on the requirements and UI/UX spec.
Keep code concise so the JSON fits within token limits.
Respond strictly in valid JSON with keys:
- "framework": string
- "endpoints": [{"method": string, "path": string, "description": string}]
- "database_schema": [{"table": string, "columns": [string]}]
- "files": [{"filename": string, "code": string}]
"""


async def backend_developer_node(state: AgentState) -> dict:
    """Generates backend API structure, schema, and core implementation files."""
    requirements = state.get("requirements") or {}
    ui_ux = state.get("ui_ux_spec") or {}

    prompt = (
        f"User Request: {state['user_prompt']}\n"
        f"Requirements: {json.dumps(requirements)}\n"
        f"UI/UX Spec: {json.dumps(ui_ux)}\n"
        "Generate the backend architecture and core code files in valid JSON."
    )

    try:
        response = await ollama_client.generate_json(
            prompt=prompt,
            system_prompt=SYSTEM_PROMPT,
        )
        return {"backend_code": response}

    except Exception as e:
        return {
            "backend_code": None,
            "error_logs": [f"[Backend Developer Error]: {str(e)}"],
        }