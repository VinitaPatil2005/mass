import json
from app.core.ollama_client import ollama_client
from app.graph.state import AgentState

SYSTEM_PROMPT = """You are a Senior Technical Writer AI.
Produce clean, developer-ready project documentation summarizing the system, APIs, setup steps, and security notes.
Keep values concise so the JSON fits within token limits.
Respond strictly in valid JSON with keys:
- "project_title": string
- "overview": string
- "setup_instructions": [string]
- "api_reference": [{"endpoint": string, "usage": string}]
- "security_and_testing_notes": [string]
"""


async def documentation_node(state: AgentState) -> dict:
    """Compiles final project documentation from all upstream agent outputs."""
    summary_context = {
        "requirements": state.get("requirements") or {},
        "ui_ux": (state.get("ui_ux_spec") or {}).get("screens", []),
        "endpoints": (state.get("backend_code") or {}).get("endpoints", []),
        "test_count": len((state.get("test_suite") or {}).get("test_cases", [])),
        "security_risk": (state.get("security_report") or {}).get("risk_level", "UNKNOWN"),
    }

    prompt = (
        f"Project Context: {json.dumps(summary_context)}\n"
        "Generate concise project documentation in valid JSON."
    )

    try:
        response = await ollama_client.generate_json(
            prompt=prompt,
            system_prompt=SYSTEM_PROMPT,
        )
        return {"documentation": response, "is_complete": True}

    except Exception as e:
        return {
            "documentation": None,
            "is_complete": True,
            "error_logs": [f"[Documentation Agent Error]: {str(e)}"],
        }