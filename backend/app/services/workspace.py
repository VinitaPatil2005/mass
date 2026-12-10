"""Task-scoped workspace for agent file and command operations.

Every file write, edit, and command run in the MASS build loop is confined to
a per-task directory under ``WORKSPACE_ROOT``. All paths entering the tools
must be resolved through this module so absolute paths, ``..`` escapes, and
symlink escapes are rejected before anything touches the filesystem.
"""

import asyncio
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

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


# ---------------------------------------------------------------------------
# Workspace index (powers the dashboard project list)
# ---------------------------------------------------------------------------

# Internal directories that are not part of the generated project itself.
_NON_PROJECT_DIRS = {
    ".git",
    ".home",
    ".tmp",
    "_audit",
    "_logs",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "node_modules",
    ".venv",
    "venv",
}


def _meta_path(task_id: str) -> Path:
    if not task_id or not re.match(r"^[A-Za-z0-9._-]+$", task_id):
        raise WorkspaceError(f"invalid task_id: {task_id!r}")
    return workspace_root() / f"{task_id}.meta.json"


def read_workspace_meta(task_id: str) -> Dict[str, Any]:
    try:
        return json.loads(_meta_path(task_id).read_text(encoding="utf-8"))
    except (WorkspaceError, OSError, json.JSONDecodeError):
        return {}


def update_workspace_meta(task_id: str, **fields: Any) -> None:
    """Merge ``fields`` into the sidecar metadata file; never raises."""
    try:
        meta = read_workspace_meta(task_id)
        meta.update(fields)
        meta["task_id"] = task_id
        meta["updated_at"] = datetime.now(timezone.utc).isoformat()
        _meta_path(task_id).write_text(json.dumps(meta, indent=2), encoding="utf-8")
    except (WorkspaceError, OSError):
        pass


def _scan_workspace(ws: Path) -> Dict[str, Any]:
    file_count = 0
    size_bytes = 0
    newest = 0.0
    for dirpath, dirnames, filenames in os.walk(ws):
        dirnames[:] = [d for d in dirnames if d not in _NON_PROJECT_DIRS]
        for name in filenames:
            path = Path(dirpath) / name
            try:
                stat = path.stat()
            except OSError:
                continue
            file_count += 1
            size_bytes += stat.st_size
            newest = max(newest, stat.st_mtime)
    return {"file_count": file_count, "size_bytes": size_bytes, "newest_mtime": newest}


def _latest_commit_subject(ws: Path) -> Optional[str]:
    """Latest commit message, only when the workspace has its own git repo."""
    if not (ws / ".git").exists():
        return None
    try:
        proc = subprocess.run(
            ["git", "-C", str(ws), "log", "-1", "--format=%s"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return proc.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def _project_title(meta: Dict[str, Any], ws: Path) -> str:
    prompt = str(meta.get("prompt") or "").strip().splitlines()
    if prompt:
        title = " ".join(prompt[0].split())
        return title[:80] + ("…" if len(title) > 80 else "")
    return _latest_commit_subject(ws) or ws.name


def list_workspaces() -> List[Dict[str, Any]]:
    """Every workspace on disk, newest first, with stats for the dashboard."""
    root = workspace_root()
    if not root.exists():
        return []
    items: List[Dict[str, Any]] = []
    for entry in root.iterdir():
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        task_id = entry.name
        if not re.match(r"^[A-Za-z0-9._-]+$", task_id):
            continue
        meta = read_workspace_meta(task_id)
        stats = _scan_workspace(entry)
        try:
            created = entry.stat().st_ctime
        except OSError:
            created = 0.0
        updated = max(stats["newest_mtime"], entry.stat().st_mtime, created)
        items.append(
            {
                "task_id": task_id,
                "title": _project_title(meta, entry),
                "prompt": meta.get("prompt"),
                "status": meta.get("status") or "idle",
                "file_count": stats["file_count"],
                "size_bytes": stats["size_bytes"],
                "created_at": datetime.fromtimestamp(created, timezone.utc).isoformat(),
                "updated_at": datetime.fromtimestamp(updated, timezone.utc).isoformat(),
            }
        )
    items.sort(key=lambda item: item["updated_at"], reverse=True)
    return items
