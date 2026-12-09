"""Execution layer for agent tools: capability enforcement + dispatch + audit."""

import time
from typing import Any, Dict

from app.services.workspace import append_tool_audit
from app.tools.filesystem import edit_file, grep_files, list_files, read_file, write_file
from app.tools.registry import can_use_tool
from app.tools.schemas import ToolCall, ToolResult
from app.tools.terminal import run_command


def _summarize_args(args: Dict[str, Any]) -> Dict[str, Any]:
    summary: Dict[str, Any] = {}
    for key, value in args.items():
        text = str(value)
        summary[key] = text[:300] + ("…" if len(text) > 300 else "")
    return summary


async def execute_tool(call: ToolCall) -> ToolResult:
    """Execute a single tool call if the agent is allowed to use it."""
    if not can_use_tool(call.agent, call.tool):
        return ToolResult(
            tool=call.tool,
            ok=False,
            error=f"agent {call.agent!r} is not allowed to use tool {call.tool!r}",
        )

    task_id = call.task_id
    args: Dict[str, Any] = call.args
    started = time.perf_counter()
    result: ToolResult
    try:
        if call.tool == "read_file":
            result = read_file(task_id, str(args.get("path", "")))
        elif call.tool == "write_file":
            result = write_file(
                task_id,
                str(args.get("path", "")),
                str(args.get("content", "")),
                overwrite=bool(args.get("overwrite", False)),
            )
        elif call.tool == "edit_file":
            result = edit_file(
                task_id, str(args.get("path", "")), str(args.get("old", "")), str(args.get("new", ""))
            )
        elif call.tool == "list_files":
            result = list_files(task_id, str(args.get("path", "")), recursive=bool(args.get("recursive", True)))
        elif call.tool == "grep_files":
            result = grep_files(
                task_id,
                str(args.get("pattern", "")),
                include=args.get("include"),
                path=str(args.get("path", "")),
            )
        elif call.tool == "run_command":
            # run_command records its own audit entry (it knows the command).
            result = await run_command(
                task_id,
                str(args.get("command", "")),
                timeout=args.get("timeout"),
                cwd=str(args.get("cwd", "")),
                agent=call.agent,
            )
            result.duration_ms = int((time.perf_counter() - started) * 1000)
            return result
        else:
            result = ToolResult(tool=call.tool, ok=False, error=f"unknown tool {call.tool!r}")
    except Exception as e:  # never let a tool crash the agent node
        result = ToolResult(tool=call.tool, ok=False, error=f"unexpected tool error: {e}")

    result.duration_ms = int((time.perf_counter() - started) * 1000)
    append_tool_audit(
        task_id,
        {
            "agent": call.agent,
            "tool": call.tool,
            "args": _summarize_args(args),
            "ok": result.ok,
            "exit_code": result.exit_code,
            "duration_ms": result.duration_ms,
        },
    )
    return result


def tool_result_summary(result: ToolResult) -> Dict[str, Any]:
    return result.summary()
