import json
from unittest.mock import AsyncMock, patch

import pytest

from app.agents.backend_developer import _build_prompt, backend_developer_node
from app.core.config import get_settings


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("WORKSPACE_ROOT", str(tmp_path))
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


def _state(task_id="dev-task-1"):
    return {
        "task_id": task_id,
        "user_prompt": "Build a task API with auth",
        "requirements": {"features": [{"name": "auth"}, {"name": "tasks"}]},
        "database_schema": {"tables": [{"name": "users", "columns": [{"name": "id", "type": "UUID"}]}]},
        "human_feedback": None,
        "bug_report": None,
        "debug_attempts": 0,
        "error_logs": [],
        "is_complete": False,
    }


@pytest.mark.asyncio
async def test_materializes_tree_and_compiles(workspace):
    mock_json = {
        "framework": "FastAPI",
        "endpoints": [{"method": "GET", "path": "/health", "description": "health"}],
        "folder_tree": ["app/", "app/main.py", "app/models.py"],
        "files": [
            {"path": "app/main.py", "purpose": "entry"},
            {"path": "app/models.py", "purpose": "models"},
        ],
    }
    good_code = "from fastapi import FastAPI\n\napp = FastAPI()\n"

    with (
        patch("app.agents.backend_developer.ollama_client.generate_json", new=AsyncMock(return_value=mock_json)),
        patch("app.agents.backend_developer.ollama_client.generate_text", new=AsyncMock(return_value=good_code)),
    ):
        result = await backend_developer_node(_state())

    ws = workspace / "dev-task-1"
    assert (ws / "app/main.py").read_text().rstrip("\n") == good_code.rstrip("\n")
    assert (ws / "app/models.py").exists()
    assert result["workspace_path"] == str(ws)
    assert {g["path"] for g in result["generated_files"]} == {"app/main.py", "app/models.py"}
    assert not result.get("error_logs")
    assert any(t["tool"] == "run_command" and t["ok"] for t in result["tool_results"])


@pytest.mark.asyncio
async def test_syntax_error_reported(workspace):
    mock_json = {"framework": "FastAPI", "files": [{"path": "broken.py", "purpose": "bad"}]}

    with (
        patch("app.agents.backend_developer.ollama_client.generate_json", new=AsyncMock(return_value=mock_json)),
        patch(
            "app.agents.backend_developer.ollama_client.generate_text",
            new=AsyncMock(return_value="def broken(:\n    pass\n"),
        ),
    ):
        result = await backend_developer_node(_state("dev-task-2"))

    assert (workspace / "dev-task-2" / "broken.py").exists()
    assert result.get("error_logs")
    assert any("syntax check failed" in e for e in result["error_logs"])


@pytest.mark.asyncio
async def test_path_traversal_rejected(workspace):
    mock_json = {"framework": "FastAPI", "files": [{"path": "../evil.py", "purpose": "escape"}]}

    with (
        patch("app.agents.backend_developer.ollama_client.generate_json", new=AsyncMock(return_value=mock_json)),
        patch("app.agents.backend_developer.ollama_client.generate_text", new=AsyncMock(return_value="x = 1\n")),
    ):
        result = await backend_developer_node(_state("dev-task-3"))

    assert not (workspace.parent / "evil.py").exists()
    assert any("failed to write" in e for e in result.get("error_logs", []))


def test_prompt_includes_bug_report():
    prompt = _build_prompt(
        {
            "task_id": "t",
            "user_prompt": "build api",
            "requirements": None,
            "ui_ux_spec": None,
            "database_schema": None,
            "human_feedback": None,
            "bug_report": {
                "failing_tests": ["test_api.py::test_health"],
                "files_involved": ["main.py"],
                "fix_description": "assert 500 == 200",
            },
        }
    )
    assert "TEST FAILURE REPORT" in prompt
    assert "test_api.py::test_health" in prompt
    assert "assert 500 == 200" in prompt


@pytest.mark.asyncio
async def test_legacy_filename_field_supported(workspace):
    mock_json = {"framework": "FastAPI", "files": [{"filename": "main.py", "purpose": "legacy"}]}

    with (
        patch("app.agents.backend_developer.ollama_client.generate_json", new=AsyncMock(return_value=mock_json)),
        patch("app.agents.backend_developer.ollama_client.generate_text", new=AsyncMock(return_value="x = 1\n")),
    ):
        result = await backend_developer_node(_state("dev-task-4"))

    assert (workspace / "dev-task-4" / "main.py").exists()
    assert result["generated_files"][0]["path"] == "main.py"
