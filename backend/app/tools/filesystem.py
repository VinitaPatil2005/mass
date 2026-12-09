"""Filesystem tools for MASS agents: read, write, edit, list, grep.

Every operation is confined to the task workspace via ``services.workspace``.
"""

import difflib
import os
import re
from pathlib import Path
from typing import List, Optional

from app.services.workspace import WorkspaceError, resolve_path
from app.tools.schemas import ToolResult


MAX_READ_BYTES = 512 * 1024  # 512 KB cap per file read
MAX_EDIT_BYTES = 512 * 1024


def read_file(task_id: str, path: str) -> ToolResult:
    try:
        target = resolve_path(task_id, path, must_exist=True)
        if target.is_dir():
            return ToolResult(tool="read_file", ok=False, error="path is a directory")
        if target.stat().st_size > MAX_READ_BYTES:
            return ToolResult(
                tool="read_file",
                ok=False,
                error=f"file exceeds {MAX_READ_BYTES} byte read cap",
            )
        content = target.read_text(encoding="utf-8", errors="replace")
        truncated = len(content) > 200_000
        return ToolResult(
            tool="read_file",
            stdout=content[:200_000],
            truncated=truncated,
            warning="output truncated to 200k chars" if truncated else None,
        )
    except (WorkspaceError, OSError) as e:
        return ToolResult(tool="read_file", ok=False, error=str(e))


def write_file(task_id: str, path: str, content: str, overwrite: bool = False) -> ToolResult:
    try:
        target = resolve_path(task_id, path)
        if target.exists() and not overwrite:
            return ToolResult(
                tool="write_file", ok=False, error="file exists; pass overwrite=true to replace"
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return ToolResult(tool="write_file", stdout=f"wrote {path} ({len(content)} chars)")
    except (WorkspaceError, OSError) as e:
        return ToolResult(tool="write_file", ok=False, error=str(e))


def edit_file(task_id: str, path: str, old: str, new: str) -> ToolResult:
    try:
        target = resolve_path(task_id, path, must_exist=True)
        if target.is_dir():
            return ToolResult(tool="edit_file", ok=False, error="path is a directory")
        if target.stat().st_size > MAX_EDIT_BYTES:
            return ToolResult(tool="edit_file", ok=False, error="file too large to edit")
        original = target.read_text(encoding="utf-8")
        if original.count(old) == 0:
            return ToolResult(
                tool="edit_file",
                ok=False,
                error="old text not found (exact match required)",
            )
        if original.count(old) > 1:
            return ToolResult(
                tool="edit_file",
                ok=False,
                error="old text matches multiple locations; include more context",
            )
        updated = original.replace(old, new)
        target.write_text(updated, encoding="utf-8")
        diff = "\n".join(
            difflib.unified_diff(
                original.splitlines(), updated.splitlines(), fromfile=path, tofile=path, lineterm=""
            )
        )
        return ToolResult(tool="edit_file", stdout=f"edited {path}", diff=diff)
    except (WorkspaceError, OSError) as e:
        return ToolResult(tool="edit_file", ok=False, error=str(e))


def list_files(task_id: str, path: str = "", recursive: bool = True) -> ToolResult:
    try:
        target = resolve_path(task_id, path or ".", must_exist=True)
        if not target.is_dir():
            return ToolResult(tool="list_files", ok=False, error="path is not a directory")
        entries: List[str] = []
        if recursive:
            for p in sorted(target.rglob("*")):
                if p.is_file():
                    entries.append(p.relative_to(target).as_posix())
        else:
            for p in sorted(target.iterdir()):
                entries.append(p.name + ("/" if p.is_dir() else ""))
        return ToolResult(tool="list_files", entries=entries)
    except (WorkspaceError, OSError) as e:
        return ToolResult(tool="list_files", ok=False, error=str(e))


def grep_files(task_id: str, pattern: str, include: Optional[str] = None, path: str = "") -> ToolResult:
    try:
        target = resolve_path(task_id, path or ".", must_exist=True)
        regex = re.compile(pattern)
        include_re = re.compile(include) if include else None
        matches: List[str] = []
        for p in sorted(target.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(target).as_posix()
            if include_re and not include_re.search(rel):
                continue
            try:
                for lineno, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                    if regex.search(line):
                        matches.append(f"{rel}:{lineno}: {line.rstrip()[:300]}")
                        if len(matches) >= 200:
                            return ToolResult(
                                tool="grep_files",
                                entries=matches,
                                truncated=True,
                                warning="matched 200 lines; refine the pattern",
                            )
            except OSError:
                continue
        return ToolResult(tool="grep_files", entries=matches)
    except (WorkspaceError, OSError) as e:
        return ToolResult(tool="grep_files", ok=False, error=str(e))
