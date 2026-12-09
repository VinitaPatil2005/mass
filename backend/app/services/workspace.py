"""Task-scoped workspace for agent file and command operations.

Every file write, edit, and command run in the MASS build loop is confined to
a per-task directory under ``WORKSPACE_ROOT``. All paths entering the tools
must be resolved through this module so absolute paths, ``..`` escapes, and
symlink escapes are rejected before anything touches the filesystem.
"""

import re
from pathlib import Path
from typing import Optional

from app.core.config import get_settings


_INVALID_SEGMENT = re.compile(r"(^|/)(\.\.|\.)(/|$)")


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
