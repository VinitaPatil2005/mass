"""Terminal tool for MASS agents: run_command with confinement and safety.

Execution model:
- commands run with cwd inside the task workspace (path confinement)
- a process group is created (``start_new_session``); timeout and abort kill
  the whole group (SIGTERM then SIGKILL)
- merged stdout+stderr, capped in memory, full output spilled to a log file
- environment is scrubbed of credentials before execution
"""

import asyncio
import os
import re
import sys
import time
from pathlib import Path
from typing import List, Optional

from app.core.config import get_settings
from app.services.workspace import append_tool_audit, get_workspace, workspace_root
from app.tools.schemas import ToolResult

MAX_OUTPUT_CHARS = 200_000

# Secrets scrubbed from the environment passed to commands (name substrings).
_SECRET_ENV_SUBSTRINGS = ("API_KEY", "TOKEN", "SECRET", "PASSWORD", "PASSWD", "CREDENTIAL")


def _scrub_env(env: dict) -> dict:
    return {k: v for k, v in env.items() if not any(s in k.upper() for s in _SECRET_ENV_SUBSTRINGS)}


def _build_env() -> dict:
    """Scrubbed environment with the current interpreter's bin dir on PATH.

    This lets commands like ``python`` and ``pytest`` resolve to the same
    virtualenv that runs the backend, whether or not it was activated.
    """
    env = _scrub_env(dict(os.environ))
    # Do not resolve symlinks here: a venv's python is a symlink to the base
    # interpreter, and resolving it would drop the venv from PATH.
    bin_dir = os.path.dirname(os.path.abspath(sys.executable))
    path_key = next((k for k in env if k.upper() == "PATH"), "PATH")
    parts = [p for p in env.get(path_key, "").split(os.pathsep) if p]
    if bin_dir not in parts:
        env[path_key] = os.pathsep.join([bin_dir, *parts])
    return env


def _first_token(command: str) -> str:
    # Strip leading assignments (FOO=bar cmd), then take the first word.
    rest = re.sub(r"^\s*(?:[A-Za-z_][A-Za-z0-9_]*=[^\s]*\s+)*", "", command)
    return re.split(r"\s+", rest.strip(), maxsplit=1)[0] if rest.strip() else ""


def _allowed_commands() -> List[str]:
    """Explicit allowlist from config, or a conservative default."""
    raw = get_settings().allowed_commands.strip()
    if raw:
        return [c.strip() for c in raw.split(",") if c.strip()]
    return ["python", "python3", "pytest", "pip", "pip3", "ruff", "bandit", "ls", "cat", "grep", "find", "echo"]


def _is_allowed(command: str) -> bool:
    token = _first_token(command)
    if not token:
        return False
    base = os.path.basename(token)
    return base in _allowed_commands()


def _workspace_log_dir(task_id: str) -> Path:
    d = get_workspace(task_id) / "_logs"
    d.mkdir(parents=True, exist_ok=True)
    return d


async def run_command(
    task_id: str,
    command: str,
    timeout: Optional[int] = None,
    cwd: str = "",
    agent: str = "system",
) -> ToolResult:
    """Run a confined shell command and record it in the workspace audit trail."""
    result = await _execute_command(task_id, command, timeout=timeout, cwd=cwd)
    append_tool_audit(
        task_id,
        {
            "agent": agent,
            "tool": "run_command",
            "args": {"command": command[:500]},
            "ok": result.ok,
            "exit_code": result.exit_code,
            "duration_ms": result.duration_ms,
        },
    )
    return result


async def _execute_command(
    task_id: str, command: str, timeout: Optional[int] = None, cwd: str = ""
) -> ToolResult:
    started = time.perf_counter()
    if not command.strip():
        return ToolResult(tool="run_command", ok=False, error="empty command")
    if not _is_allowed(command):
        return ToolResult(
            tool="run_command",
            ok=False,
            error=f"command not in allowlist: {_first_token(command)!r}",
        )

    try:
        ws = get_workspace(task_id) if cwd in ("", ".") else Path(cwd).resolve()
        ws_relative = ws.relative_to(workspace_root())
    except Exception as e:
        return ToolResult(tool="run_command", ok=False, error=f"cwd outside workspace: {e}")

    env = _build_env()
    timeout_s = timeout if timeout is not None else get_settings().command_timeout
    log_file = _workspace_log_dir(task_id) / f"cmd-{int(started)}.log"

    try:
        proc = await asyncio.create_subprocess_shell(
            command,
            cwd=str(ws),
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            start_new_session=True,  # own process group so we can kill the tree
        )
    except OSError as e:
        return ToolResult(tool="run_command", ok=False, error=f"spawn failed: {e}")

    out_parts: List[str] = []
    out_len = 0
    full_log = log_file.open("w", encoding="utf-8")

    async def _drain(stream) -> None:
        nonlocal out_len
        while True:
            chunk = await stream.read(65536)
            if not chunk:
                break
            text = chunk.decode("utf-8", errors="replace")
            full_log.write(text)
            if out_len < MAX_OUTPUT_CHARS:
                take = MAX_OUTPUT_CHARS - out_len
                out_parts.append(text[:take])
                out_len += min(len(text), take)

    # Drain stdout/stderr concurrently with waiting: a full pipe would deadlock
    # the child if we waited first (child blocks writing, never exits).
    drain_tasks = [
        asyncio.ensure_future(_drain(proc.stdout)),
        asyncio.ensure_future(_drain(proc.stderr)),
    ]

    def _cancel_drains():
        for t in drain_tasks:
            t.cancel()

    def _kill_group(sig: int):
        try:
            os.killpg(os.getpgid(proc.pid), sig)
        except Exception:
            pass

    try:
        exit_code = await asyncio.wait_for(proc.wait(), timeout=timeout_s)
    except asyncio.TimeoutError:
        _kill_group(15)  # SIGTERM to the whole group
        try:
            await asyncio.wait_for(proc.wait(), timeout=5)
        except Exception:
            _kill_group(9)  # SIGKILL fallback
        _cancel_drains()
        full_log.close()
        return ToolResult(
            tool="run_command",
            ok=False,
            exit_code=-1,
            stderr=f"command timed out after {timeout_s}s",
            stdout="".join(out_parts),
            duration_ms=int((time.perf_counter() - started) * 1000),
        )

    await asyncio.gather(*drain_tasks, return_exceptions=True)
    full_log.close()

    stdout = "".join(out_parts)
    truncated = out_len >= MAX_OUTPUT_CHARS
    return ToolResult(
        tool="run_command",
        ok=exit_code == 0,
        exit_code=exit_code,
        stdout=stdout,
        stderr="",
        truncated=truncated,
        full_output_path=str(log_file) if truncated else None,
        duration_ms=int((time.perf_counter() - started) * 1000),
    )
