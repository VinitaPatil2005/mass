from unittest.mock import AsyncMock, patch

import pytest

from app.agents import tester as tester_mod
from app.core.config import get_settings

FAILING_OUTPUT = """============================= test session starts ==============================
platform darwin -- Python 3.11.15, pytest-8.3.4
collected 1 item

=================================== FAILURES ===================================
___________________________ test_health ____________________________

    def test_health():
        res = client.get('/health')
>       assert res.status_code == 200
E       assert 500 == 200

test_api.py:8: in test_health
    assert res.status_code == 200
=========================== short test summary info ============================
FAILED test_api.py::test_health - assert 500 == 200
========================= 1 failed in 0.12s ==========================
"""

PASSING_OUTPUT = """============================= test session starts ==============================
collected 1 item

test_api.py::test_health PASSED                                           [100%]

============================== 1 passed in 0.10s ===============================
"""


@pytest.fixture
def task_id(tmp_path, monkeypatch):
    monkeypatch.setenv("WORKSPACE_ROOT", str(tmp_path))
    get_settings.cache_clear()
    yield "feedback-task"
    get_settings.cache_clear()


def test_parse_failure_report():
    report = tester_mod._parse_failure_report(
        {"exit_code": 1, "stdout": FAILING_OUTPUT, "stderr": ""}
    )
    assert report is not None
    assert report["failing_tests"] == ["test_api.py::test_health"]
    assert "test_api.py" in report["files_involved"]
    assert "assert 500 == 200" in report["fix_description"]
    assert "test_health" in report["traceback"]


def test_parse_failure_report_passed_run():
    assert tester_mod._parse_failure_report({"exit_code": 0, "stdout": PASSING_OUTPUT}) is None
    assert tester_mod._parse_failure_report(None) is None


@pytest.mark.asyncio
async def test_run_pytest_uses_terminal_tool(task_id):
    with patch(
        "app.agents.tester.run_command",
        new=AsyncMock(return_value=type("R", (), {"exit_code": 0, "stdout": PASSING_OUTPUT, "stderr": ""})()),
    ) as mock_run:
        result = await tester_mod._run_pytest_in_workspace(
            task_id,
            backend_files=[{"filename": "main.py", "code": "app = None\n"}],
            test_files=[{"filename": "test_api.py", "code": "def test_x():\n    assert True\n"}],
        )
    mock_run.assert_awaited_once()
    assert result["exit_code"] == 0
    assert "PASSED" in result["stdout"]
    ws = get_settings().workspace_root + "/" + task_id
    import pathlib

    assert (pathlib.Path(ws) / "main.py").exists()
    assert (pathlib.Path(ws) / "test_api.py").exists()


@pytest.mark.asyncio
async def test_tester_node_sets_bug_report(task_id):
    mock_json = {
        "framework": "pytest + FastAPI TestClient",
        "test_cases": [],
        "test_files": [{"filename": "test_api.py", "purpose": "health"}],
        "coverage_summary": [],
    }
    failure = {"exit_code": 1, "stdout": FAILING_OUTPUT, "stderr": ""}

    with (
        patch("app.agents.tester.ollama_client.generate_json", new=AsyncMock(return_value=mock_json)),
        patch(
            "app.agents.tester.ollama_client.generate_text",
            new=AsyncMock(return_value="def test_health():\n    assert False\n"),
        ),
        patch("app.agents.tester._run_pytest_in_workspace", new=AsyncMock(return_value=failure)),
    ):
        result = await tester_mod.tester_node(
            {
                "task_id": task_id,
                "user_prompt": "health API",
                "requirements": None,
                "backend_code": None,
                "human_feedback": None,
                "bug_report": None,
                "debug_attempts": 0,
                "error_logs": [],
                "is_complete": False,
            }
        )

    assert result["debug_attempts"] == 1
    assert result["bug_report"]["failing_tests"] == ["test_api.py::test_health"]
    assert result["execution_result"]["exit_code"] == 1
