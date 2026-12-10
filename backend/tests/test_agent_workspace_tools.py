from unittest.mock import AsyncMock, patch

import pytest

from app.agents import database_designer, documentation, security_auditor, uiux_designer
from app.core.config import get_settings
from app.services.workspace import get_workspace


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("WORKSPACE_ROOT", str(tmp_path))
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


def _state(task_id):
    return {
        "task_id": task_id,
        "user_prompt": "build a task app",
        "requirements": None,
        "database_schema": None,
        "ui_ux_spec": None,
        "backend_code": None,
        "security_report": None,
        "human_feedback": None,
        "debug_attempts": 0,
        "error_logs": [],
        "is_complete": False,
    }


@pytest.mark.asyncio
async def test_uiux_writes_frontend_files(workspace):
    mock_json = {
        "design_system": {},
        "screens": [{"name": "Home", "route": "/"}],
        "frontend_files": [
            {"filename": "src/App.tsx", "description": "app", "code": "```tsx\nexport default function App() { return null }\n```"}
        ],
    }
    with patch("app.agents.uiux_designer.ollama_client.generate_json", new=AsyncMock(return_value=mock_json)):
        result = await uiux_designer.uiux_designer_node(_state("uiux-task"))

    written = workspace / "uiux-task" / "src/App.tsx"
    assert written.exists()
    assert "```" not in written.read_text()
    assert result["generated_files"][0]["path"] == "src/App.tsx"


@pytest.mark.asyncio
async def test_database_writes_schema_artifacts(workspace):
    mock_json = {
        "database_type": "postgresql",
        "tables": [{"name": "users", "columns": []}],
        "relationships": [],
        "sql_ddl": "CREATE TABLE users (id UUID PRIMARY KEY);",
        "design_notes": [],
    }
    with patch("app.agents.database_designer.ollama_client.generate_json", new=AsyncMock(return_value=mock_json)):
        result = await database_designer.database_designer_node(_state("db-task"))

    ws = workspace / "db-task"
    assert (ws / "database/schema.sql").read_text().startswith("CREATE TABLE users")
    assert '"users"' in (ws / "database/schema.json").read_text()
    assert {g["path"] for g in result["generated_files"]} == {"database/schema.sql", "database/schema.json"}


@pytest.mark.asyncio
async def test_documentation_writes_markdown(workspace):
    mock_json = {
        "project_title": "Task App",
        "summary": "s",
        "doc_files": [{"filename": "README.md", "purpose": "overview"}],
        "deployment_notes": [],
    }
    with (
        patch("app.agents.documentation.ollama_client.generate_json", new=AsyncMock(return_value=mock_json)),
        patch("app.agents.documentation.ollama_client.generate_text", new=AsyncMock(return_value="# Task App\n")),
    ):
        result = await documentation.documentation_node(_state("doc-task"))

    assert (workspace / "doc-task" / "README.md").read_text() == "# Task App\n"
    assert result["is_complete"] is True
    assert result["generated_files"][0]["path"] == "README.md"


@pytest.mark.asyncio
async def test_security_runs_static_analysis(workspace):
    ws = get_workspace("sec-task")
    (ws / "main.py").write_text("import os\n")
    from app.tools.schemas import ToolResult

    mock_json = {"overall_risk_level": "LOW", "security_score": 90, "vulnerabilities": []}
    fake_result = ToolResult(
        tool="run_command",
        ok=True,
        exit_code=0,
        stdout="main.py:1: F401 unused import",
    )

    with (
        patch("app.agents.security_auditor.run_command", new=AsyncMock(return_value=fake_result)) as mock_run,
        patch("app.agents.security_auditor.ollama_client.generate_json", new=AsyncMock(return_value=mock_json)) as mock_llm,
    ):
        result = await security_auditor.security_auditor_node(_state("sec-task"))

    assert mock_run.await_count == 2
    assert len(result["tool_results"]) == 2
    prompt_used = mock_llm.await_args.kwargs["prompt"]
    assert "F401 unused import" in prompt_used
    assert result["security_report"]["security_score"] == 90


@pytest.mark.asyncio
async def test_security_skips_analysis_without_python_files(workspace):
    get_workspace("sec-empty")
    mock_json = {"overall_risk_level": "LOW", "security_score": 80, "vulnerabilities": []}
    with (
        patch("app.agents.security_auditor.run_command", new=AsyncMock()) as mock_run,
        patch("app.agents.security_auditor.ollama_client.generate_json", new=AsyncMock(return_value=mock_json)),
    ):
        result = await security_auditor.security_auditor_node(_state("sec-empty"))

    mock_run.assert_not_awaited()
    assert result["tool_results"] == []
