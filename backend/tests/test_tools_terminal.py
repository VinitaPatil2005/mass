import os

import pytest

from app.tools.terminal import MAX_OUTPUT_CHARS, run_command


@pytest.fixture
def task_id(tmp_path, monkeypatch):
    monkeypatch.setenv("WORKSPACE_ROOT", str(tmp_path))
    from app.core.config import get_settings
    get_settings.cache_clear()
    yield "t1"
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_run_command_echo(task_id):
    r = await run_command(task_id, "echo hello")
    assert r.ok and r.exit_code == 0
    assert "hello" in r.stdout


@pytest.mark.asyncio
async def test_run_command_failure_exit_code(task_id):
    r = await run_command(task_id, "python -c 'import sys; sys.exit(3)'")
    assert not r.ok and r.exit_code == 3


@pytest.mark.asyncio
async def test_run_command_not_allowed(task_id):
    r = await run_command(task_id, "rm -rf /tmp/x")
    assert not r.ok and "allowlist" in r.error


@pytest.mark.asyncio
async def test_run_command_timeout_kills_group(task_id):
    r = await run_command(task_id, "python -c 'import time; time.sleep(60)'", timeout=1)
    assert not r.ok and r.exit_code == -1
    assert "timed out" in r.stderr


@pytest.mark.asyncio
async def test_run_command_truncation(task_id):
    r = await run_command(task_id, f"python -c 'print(\"x\" * {MAX_OUTPUT_CHARS + 10000})'")
    assert r.truncated
    assert len(r.stdout) <= MAX_OUTPUT_CHARS
    assert r.full_output_path


@pytest.mark.asyncio
async def test_run_command_scrubs_env(task_id):
    os.environ["TEST_SECRET_TOKEN"] = "hunter2"
    r = await run_command(
        task_id,
        "python -c 'import os; print(os.environ.get(\"TEST_SECRET_TOKEN\", \"missing\"))'",
    )
    assert "hunter2" not in r.stdout
    assert "missing" in r.stdout
