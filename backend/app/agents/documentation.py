import json
import logging
from typing import Any, Dict, List
from pydantic import BaseModel, Field, ValidationError

from app.core.ollama_client import ollama_client
from app.graph.state import AgentState
from app.services.tool_executor import execute_tool, tool_result_summary
from app.services.workspace import commit_entry, commit_workspace, get_workspace
from app.tools.schemas import ToolCall

logger = logging.getLogger(__name__)

AGENT_NAME = "documentation"


class DocFileSpec(BaseModel):
    filename: str
    purpose: str = ""
    content: str = ""


class DocumentationOutput(BaseModel):
    project_title: str = "MASS Generated Project"
    summary: str = ""
    doc_files: List[DocFileSpec] = Field(default_factory=list)
    deployment_notes: List[str] = Field(default_factory=list)


SYSTEM_PROMPT = """You are a Senior Technical Writer AI.
Given the project request, requirements, database schema, backend endpoints, test suite, and security report, plan the project documentation.
IMPORTANT: To ensure valid JSON with small models, do NOT put raw multi-line Markdown inside JSON strings. Instead, describe each doc file's "purpose".

Respond strictly in valid JSON matching this exact structure:
{
  "project_title": "Project Name",
  "summary": "Concise overview of what the system does",
  "doc_files": [
    {"filename": "README.md", "purpose": "Project overview, setup, environment variables, and run instructions"},
    {"filename": "API_DOCS.md", "purpose": "REST API endpoint reference with auth and request/response details"},
    {"filename": "ARCHITECTURE.md", "purpose": "System architecture, database schema, and security summary"}
  ],
  "deployment_notes": ["Set SECRET_KEY and DATABASE_URL in .env before starting"]
}"""


def _build_prompt(state: AgentState) -> str:
    parts = [f"User Request: {state['user_prompt']}"]
    if state.get("requirements"):
        parts.append(f"Requirements:\n{json.dumps(state['requirements'], indent=2)}")
    if state.get("database_schema"):
        tables = [t.get("name") for t in state["database_schema"].get("tables", [])]
        parts.append(f"Database Tables: {tables}")
    if state.get("backend_code"):
        endpoints = state["backend_code"].get("endpoints", [])
        parts.append(f"Backend Framework: {state['backend_code'].get('framework')}\nEndpoints:\n{json.dumps(endpoints, indent=2)}")
    if state.get("security_report"):
        parts.append(f"Security Report:\n{json.dumps(state['security_report'], indent=2)}")
    if state.get("human_feedback"):
        parts.append(f"Human Review Feedback (address this):\n{state['human_feedback']}")
    parts.append("Plan the documentation structure in valid JSON.")
    return "\n\n".join(parts)


async def documentation_node(state: AgentState) -> Dict[str, Any]:
    """Generates project documentation (README, API docs, architecture) as Markdown."""
    prompt = _build_prompt(state)

    try:
        raw_response = await ollama_client.generate_json(
            prompt=prompt,
            system_prompt=SYSTEM_PROMPT,
        )

        if isinstance(raw_response, dict):
            try:
                validated = DocumentationOutput.model_validate(raw_response)
                doc_data: Dict[str, Any] = validated.model_dump()
            except ValidationError as exc:
                logger.warning("DocumentationOutput validation partial fallback: %s", exc)
                doc_data = raw_response
        else:
            doc_data = DocumentationOutput(
                summary=f"Unexpected non-dict LLM response: {raw_response}"
            ).model_dump()

        # Step 2: Generate actual Markdown content for each planned doc file
        context_summary = _build_prompt(state)
        for file_entry in doc_data.get("doc_files", []):
            filename = file_entry.get("filename", "README.md")
            purpose = file_entry.get("purpose", "")
            md_prompt = (
                f"Write clean, well-structured Markdown for `{filename}`.\n"
                f"Purpose: {purpose}\n\n"
                f"Project Context:\n{context_summary}\n\n"
                "Return ONLY the Markdown content."
            )
            file_entry["content"] = await ollama_client.generate_text(
                prompt=md_prompt,
                system_prompt="You are a Senior Technical Writer. Output only clean Markdown.",
            )

        task_id = state.get("task_id") or "default"
        generated: List[Dict[str, Any]] = []
        tool_log: List[Dict[str, Any]] = []
        write_errors: List[str] = []
        for file_entry in doc_data.get("doc_files", []):
            path = str(file_entry.get("filename") or "").strip()
            content = str(file_entry.get("content") or "")
            if not path:
                write_errors.append("[Documentation]: doc file has no filename; skipped")
                continue
            result = await execute_tool(
                ToolCall(
                    agent=AGENT_NAME,
                    tool="write_file",
                    task_id=task_id,
                    args={"path": path, "content": content, "overwrite": True},
                )
            )
            tool_log.append(tool_result_summary(result))
            if result.ok:
                generated.append({"path": path, "chars": len(content)})
            else:
                write_errors.append(f"[Documentation]: failed to write {path}: {result.error}")

        commit_hash = await commit_workspace(task_id, "Generate project documentation")
        if commit_hash:
            tool_log.append(commit_entry(commit_hash))

        update: Dict[str, Any] = {
            "documentation": doc_data,
            "is_complete": True,
            "workspace_path": str(get_workspace(task_id)),
            "generated_files": generated,
            "tool_results": tool_log,
        }
        if write_errors:
            update["error_logs"] = write_errors
        return update

    except Exception as e:
        return {
            "documentation": None,
            "error_logs": [f"[Documentation Error]: {str(e)}"],
        }
