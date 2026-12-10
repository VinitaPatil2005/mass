import json
import subprocess

import pytest

from app.core.config import get_settings
from app.services.tool_executor import execute_tool
from app.services.workspace import commit_workspace
from app.tools.filesystem import write_file
from app.tools.schemas import ToolCall
from app.tools.terminal import run_command


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("WORKSPACE_ROOT", str(tmp_path))
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


def _git(ws, *args):
    return subprocess.run(
        ["git", *args], cwd=str(ws), capture_output=True, text=True
    ).stdout


@pytest.mark.asyncio
async def test_commit_workspace_versions_each_batch(workspace):
    write_file("git-task", "a.py", "x = 1\n")
    h1 = await commit_workspace("git-task", "first batch")
    assert h1

    write_file("git-task", "b.py", "y = 2\n")
    h2 = await commit_workspace("git-task", "second batch")
    assert h2 and h2 != h1

    assert await commit_workspace("git-task", "nothing changed") is None

    ws = workspace / "git-task"
    log = _git(ws, "log", "--oneline")
    assert "second batch" in log and "first batch" in log
    assert _git(ws, "status", "--short").strip() == ""


@pytest.mark.asyncio
async def test_commit_uses_project_owner_identity(workspace):
    write_file("identity-task", "a.py", "x = 1\n")
    await commit_workspace("identity-task", "batch")
    author = _git(workspace / "identity-task", "log", "-1", "--format=%an <%ae>").strip()
    assert author == "VinitaPatil2005 <147422005+VinitaPatil2005@users.noreply.github.com>"


@pytest.mark.asyncio
async def test_execute_tool_writes_audit_entry(workspace):
    result = await execute_tool(
        ToolCall(
            agent="backend_developer",
            tool="write_file",
            task_id="audit-task",
            args={"path": "main.py", "content": "x = 1\n"},
        )
    )
    assert result.ok

    audit = workspace / "audit-task" / "_audit" / "tool_calls.jsonl"
    records = [json.loads(line) for line in audit.read_text().splitlines()]
    assert len(records) == 1
    assert records[0]["agent"] == "backend_developer"
    assert records[0]["tool"] == "write_file"
    assert records[0]["ok"] is True
    assert "ts" in records[0]


@pytest.mark.asyncio
async def test_capability_denial_blocks_write(workspace):
    from app.tools.registry import can_use_tool

    assert not can_use_tool("security_auditor", "write_file")
    result = await execute_tool(
        ToolCall(
            agent="security_auditor",
            tool="write_file",
            task_id="policy-task",
            args={"path": "hack.py", "content": "x = 1\n"},
        )
    )
    assert not result.ok and "not allowed" in result.error
    assert not (workspace / "policy-task" / "hack.py").exists()


@pytest.mark.asyncio
async def test_run_command_writes_audit_entry(workspace):
    result = await run_command("cmd-task", "echo hi", agent="tester")
    assert result.ok

    audit = workspace / "cmd-task" / "_audit" / "tool_calls.jsonl"
    records = [json.loads(line) for line in audit.read_text().splitlines()]
    assert records[-1]["tool"] == "run_command"
    assert records[-1]["agent"] == "tester"
    assert records[-1]["exit_code"] == 0
