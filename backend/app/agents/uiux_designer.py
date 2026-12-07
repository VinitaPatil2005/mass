import json
import logging
from typing import Any, Dict, List, Optional
from langchain_core.runnables import RunnableConfig
from pydantic import BaseModel, Field, ValidationError

from app.core.ollama_client import ollama_client
from app.graph.state import AgentState

logger = logging.getLogger(__name__)


class ThemeSpec(BaseModel):
    primary_color: str = "#3B82F6"
    secondary_color: str = "#6366F1"
    background_color: str = "#0F172A"
    surface_color: str = "#1E293B"
    text_color: str = "#F8FAFC"
    typography: str = "Inter, sans-serif"
    layout_type: str = "responsive-sidebar"


class ComponentSpec(BaseModel):
    name: str
    type: str
    description: str = ""
    props_or_fields: List[str] = Field(default_factory=list)


class ScreenSpec(BaseModel):
    name: str
    route: str
    purpose: str = ""
    components: List[ComponentSpec] = Field(default_factory=list)


class UserFlowSpec(BaseModel):
    flow_name: str
    steps: List[str] = Field(default_factory=list)


class FrontendFileSpec(BaseModel):
    filename: str
    description: str = ""
    code: str


class UIUXDesignOutput(BaseModel):
    framework_recommendation: str = "React + Tailwind CSS"
    theme: ThemeSpec = Field(default_factory=ThemeSpec)
    screens: List[ScreenSpec] = Field(default_factory=list)
    user_flows: List[UserFlowSpec] = Field(default_factory=list)
    frontend_files: List[FrontendFileSpec] = Field(default_factory=list)
    accessibility_notes: List[str] = Field(default_factory=list)


UIUX_DESIGNER_SYSTEM_PROMPT = """You are a Principal UI/UX Designer & Frontend Architect AI.
Given a user project request, requirements, optional database schema, and optional human feedback:
1. Design a cohesive, accessible UI/UX specification with distinct, high-contrast colors (primary_color MUST contrast clearly against background_color and surface_color).
2. Generate complete, production-ready frontend code files matching the screens and components you designed.

Rules for frontend_files:
- Include proper file paths (e.g., "src/App.jsx", "src/pages/Dashboard.jsx", "src/components/QuickAddModal.jsx").
- Write complete, functional code using Tailwind CSS classes, React hooks (useState), and clean responsive layouts—never leave TODOs or placeholder comments.
- Ensure every JSON string properly escapes newlines and quotes.

Return ONLY a valid JSON object matching this exact structure:
{
  "framework_recommendation": "React + Tailwind CSS",
  "theme": {
    "primary_color": "#3B82F6",
    "secondary_color": "#6366F1",
    "background_color": "#0F172A",
    "surface_color": "#1E293B",
    "text_color": "#F8FAFC",
    "typography": "Inter, sans-serif",
    "layout_type": "responsive-sidebar"
  },
  "screens": [
    {
      "name": "Dashboard",
      "route": "/dashboard",
      "purpose": "Main overview screen",
      "components": [
        {
          "name": "StatsCard",
          "type": "card",
          "description": "Displays key summary metrics",
          "props_or_fields": ["title", "value", "trend"]
        }
      ]
    }
  ],
  "user_flows": [
    {
      "flow_name": "Primary User Flow",
      "steps": ["Step 1", "Step 2"]
    }
  ],
  "frontend_files": [
    {
      "filename": "src/App.jsx",
      "description": "Root layout with sidebar navigation and screen routing",
      "code": "import React, { useState } from 'react';\n\nexport default function App() {\n  return <div className=\"min-h-screen bg-slate-900 text-slate-50\">...</div>;\n}"
    }
  ],
  "accessibility_notes": ["Ensure WCAG AA contrast ratio >= 4.5:1 and visible focus rings"]
}"""


def _build_prompt(state: AgentState) -> str:
    parts = [f"Project Request: {state['user_prompt']}"]
    if state.get("requirements"):
        parts.append(f"Requirements:\n{json.dumps(state['requirements'], indent=2)}")
    if state.get("database_schema"):
        tables = [
            t.get("name")
            for t in state["database_schema"].get("tables", [])
            if isinstance(t, dict)
        ]
        if tables:
            parts.append(f"Database Entities: {', '.join(tables)}")
    if state.get("human_feedback"):
        parts.append(f"Human Review Feedback (address this):\n{state['human_feedback']}")
    parts.append(
        "Generate the complete UI/UX specification AND runnable frontend_files with full code."
    )
    return "\n\n".join(parts)


async def uiux_designer_node(
    state: AgentState, config: Optional[RunnableConfig] = None
) -> AgentState:
    """LangGraph node that designs the UI/UX spec and generates complete frontend code files."""
    prompt = _build_prompt(state)

    raw_response = await ollama_client.generate_json(
        prompt=prompt,
        system_prompt=UIUX_DESIGNER_SYSTEM_PROMPT,
    )

    if isinstance(raw_response, dict):
        try:
            validated = UIUXDesignOutput.model_validate(raw_response)
            uiux_data: Dict[str, Any] = validated.model_dump()
        except ValidationError as exc:
            logger.warning("UIUXDesignOutput validation partial fallback: %s", exc)
            uiux_data = raw_response
    else:
        uiux_data = UIUXDesignOutput(
            accessibility_notes=[f"Unexpected non-dict LLM response: {raw_response}"]
        ).model_dump()

    return {
        **state,
        "ui_ux_spec": uiux_data,
    }