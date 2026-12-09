import json
import logging
from typing import Any, Dict, List, Literal, Optional
from langchain_core.runnables import RunnableConfig
from pydantic import BaseModel, Field, ValidationError

from app.core.ollama_client import ollama_client
from app.graph.state import AgentState
from app.services.tool_executor import tool_result_summary
from app.services.workspace import get_workspace
from app.tools.terminal import run_command

logger = logging.getLogger(__name__)

STATIC_ANALYSIS_TIMEOUT = 60
STATIC_COMMANDS = ("ruff check . --output-format=concise", "bandit -r . -q -f json")


class VulnerabilitySpec(BaseModel):
    id: str = "VULN-001"
    category: str = "OWASP Top 10"
    severity: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "MEDIUM"
    affected_component: str = ""
    issue: str
    remediation: str
    patched_code_snippet: Optional[str] = None


class SecurityAuditOutput(BaseModel):
    overall_risk_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "MEDIUM"
    security_score: int = Field(default=70, ge=0, le=100)
    passed_checks: List[str] = Field(default_factory=list)
    vulnerabilities: List[VulnerabilitySpec] = Field(default_factory=list)
    hardening_recommendations: List[str] = Field(default_factory=list)


SECURITY_AUDITOR_SYSTEM_PROMPT = """You are a Senior Application Security Auditor AI.
Given a user project request, requirements, database schema, backend code, and optional human feedback, audit the application for OWASP Top 10 vulnerabilities, authentication/authorization flaws, SQL/command injection, exposed secrets, and missing rate limits.

Keep findings concise, actionable, and grounded in the actual code or schema provided so the JSON completes quickly within token limits.

Return ONLY a valid JSON object matching this exact structure:
{
  "overall_risk_level": "MEDIUM",
  "security_score": 72,
  "passed_checks": [
    "Parameterized ORM queries prevent basic SQL injection"
  ],
  "vulnerabilities": [
    {
      "id": "VULN-001",
      "category": "A01:2021 - Broken Access Control",
      "severity": "HIGH",
      "affected_component": "DELETE /api/tasks/{task_id}",
      "issue": "Endpoint lacks ownership verification before deleting a record",
      "remediation": "Verify current_user.id == task.user_id before deletion",
      "patched_code_snippet": "if task.user_id != current_user.id: raise HTTPException(status_code=403)"
    }
  ],
  "hardening_recommendations": [
    "Enforce JWT expiration and rate limiting on authentication routes"
  ]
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
            parts.append(f"Database Tables: {', '.join(tables)}")

    if state.get("backend_code"):
        parts.append(f"Backend Code & Endpoints:\n{json.dumps(state['backend_code'], indent=2)}")
    elif state.get("generated_code"):
        parts.append(f"Generated Code:\n{state['generated_code']}")

    if state.get("human_feedback"):
        parts.append(f"Human Review Feedback (address this):\n{state['human_feedback']}")

    parts.append("Perform a concise OWASP security audit and return ONLY valid JSON.")
    return "\n\n".join(parts)


async def _run_static_analysis(task_id: str) -> tuple[str, List[Dict[str, Any]]]:
    """Runs read-only analyzers over the workspace; returns prompt context + tool log."""
    workspace = get_workspace(task_id)
    if not any(p.suffix == ".py" for p in workspace.rglob("*") if p.is_file()):
        return "", []

    context_parts: List[str] = []
    tool_log: List[Dict[str, Any]] = []
    for command in STATIC_COMMANDS:
        result = await run_command(
            task_id, command, timeout=STATIC_ANALYSIS_TIMEOUT, agent="security_auditor"
        )
        tool_log.append(tool_result_summary(result))
        output = (result.stdout or "").strip()
        if output:
            context_parts.append(f"$ {command}\n{output[:2500]}")
    return "\n\n".join(context_parts), tool_log


async def security_auditor_node(
    state: AgentState, config: Optional[RunnableConfig] = None
) -> AgentState:
    """LangGraph node that audits backend code, endpoints, and schema for security risks."""
    task_id = state.get("task_id") or "default"
    static_context, tool_log = await _run_static_analysis(task_id)
    prompt = _build_prompt(state)
    if static_context:
        prompt += (
            "\n\nDeterministic static analysis findings (ruff/bandit). "
            "Ground your audit in these real results:\n" + static_context
        )

    try:
        raw_response = await ollama_client.generate_json(
            prompt=prompt,
            system_prompt=SECURITY_AUDITOR_SYSTEM_PROMPT,
            num_ctx=2560,
            num_predict=1000,
        )

        if isinstance(raw_response, dict):
            try:
                validated = SecurityAuditOutput.model_validate(raw_response)
                audit_data: Dict[str, Any] = validated.model_dump()
            except ValidationError as exc:
                logger.warning("SecurityAuditOutput validation partial fallback: %s", exc)
                audit_data = raw_response
        else:
            audit_data = SecurityAuditOutput(
                hardening_recommendations=[f"Unexpected non-dict LLM response: {raw_response}"]
            ).model_dump()

        return {
            "security_report": audit_data,
            "tool_results": tool_log,
        }

    except Exception as e:
        logger.error("Security auditor node failed: %s", e)
        return {
            "security_report": None,
            "error_logs": [f"[Security Auditor Error]: {str(e)}"],
        }