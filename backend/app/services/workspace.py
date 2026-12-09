"""Task-scoped workspace for agent file and command operations.

Every file write, edit, and command run in the MASS build loop is confined to
a per-task directory under ``WORKSPACE_ROOT``. All paths entering the tools
must be resolved through this module so absolute paths, ``..`` escapes, and
symlink escapes are rejected before anything touches the filesystem.
"""

import asyncio
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from app.core.config import get_settings


_INVALID_SEGMENT = re.compile(r"(^|/)(\.\.|\.)(/|$)")

_WORKSPACE_GITIGNORE = """\
_logs/
_audit/
.home/
.tmp/
__pycache__/
.pytest_cache/
*.pyc
"""

# Commits in this workspace always belong to the project owner account.
_GIT_IDENTITY = [
    "-c",
    "user.name=VinitaPatil2005",
    "-c",
    "user.email=147422005+VinitaPatil2005@users.noreply.github.com",
]


class WorkspaceError(ValueError):
    """Raised when a path is not inside the task workspace."""


def workspace_root() -> Path:
    root = Path(get_settings().workspace_root).expanduser()
    return root.resolve()


def get_workspace(task_id: str) -> Path:
    """Return the (created) workspace directory for a task."""
    if not task_id or not re.match(r"^[A-Za-z0-9._-]+$", task_id):
        raise WorkspaceError(f"invalid task_id: {task_id!r}")
    root = workspace_root()
    ws = (root / task_id).resolve()
    try:
        ws.relative_to(root)
    except ValueError:
        raise WorkspaceError(f"workspace escapes root: {ws}")
    ws.mkdir(parents=True, exist_ok=True)
    return ws


def resolve_path(task_id: str, rel_path: str, must_exist: bool = False) -> Path:
    """Resolve a relative path inside the task workspace.

    Rejects absolute paths, empty paths, and any ``..``/``.`` traversal.
    Returns the real path; raises WorkspaceError if it escapes the workspace
    or (when must_exist) does not exist.
    """
    if not rel_path or rel_path.startswith(("/", "\\")):
        raise WorkspaceError(f"absolute or empty path rejected: {rel_path!r}")
    if rel_path in (".", "./"):
        return get_workspace(task_id)
    if _INVALID_SEGMENT.search(rel_path.replace("\\", "/")):
        raise WorkspaceError(f"path traversal rejected: {rel_path!r}")

    ws = get_workspace(task_id)
    candidate = (ws / rel_path).resolve()
    try:
        candidate.relative_to(ws)
    except ValueError:
        raise WorkspaceError(f"path escapes workspace: {rel_path!r}")

    if must_exist and not candidate.exists():
        raise WorkspaceError(f"path does not exist: {rel_path!r}")
    return candidate


def workspace_relative(workspace: Path, path: Path) -> Optional[str]:
    """Relative path of ``path`` inside ``workspace``, or None if outside."""
    try:
        return path.resolve().relative_to(workspace.resolve()).as_posix()
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Audit trail
# ---------------------------------------------------------------------------


def append_tool_audit(task_id: str, entry: Dict[str, Any]) -> None:
    """Append one tool invocation to ``<workspace>/_audit/tool_calls.jsonl``.

    Auditing must never break an agent run, so failures are swallowed.
    """
    try:
        audit_dir = get_workspace(task_id) / "_audit"
        audit_dir.mkdir(parents=True, exist_ok=True)
        record = {"ts": datetime.now(timezone.utc).isoformat(), **entry}
        with (audit_dir / "tool_calls.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, default=str) + "\n")
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Per-task git versioning
# ---------------------------------------------------------------------------


async def _git(ws: Path, *args: str) -> tuple[int, str, str]:
    proc = await asyncio.create_subprocess_exec(
        "git",
        *args,
        cwd=str(ws),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    out, err = await proc.communicate()
    return proc.returncode, out.decode(errors="replace"), err.decode(errors="replace")


async def ensure_workspace_repo(task_id: str) -> Path:
    """Initializes the task workspace as its own git repo (idempotent)."""
    ws = get_workspace(task_id)
    gitignore = ws / ".gitignore"
    if not gitignore.exists():
        gitignore.write_text(_WORKSPACE_GITIGNORE, encoding="utf-8")
    if not (ws / ".git").exists():
        code, _, err = await _git(ws, "init", "-q")
        if code != 0:
            raise WorkspaceError(f"git init failed: {err[:300]}")
    return ws


async def commit_workspace(task_id: str, message: str) -> Optional[str]:
    """Commits the current workspace snapshot; returns the short hash or None."""
    try:
        ws = await ensure_workspace_repo(task_id)
        await _git(ws, "add", "-A")
        code, _, _ = await _git(ws, *_GIT_IDENTITY, "commit", "-q", "-m", message)
        if code != 0:
            return None  # nothing staged (or git refused); not an error for the agent
        _, out, _ = await _git(ws, "rev-parse", "--short", "HEAD")
        return out.strip() or None
    except Exception:
        return None


def commit_entry(commit_hash: str) -> Dict[str, Any]:
    """Tool-log entry describing a workspace commit."""
    return {
        "tool": "git_commit",
        "ok": True,
        "exit_code": 0,
        "entries": [commit_hash],
        "error": None,
    }
