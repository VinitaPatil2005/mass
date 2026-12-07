import json
import logging
from typing import Any, Dict, List
from pydantic import BaseModel, Field, ValidationError

from app.core.ollama_client import ollama_client
from app.graph.state import AgentState

logger = logging.getLogger(__name__)


class TestCaseSpec(BaseModel):
    name: str
    endpoint: str
    method: str = "GET"
    scenario: str = ""
    expected_status: int = 200


class TestFileSpec(BaseModel):
    filename: str
    purpose: str = ""
    code: str = ""


class TestSuiteOutput(BaseModel):
    framework: str = "pytest + FastAPI TestClient"
    test_cases: List[TestCaseSpec] = Field(default_factory=list)
    test_files: List[TestFileSpec] = Field(default_factory=list)
    coverage_summary: List[str] = Field(default_factory=list)


SYSTEM_PROMPT = """You are a Senior QA & API Testing Engineer AI.
Given the user request, requirements, and the generated backend endpoints/files, design a comprehensive API test suite.
IMPORTANT: To ensure valid JSON with small models, do NOT put raw multi-line code inside JSON strings. Instead, describe each test file's "purpose".

Respond strictly in valid JSON matching this exact structure:
{
  "framework": "pytest + FastAPI TestClient",
  "test_cases": [
    {
      "name": "test_register_user_success",
      "endpoint": "/auth/register",
      "method": "POST",
      "scenario": "Valid email and password registers a new user",
      "expected_status": 201
    }
  ],
  "test_files": [
    {"filename": "test_auth.py", "purpose": "Tests for registration, login, and email verification"},
    {"filename": "test_profile_rbac.py", "purpose": "Tests for user profile and admin RBAC endpoints"}
  ],
  "coverage_summary": ["Covers happy paths, validation errors, and 403 RBAC checks"]
}"""


def _build_prompt(state: AgentState) -> str:
    parts = [f"User Request: {state['user_prompt']}"]
    if state.get("requirements"):
        parts.append(f"Requirements:\n{json.dumps(state['requirements'], indent=2)}")
    if state.get("backend_code"):
        backend_summary = {
            "framework": state["backend_code"].get("framework"),
            "endpoints": state["backend_code"].get("endpoints", []),
            "files": [
                {"filename": f.get("filename"), "purpose": f.get("purpose")}
                for f in state["backend_code"].get("files", [])
            ],
        }
        parts.append(f"Backend Architecture:\n{json.dumps(backend_summary, indent=2)}")
    if state.get("human_feedback"):
        parts.append(f"Human Review Feedback (address this):\n{state['human_feedback']}")
    parts.append("Generate the API test plan and test file structure in valid JSON.")
    return "\n\n".join(parts)


async def tester_node(state: AgentState) -> Dict[str, Any]:
    """Generates API test cases and pytest test files for the backend."""
    prompt = _build_prompt(state)

    try:
        raw_response = await ollama_client.generate_json(
            prompt=prompt,
            system_prompt=SYSTEM_PROMPT,
        )

        if isinstance(raw_response, dict):
            try:
                validated = TestSuiteOutput.model_validate(raw_response)
                test_data: Dict[str, Any] = validated.model_dump()
            except ValidationError as exc:
                logger.warning("TestSuiteOutput validation partial fallback: %s", exc)
                test_data = raw_response
        else:
            test_data = TestSuiteOutput(
                coverage_summary=[f"Unexpected non-dict LLM response: {raw_response}"]
            ).model_dump()

        # Step 2: Generate actual pytest code for each planned test file as plain text
        endpoints_str = json.dumps((state.get("backend_code") or {}).get("endpoints", []), indent=2)
        for file_entry in test_data.get("test_files", []):
            filename = file_entry.get("filename", "test_api.py")
            purpose = file_entry.get("purpose", "")
            code_prompt = (
                f"Write clean pytest + FastAPI TestClient code for `{filename}`.\n"
                f"Purpose: {purpose}\n"
                f"Endpoints to test:\n{endpoints_str}\n\n"
                "Return ONLY the Python test code, no markdown fences or explanations."
            )
            file_entry["code"] = await ollama_client.generate_text(
                prompt=code_prompt,
                system_prompt="You are a Senior QA Engineer. Output only valid Python pytest code.",
            )

        return {"test_suite": test_data}

    except Exception as e:
        return {
            "test_suite": None,
            "error_logs": [f"[Tester Error]: {str(e)}"],
        }
