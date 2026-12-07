import json
from app.core.ollama_client import ollama_client
from app.graph.state import AgentState

SYSTEM_PROMPT = """You are a Senior UI/UX Designer AI.
Design a clean, responsive user interface specification based on the software requirements and architecture plan.
Keep values concise so the JSON fits within token limits.
Respond strictly in valid JSON with keys:
- "theme": {"palette": [hex strings], "typography": string, "layout_type": string}
- "screens": [{"name": string, "route": string, "purpose": string, "components": [string]}]
- "user_flows": [string]
- "accessibility_notes": [string]
"""


async def uiux_designer_node(state: AgentState) -> dict:
    """Generates structured UI/UX design specifications for the frontend/UI layer."""
    requirements = state.get("requirements") or {}
    architecture = state.get("architecture_plan") or {}

    prompt = (
        f"User Request: {state['user_prompt']}\n"
        f"Requirements: {json.dumps(requirements)}\n"
        f"Architecture: {json.dumps(architecture)}\n"
        "Generate a concise, structured UI/UX JSON specification."
    )

    try:
        response = await ollama_client.generate_json(
            prompt=prompt,
            system_prompt=SYSTEM_PROMPT,
        )
        return {"ui_ux_spec": response}

    except Exception as e:
        return {
            "ui_ux_spec": None,
            "error_logs": [f"[UI/UX Designer Agent Error]: {str(e)}"],
        }