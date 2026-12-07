import json
from app.core.ollama_client import ollama_client
from app.graph.state import AgentState

SYSTEM_PROMPT = """You are a Senior QA Automation & Test Engineer AI.
Write unit and integration test cases covering the requirements and generated backend endpoints.
Keep test code concise so the JSON fits within token limits.
Respond strictly in valid JSON with keys:
- "test_framework": string
- "test_cases": [{"id": string, "scenario": string, "expected_result": string}]
- "test_files": [{"filename": string, "code": string}]
"""


async def tester_node(state: AgentState) -> dict:
    """Generates structured test scenarios and runnable test code."""
    requirements = state.get("requirements") or {}
    backend = state.get("backend_code") or {}

    prompt = (
        f"Requirements: {json.dumps(requirements)}\n"
        f"Backend Implementation: {json.dumps(backend)}\n"
        "Generate concise test cases and test code in valid JSON."
    )

    try:
        response = await ollama_client.generate_json(
            prompt=prompt,
            system_prompt=SYSTEM_PROMPT,
        )
        return {"test_suite": response}

    except Exception as e:
        return {
            "test_suite": None,
            "error_logs": [f"[Tester Agent Error]: {str(e)}"],
        }