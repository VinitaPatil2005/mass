import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, ValidationError

from app.core.ollama_client import ollama_client
from app.graph.state import AgentState
from app.services.workspace import get_workspace
from app.tools.filesystem import write_file
from app.tools.terminal import run_command

logger = logging.getLogger(__name__)

PYTEST_TIMEOUT_SECONDS = 30
MAX_TRACEBACK_CHARS = 4000

FAILED_LINE_RE = re.compile(r"^(?:FAILED|ERROR)\s+(\S+)(?:\s+-\s+(.*))?$", re.MULTILINE)
TRACEBACK_FILE_RE = re.compile(r"^([\w./-]+\.py):\d+: in ", re.MULTILINE)
ERROR_LINE_RE = re.compile(r"^E\s+(.+)$", re.MULTILINE)
SECTION_RE = re.compile(r"^_{3,} (.+?) _{3,}$", re.MULTILINE)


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
                {"path": f.get("path") or f.get("filename"), "purpose": f.get("purpose")}
                for f in state["backend_code"].get("files", [])
            ],
        }
        parts.append(f"Backend Architecture:\n{json.dumps(backend_summary, indent=2)}")
    if state.get("human_feedback"):
        parts.append(f"Human Review Feedback (address this):\n{state['human_feedback']}")
    if state.get("bug_report"):
        parts.append(
            "Previous test failure to cover:\n"
            f"{json.dumps(state['bug_report'], indent=2)}"
        )
    parts.append("Generate the API test plan and test file structure in valid JSON.")
    return "\n\n".join(parts)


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
    """Writes generated backend + test files to the task workspace and runs pytest -v."""
    for f in backend_files:
        fname = os.path.basename(f.get("path") or f.get("filename") or "app.py")
        write_file(task_id, fname, _strip_fences(f.get("code", "")), overwrite=True)

    for f in test_files:
        fname = os.path.basename(f.get("path") or f.get("filename") or "test_api.py")
        write_file(task_id, fname, _strip_fences(f.get("code", "")), overwrite=True)

    command = "python -m pytest -v"
    result = await run_command(task_id, command, timeout=PYTEST_TIMEOUT_SECONDS, agent="tester")
    return {
        "command": command,
        "working_dir": str(get_workspace(task_id)),
        "exit_code": result.exit_code if result.exit_code is not None else -1,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def _parse_failure_report(execution_result: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Turns raw pytest output into a bug report for the agent that wrote the code.

    Returns None when the run passed (or produced no failure signal).
    """
    if not execution_result or execution_result.get("exit_code", 0) == 0:
        return None

    output = "\n".join(
        str(part) for part in (execution_result.get("stdout"), execution_result.get("stderr")) if part
    )

    failing_tests: List[str] = []
    failure_messages: Dict[str, str] = {}
    for match in FAILED_LINE_RE.finditer(output):
        node_id = match.group(1)
        if node_id not in failing_tests:
            failing_tests.append(node_id)
        message = (match.group(2) or "").strip()
        if message:
            failure_messages[node_id] = message

    files_involved = {m.group(1) for m in TRACEBACK_FILE_RE.finditer(output)}
    for node_id in failing_tests:
        files_involved.add(node_id.split("::")[0])
    files_involved = sorted(f for f in files_involved if f and not f.startswith("_logs"))

    assertion_lines = [m.group(1).strip() for m in ERROR_LINE_RE.finditer(output)]

    sections = list(SECTION_RE.finditer(output))
    if sections:
        start = sections[0].start()
        end = sections[1].start() if len(sections) > 1 else len(output)
        traceback_text = output[start:end][:MAX_TRACEBACK_CHARS]
    else:
        traceback_text = output[:MAX_TRACEBACK_CHARS]

    if not failing_tests and not assertion_lines:
        return None

    hints = list(dict.fromkeys(assertion_lines or failure_messages.values()))
    fix_description = " | ".join(hints)[:1500] or "Tests failed; inspect the traceback and fix the named files."

    return {
        "failing_tests": failing_tests[:20],
        "traceback": traceback_text,
        "files_involved": files_involved[:20],
        "fix_description": fix_description,
    }


async def tester_node(state: AgentState) -> Dict[str, Any]:
    """Generates API test cases, runs them in the workspace, and reports failures."""
    prompt = _build_prompt(state)
    task_id = state.get("task_id") or "direct-test"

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
        backend_filenames = [f.get("path") or f.get("filename", "") for f in backend_files]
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
            task_id=task_id,
            backend_files=backend_files,
            test_files=test_data.get("test_files", []),
        )

        debug_attempts = state.get("debug_attempts", 0)
        if execution_result.get("exit_code", 0) != 0:
            debug_attempts += 1

        bug_report = _parse_failure_report(execution_result)

        return {
            "test_suite": test_data,
            "execution_result": execution_result,
            "debug_attempts": debug_attempts,
            "bug_report": bug_report,
        }

    except Exception as e:
        return {
            "test_suite": None,
            "error_logs": [f"[Tester Error]: {str(e)}"],
        }
