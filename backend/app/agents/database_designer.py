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

AGENT_NAME = "database_designer"


class ColumnSpec(BaseModel):
    name: str
    type: str
    nullable: bool = True
    primary_key: bool = False
    unique: bool = False
    default: Optional[str] = None
    references: Optional[str] = None


class TableSpec(BaseModel):
    name: str
    description: str = ""
    columns: List[ColumnSpec] = Field(default_factory=list)
    indexes: List[str] = Field(default_factory=list)


class RelationshipSpec(BaseModel):
    from_table: str
    to_table: str
    type: str
    foreign_key: str


class DatabaseSchemaOutput(BaseModel):
    database_type: str = "postgresql"
    tables: List[TableSpec] = Field(default_factory=list)
    relationships: List[RelationshipSpec] = Field(default_factory=list)
    sql_ddl: str = ""
    design_notes: List[str] = Field(default_factory=list)


DATABASE_DESIGNER_SYSTEM_PROMPT = """You are a Principal Database Architect and Senior PostgreSQL Engineer.
Given a project request, approved requirements, and optional human feedback, design a normalized (3NF), production-ready relational database schema.

Strict Schema & SQL Rules:
- Match the database engine requested in requirements.tech_stack.database (default to "postgresql" if unspecified).
- Define every required entity table with explicit primary keys (UUID or SERIAL), foreign key references, NOT NULL constraints, and created_at / updated_at timestamps.
- Write the COMPLETE, runnable SQL DDL script inside "sql_ddl" (all CREATE TABLE statements, foreign keys, and CREATE INDEX statements separated by \\n). Never truncate or use "..." placeholders.
- Keep column descriptions brief so the full schema and SQL DDL complete within token limits.

Return ONLY a valid JSON object matching this exact structure:
{
  "database_type": "postgresql",
  "tables": [
    {
      "name": "<snake_case_table_name>",
      "description": "<What this table stores>",
      "columns": [
        {
          "name": "id",
          "type": "UUID",
          "nullable": false,
          "primary_key": true,
          "unique": true,
          "default": "gen_random_uuid()",
          "references": null
        }
      ],
      "indexes": ["CREATE INDEX idx_<table>_<col> ON <table>(<col>);"]
    }
  ],
  "relationships": [
    {
      "from_table": "<child_table>",
      "to_table": "<parent_table>",
      "type": "many-to-one",
      "foreign_key": "<parent_id>"
    }
  ],
  "sql_ddl": "CREATE TABLE ...;",
  "design_notes": ["<Normalization, indexing, or data integrity note>"]
}"""


def _emit_progress(step: str, detail: str = "") -> None:
    """Emits a live background step event over LangGraph's custom SSE stream."""
    try:
        writer = get_stream_writer()
        writer({
            "agent": "database_designer",
            "step": step,
            "detail": detail,
        })
    except Exception:
        # Safely ignored when invoked outside a LangGraph stream
        pass


def _build_prompt(state: AgentState) -> str:
    parts = [f"Project Request: {state['user_prompt']}"]

    if state.get("requirements"):
        parts.append(
            f"Approved Requirements Specification:\n{json.dumps(state['requirements'], indent=2)}"
        )

    if state.get("ui_ux_spec") and isinstance(state["ui_ux_spec"], dict):
        screens = state["ui_ux_spec"].get("screens", [])
        if screens:
            parts.append(f"UI/UX Screens Context:\n{json.dumps(screens, indent=2)}")

    if state.get("human_feedback"):
        parts.append(
            f"Human Review Feedback (address these schema changes):\n{state['human_feedback']}"
        )

    parts.append(
        "Design all normalized tables, foreign key relationships, indexes, and the full runnable SQL DDL script. Return ONLY valid JSON."
    )
    return "\n\n".join(parts)


def _strip_fences(code: str) -> str:
    code = re.sub(r"^```[\w+-]*\s*\n?", "", code.strip())
    code = re.sub(r"\n?```\s*$", "", code.strip())
    return code


async def _persist_schema_artifacts(
    task_id: str, schema_data: Dict[str, Any]
) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[str]]:
    """Writes the SQL DDL and the schema JSON into the task workspace."""
    generated: List[Dict[str, Any]] = []
    tool_log: List[Dict[str, Any]] = []
    errors: List[str] = []

    artifacts = []
    ddl = _strip_fences(schema_data.get("sql_ddl") or "")
    if ddl:
        artifacts.append(("database/schema.sql", ddl))
    artifacts.append(("database/schema.json", json.dumps(schema_data, indent=2)))

    for path, content in artifacts:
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
            errors.append(f"[Database Designer]: failed to write {path}: {result.error}")

    return generated, tool_log, errors


async def database_designer_node(
    state: AgentState, config: Optional[RunnableConfig] = None
) -> AgentState:
    """LangGraph node that designs the normalized database schema and runnable SQL DDL."""
    start_time = time.perf_counter()

    _emit_progress(
        "Analyzing entities & data requirements",
        "Mapping user roles, core features, and UI screens into relational entities",
    )
    prompt = _build_prompt(state)

    try:
        _emit_progress(
            "Designing normalized schema & SQL DDL",
            "Generating tables, primary/foreign keys, indexes, and complete CREATE TABLE DDL",
        )
        raw_response = await ollama_client.generate_json(
            prompt=prompt,
            system_prompt=DATABASE_DESIGNER_SYSTEM_PROMPT,
            num_ctx=4096,
            num_predict=2000,
        )

        _emit_progress(
            "Validating relational schema & DDL",
            "Checking column types, foreign key references, and SQL syntax structure",
        )
        if isinstance(raw_response, dict):
            try:
                validated = DatabaseSchemaOutput.model_validate(raw_response)
                schema_data: Dict[str, Any] = validated.model_dump()
            except ValidationError as exc:
                logger.warning("DatabaseSchemaOutput validation partial fallback: %s", exc)
                schema_data = raw_response
        else:
            schema_data = DatabaseSchemaOutput(
                design_notes=[f"Unexpected non-dict LLM response: {raw_response}"]
            ).model_dump()

        elapsed = round(time.perf_counter() - start_time, 1)
        table_count = len(schema_data.get("tables", []))
        rel_count = len(schema_data.get("relationships", []))

        task_id = state.get("task_id") or "default"
        generated, tool_log, write_errors = await _persist_schema_artifacts(task_id, schema_data)
        commit_hash = await commit_workspace(task_id, "Generate database schema artifacts")
        if commit_hash:
            tool_log.append(commit_entry(commit_hash))

        _emit_progress(
            "Database schema & DDL ready",
            f"Designed {table_count} normalized tables and {rel_count} relationships in {elapsed}s",
        )
        update: Dict[str, Any] = {
            "database_schema": schema_data,
            "workspace_path": str(get_workspace(task_id)),
            "generated_files": generated,
            "tool_results": tool_log,
        }
        if write_errors:
            update["error_logs"] = write_errors
        return update

    except Exception as e:
        elapsed = round(time.perf_counter() - start_time, 1)
        logger.error("Database designer node failed after %ss: %s", elapsed, e)
        _emit_progress("Database design failed", f"Failed after {elapsed}s: {str(e)}")
        return {
            **state,
            "database_schema": None,
            "error_logs": [*state.get("error_logs", []), f"[Database Designer Error]: {str(e)}"],
        }