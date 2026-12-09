import asyncio
import json
import logging
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List
from pydantic import BaseModel, Field, ValidationError
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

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


async def _fetch_mysrc_context(query: str) -> str:
    server_params = StdioServerParameters(
        command="npx",  # or "python", "uvx", etc.
        args=["-y", "mysrc-mcp"],  # your mysrc MCP command/args
    )
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            # Replace "search_source" & arguments with your mysrc MCP tool name
            result = await session.call_tool("search_source", {"query": query})
            return "\n".join(getattr(c, "text", str(c)) for c in result.content)
def _strip_fences(code: str) -> str:
    code = re.sub(r"^```(?:python)?\s*\n?", "", code.strip())
    code = re.sub(r"\n?```\s*$", "", code.strip())
    # Convert relative imports (e.g. `from .database import ...`) to flat imports for pytest
    code = re.sub(r"^from \.(\w+)\s+import\s+", r"from \1 import ", code, flags=re.MULTILINE)
    return code


async def _run_pytest_in_workspace(
    task_id: str,
    backend_files: List[Dict[str, Any]],
    test_files: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Writes generated backend + test files to generated_projects/<task_id> and runs pytest -v."""
    work_dir = Path(tempfile.gettempdir()) / "mass_generated_projects" / (task_id or "default_test")
    work_dir.mkdir(parents=True, exist_ok=True)

    for f in backend_files:
        fname = os.path.basename(f.get("filename") or "app.py")
        (work_dir / fname).write_text(_strip_fences(f.get("code", "")), encoding="utf-8")

    for f in test_files:
        fname = os.path.basename(f.get("filename") or "test_api.py")
        (work_dir / fname).write_text(_strip_fences(f.get("code", "")), encoding="utf-8")

    proc = await asyncio.create_subprocess_exec(
        sys.executable, "-m", "pytest", "-v",
        cwd=str(work_dir),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=30.0)
        return {
            "command": f"{sys.executable} -m pytest -v",
            "working_dir": str(work_dir),
            "exit_code": proc.returncode,
            "stdout": stdout_b.decode("utf-8", errors="replace"),
            "stderr": stderr_b.decode("utf-8", errors="replace"),
        }
    except asyncio.TimeoutError:
        proc.kill()
        return {
            "command": f"{sys.executable} -m pytest -v",
            "working_dir": str(work_dir),
            "exit_code": -1,
            "stdout": "",
            "stderr": "pytest execution timed out after 30s",
        }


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
        if not test_data.get("test_files"):
            test_data["test_files"] = [
                {"filename": "test_api.py", "purpose": "API endpoint tests", "code": ""}
            ]
        backend_files = (state.get("backend_code") or {}).get("files", [])
        backend_filenames = [f.get("filename", "") for f in backend_files]
        endpoints_str = json.dumps((state.get("backend_code") or {}).get("endpoints", []), indent=2)
        for file_entry in test_data.get("test_files", []):
            filename = file_entry.get("filename", "test_api.py")
            if not filename.startswith("test_"):
                filename = f"test_{filename}"
                file_entry["filename"] = filename
            purpose = file_entry.get("purpose", "")
            code_prompt = (
                f"Write clean pytest + FastAPI TestClient code for `{filename}`.\n"
                f"Purpose: {purpose}\n"
                f"Available backend files in this directory: {backend_filenames}\n"
                f"Endpoints to test:\n{endpoints_str}\n\n"
                "IMPORTANT: Import `app` from the actual backend module (e.g., `from routes import app` or `from main import app`). "
                "NEVER use placeholder module names like `your_fastapi_app`.\n"
                "Every test function MUST start with `def test_`.\n"
                "Return ONLY the Python test code, no markdown fences or explanations."
            )
            file_entry["code"] = await ollama_client.generate_text(
                prompt=code_prompt,
                system_prompt="You are a Senior QA Engineer. Output only valid Python pytest code.",
            )

        execution_result = await _run_pytest_in_workspace(
            task_id=state.get("task_id", "direct-test"),
            backend_files=(state.get("backend_code") or {}).get("files", []),
            test_files=test_data.get("test_files", []),
        )

        debug_attempts = state.get("debug_attempts", 0)
        if execution_result.get("exit_code", 0) != 0:
            debug_attempts += 1

        return {
            "test_suite": test_data,
            "execution_result": execution_result,
            "debug_attempts": debug_attempts,
        }

    except Exception as e:
        return {
            "test_suite": None,
            "error_logs": [f"[Tester Error]: {str(e)}"],
        }
