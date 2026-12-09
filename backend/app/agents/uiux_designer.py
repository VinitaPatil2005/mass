import json
import logging
import re
import time
from typing import Any, Dict, List, Optional
from langchain_core.runnables import RunnableConfig
from langgraph.config import get_stream_writer
from pydantic import BaseModel, Field, ValidationError

from app.core.ollama_client import ollama_client
from app.graph.state import AgentState
from app.services.tool_executor import execute_tool, tool_result_summary
from app.services.workspace import commit_entry, commit_workspace, get_workspace
from app.tools.schemas import ToolCall

logger = logging.getLogger(__name__)

AGENT_NAME = "uiux_designer"


class DesignSystemSpec(BaseModel):
    theme: str = "Modern Light"
    primary_color: str = "indigo-600"
    accent_color: str = "emerald-600"
    typography: str = "Inter, sans-serif"
    layout_pattern: str = "Sidebar + Top Header + Responsive Grid"


class ScreenSpec(BaseModel):
    name: str
    route: str = "/"
    purpose: str = ""
    key_components: List[str] = Field(default_factory=list)


class FrontendFileSpec(BaseModel):
    filename: str
    description: str = ""
    code: str


class UIUXOutput(BaseModel):
    design_system: DesignSystemSpec = Field(default_factory=DesignSystemSpec)
    screens: List[ScreenSpec] = Field(default_factory=list)
    frontend_files: List[FrontendFileSpec] = Field(default_factory=list)


UIUX_DESIGNER_SYSTEM_PROMPT = """You are a Principal UI/UX Architect and Senior React + Tailwind CSS Frontend Engineer.
Design a complete, cohesive user interface and write full, production-ready React TypeScript (.tsx) files based on the project requirements.

Strict Code Quality Rules:
- Generate 3 to 4 complete, self-contained .tsx files inside "frontend_files" (for example: "src/App.tsx", "src/components/Sidebar.tsx", "src/pages/DashboardPage.tsx", and a core feature/form page).
- Write FULL, working React + Tailwind CSS code in every file—include imports, TypeScript interfaces, useState/useEffect hooks, realistic state handlers, search/filter inputs, modal or form inputs, status badges, and clean responsive Tailwind layouts.
- NEVER use lazy placeholders like "// TODO", "// add logic here", or truncated snippets.
- Escape newlines properly as \\n inside JSON string values so the JSON parses cleanly.

Return ONLY a valid JSON object matching this exact structure:
{
  "design_system": {
    "theme": "<Visual theme style>",
    "primary_color": "<Tailwind color class e.g. indigo-600>",
    "accent_color": "<Tailwind accent class e.g. emerald-600>",
    "typography": "<Font family>",
    "layout_pattern": "<Navigation & page structure>"
  },
  "screens": [
    {
      "name": "<Screen Name>",
      "route": "</route-path>",
      "purpose": "<What the user accomplishes on this screen>",
      "key_components": ["<ComponentA>", "<ComponentB>"]
    }
  ],
  "frontend_files": [
    {
      "filename": "src/pages/DashboardPage.tsx",
      "description": "<Clear explanation of what this component renders>",
      "code": "import React, { useState } from 'react';\\n\\nexport default function DashboardPage() { ... }"
    }
  ]
}"""


def _emit_progress(step: str, detail: str = "") -> None:
    """Emits a live background step event over LangGraph's custom SSE stream."""
    try:
        writer = get_stream_writer()
        writer({
            "agent": "uiux_designer",
            "step": step,
            "detail": detail,
        })
    except Exception:
        # Safe no-op when invoked outside a LangGraph stream (e.g., direct /api/agents/uiux test)
        pass


def _build_prompt(state: AgentState) -> str:
    parts = [f"Project Request: {state['user_prompt']}"]

    if state.get("requirements"):
        parts.append(
            f"Approved Requirements Specification:\n{json.dumps(state['requirements'], indent=2)}"
        )

    if state.get("database_schema"):
        parts.append(
            f"Database Schema Context:\n{json.dumps(state['database_schema'], indent=2)}"
        )

    if state.get("human_feedback"):
        parts.append(
            f"Human Review Feedback (prioritize these UI/UX changes):\n{state['human_feedback']}"
        )

    parts.append(
        "Create the design system, screen architecture, and 3-4 complete, richly styled React + Tailwind .tsx files. Return ONLY valid JSON."
    )
    return "\n\n".join(parts)


def _strip_fences(code: str) -> str:
    code = re.sub(r"^```[\w+-]*\s*\n?", "", code.strip())
    code = re.sub(r"\n?```\s*$", "", code.strip())
    return code


async def _persist_frontend_files(
    task_id: str, uiux_data: Dict[str, Any]
) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[str]]:
    """Writes generated frontend files into the task workspace."""
    generated: List[Dict[str, Any]] = []
    tool_log: List[Dict[str, Any]] = []
    errors: List[str] = []

    for entry in uiux_data.get("frontend_files", []):
        path = str(entry.get("filename") or "").strip()
        code = _strip_fences(entry.get("code") or "")
        if not path:
            errors.append("[UI/UX Designer]: frontend file has no filename; skipped")
            continue
        result = await execute_tool(
            ToolCall(
                agent=AGENT_NAME,
                tool="write_file",
                task_id=task_id,
                args={"path": path, "content": code, "overwrite": True},
            )
        )
        tool_log.append(tool_result_summary(result))
        if result.ok:
            generated.append({"path": path, "chars": len(code)})
        else:
            errors.append(f"[UI/UX Designer]: failed to write {path}: {result.error}")

    return generated, tool_log, errors


def _normalize_uiux_payload(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Ensures alternative keys (like 'files' or 'components') map cleanly to 'frontend_files'."""
    if not raw.get("frontend_files"):
        for alt_key in ("files", "components", "code_files", "ui_files"):
            if isinstance(raw.get(alt_key), list) and raw[alt_key]:
                raw["frontend_files"] = raw[alt_key]
                break
    return raw


async def uiux_designer_node(
    state: AgentState, config: Optional[RunnableConfig] = None
) -> AgentState:
    """LangGraph node that designs the UI/UX system and generates full React + Tailwind files."""
    start_time = time.perf_counter()

    _emit_progress(
        "Reviewing approved requirements",
        "Mapping user roles and core features into screens and navigation routes",
    )
    prompt = _build_prompt(state)

    try:
        _emit_progress(
            "Designing UI system & coding React components",
            "Generating responsive Tailwind layouts, interactive forms, and .tsx component files",
        )
        raw_response = await ollama_client.generate_json(
            prompt=prompt,
            system_prompt=UIUX_DESIGNER_SYSTEM_PROMPT,
            num_ctx=4096,
            num_predict=2400,
        )

        _emit_progress(
            "Validating UI/UX specification & component files",
            "Checking screen routes, design tokens, and generated .tsx file structure",
        )
        if isinstance(raw_response, dict):
            normalized = _normalize_uiux_payload(dict(raw_response))
            try:
                validated = UIUXOutput.model_validate(normalized)
                uiux_data: Dict[str, Any] = validated.model_dump()
            except ValidationError as exc:
                logger.warning("UIUXOutput validation partial fallback: %s", exc)
                uiux_data = normalized
        else:
            uiux_data = UIUXOutput(
                screens=[
                    ScreenSpec(
                        name="Fallback Screen",
                        purpose=f"Unexpected non-dict LLM response: {raw_response}",
                    )
                ]
            ).model_dump()

        elapsed = round(time.perf_counter() - start_time, 1)
        file_count = len(uiux_data.get("frontend_files", []))
        screen_count = len(uiux_data.get("screens", []))

        task_id = state.get("task_id") or "default"
        generated, tool_log, write_errors = await _persist_frontend_files(task_id, uiux_data)
        commit_hash = await commit_workspace(task_id, "Generate frontend UI files")
        if commit_hash:
            tool_log.append(commit_entry(commit_hash))

        _emit_progress(
            "UI/UX design & frontend code ready",
            f"Generated {screen_count} screens and {file_count} React component files in {elapsed}s",
        )
        update: Dict[str, Any] = {
            "ui_ux_spec": uiux_data,
            "workspace_path": str(get_workspace(task_id)),
            "generated_files": generated,
            "tool_results": tool_log,
        }
        if write_errors:
            update["error_logs"] = write_errors
        return update

    except Exception as e:
        elapsed = round(time.perf_counter() - start_time, 1)
        logger.error("UI/UX designer node failed after %ss: %s", elapsed, e)
        _emit_progress("UI/UX generation failed", f"Failed after {elapsed}s: {str(e)}")
        return {
            **state,
            "ui_ux_spec": None,
            "error_logs": [*state.get("error_logs", []), f"[UI/UX Designer Error]: {str(e)}"],
        }