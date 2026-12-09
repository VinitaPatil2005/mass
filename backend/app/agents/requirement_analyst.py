import logging
import time
from typing import Any, Dict, List, Literal, Optional
from langchain_core.runnables import RunnableConfig
from langgraph.config import get_stream_writer
from pydantic import BaseModel, Field, ValidationError

from app.core.ollama_client import ollama_client
from app.graph.state import AgentState

logger = logging.getLogger(__name__)


class FeatureSpec(BaseModel):
    id: str = "FEAT-001"
    name: str
    description: str = ""
    priority: Literal["HIGH", "MEDIUM", "LOW"] = "HIGH"


class TechStackSpec(BaseModel):
    frontend: List[str] = Field(default_factory=list)
    backend: List[str] = Field(default_factory=list)
    database: List[str] = Field(default_factory=list)
    other: List[str] = Field(default_factory=list)


class RequirementsOutput(BaseModel):
    project_name: str = "Untitled Project"
    summary: str = ""
    has_ui: bool = True
    user_roles: List[str] = Field(default_factory=list)
    features: List[FeatureSpec] = Field(default_factory=list)
    tech_stack: TechStackSpec = Field(default_factory=TechStackSpec)
    non_functional_requirements: List[str] = Field(default_factory=list)
    constraints: List[str] = Field(default_factory=list)


REQUIREMENT_ANALYST_SYSTEM_PROMPT = """You are a Senior Software Requirement Analyst AI.
Analyze the user's project request and optional human feedback, and break it down into clear, actionable software engineering requirements.

Rules:
- Base all features, roles, and tech stack choices strictly on the user's request.
- Set "has_ui" to true if the project requires a web, mobile, or desktop frontend, and false if it is purely a CLI tool, script, or backend API.
- Keep descriptions concise so the JSON completes quickly within token limits.

Return ONLY a valid JSON object matching this exact structure:
{
  "project_name": "<Concise project title>",
  "summary": "<1-2 sentence overview of the system>",
  "has_ui": true,
  "user_roles": ["<Role 1>", "<Role 2>"],
  "features": [
    {
      "id": "FEAT-001",
      "name": "<Feature name>",
      "description": "<Brief functional requirement>",
      "priority": "HIGH"
    }
  ],
  "tech_stack": {
    "frontend": ["<Framework or library if has_ui is true>"],
    "backend": ["<Backend framework>"],
    "database": ["<Database engine>"],
    "other": ["<Auth, caching, or external APIs>"]
  },
  "non_functional_requirements": ["<Performance, security, or scalability target>"],
  "constraints": ["<Technical or scope constraint>"]
}"""


def _emit_progress(step: str, detail: str = "") -> None:
    """Emits a live background step event over LangGraph's custom SSE stream."""
    try:
        writer = get_stream_writer()
        writer({
            "agent": "requirement_analyst",
            "step": step,
            "detail": detail,
        })
    except Exception:
        # Safely ignored when invoked outside a LangGraph stream (e.g., direct API test)
        pass


def _build_prompt(state: AgentState) -> str:
    parts = [f"Project Request: {state['user_prompt']}"]
    if state.get("human_feedback"):
        parts.append(f"Human Review Feedback (address this):\n{state['human_feedback']}")
    parts.append("Extract structured software requirements and return ONLY valid JSON.")
    return "\n\n".join(parts)


async def requirement_analyst_node(
    state: AgentState, config: Optional[RunnableConfig] = None
) -> AgentState:
    """LangGraph node that extracts structured functional and technical requirements."""
    start_time = time.perf_counter()

    _emit_progress(
        "Parsing project prompt",
        "Reading user goals and checking for human review feedback",
    )
    prompt = _build_prompt(state)

    try:
        _emit_progress(
            "Analyzing requirements with Qwen2.5-Coder",
            "Extracting user roles, core features, and recommended tech stack",
        )
        raw_response = await ollama_client.generate_json(
            prompt=prompt,
            system_prompt=REQUIREMENT_ANALYST_SYSTEM_PROMPT,
            num_ctx=2048,
            num_predict=900,
        )

        _emit_progress(
            "Validating requirement schema",
            "Checking feature priorities, tech stack layers, and UI routing flag",
        )
        if isinstance(raw_response, dict):
            try:
                validated = RequirementsOutput.model_validate(raw_response)
                req_data: Dict[str, Any] = validated.model_dump()
            except ValidationError as exc:
                logger.warning("RequirementsOutput validation partial fallback: %s", exc)
                req_data = raw_response
        else:
            req_data = RequirementsOutput(
                summary=f"Unexpected non-dict LLM response: {raw_response}"
            ).model_dump()

        elapsed = round(time.perf_counter() - start_time, 1)
        _emit_progress(
            "Specification ready",
            f"Identified {len(req_data.get('features', []))} core features for {req_data.get('project_name', 'project')} in {elapsed}s",
        )
        return {
            **state,
            "requirements": req_data,
        }

    except Exception as e:
        elapsed = round(time.perf_counter() - start_time, 1)
        logger.error("Requirement analyst node failed after %ss: %s", elapsed, e)
        _emit_progress("Requirement analysis failed", f"Failed after {elapsed}s: {str(e)}")
        return {
            **state,
            "requirements": None,
            "error_logs": [*state.get("error_logs", []), f"[Requirement Analyst Error]: {str(e)}"],
        }