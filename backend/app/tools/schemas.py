"""Shared schemas for agent workspace tools."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ToolCall(BaseModel):
    """A tool invocation recorded in agent state and the audit trail."""

    agent: str
    tool: str
    args: Dict[str, Any] = Field(default_factory=dict)
    task_id: str = ""


class ToolResult(BaseModel):
    """Structured outcome of a tool invocation."""

    tool: str
    ok: bool = True
    error: Optional[str] = None
    exit_code: Optional[int] = None
    stdout: str = ""
    stderr: str = ""
    truncated: bool = False
    full_output_path: Optional[str] = None
    duration_ms: int = 0
    entries: List[str] = Field(default_factory=list)
    diff: Optional[str] = None
    warning: Optional[str] = None

    def summary(self) -> Dict[str, Any]:
        """Compact dict for LLM prompts and state logs."""
        return {
            "tool": self.tool,
            "ok": self.ok,
            "exit_code": self.exit_code,
            "truncated": self.truncated,
            "entries": self.entries[:50],
            "diff": self.diff,
            "warning": self.warning,
            "error": self.error,
        }
