import json
import logging
from typing import Any, Dict, List, Optional
from langchain_core.runnables import RunnableConfig
from pydantic import BaseModel, Field, ValidationError

from app.core.ollama_client import ollama_client
from app.graph.state import AgentState

logger = logging.getLogger(__name__)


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


DATABASE_DESIGNER_SYSTEM_PROMPT = """You are a Senior Database Designer AI.
Given a user project request, requirements, and optional human feedback, design a normalized, production-ready relational database schema.

Return ONLY a valid JSON object matching this exact structure:
{
  "database_type": "postgresql",
  "tables": [
    {
      "name": "table_name",
      "description": "What this table stores",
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
      "indexes": ["CREATE INDEX idx_table_col ON table_name(col);"]
    }
  ],
  "relationships": [
    {
      "from_table": "child_table",
      "to_table": "parent_table",
      "type": "many-to-one",
      "foreign_key": "parent_id"
    }
  ],
  "sql_ddl": "CREATE TABLE ...;",
  "design_notes": ["Normalization or data integrity note"]
}"""


def _build_prompt(state: AgentState) -> str:
    parts = [f"Project Request: {state['user_prompt']}"]
    if state.get("requirements"):
        parts.append(f"Requirements:\n{json.dumps(state['requirements'], indent=2)}")
    if state.get("human_feedback"):
        parts.append(f"Human Review Feedback (address this):\n{state['human_feedback']}")
    return "\n\n".join(parts)


async def database_designer_node(
    state: AgentState, config: Optional[RunnableConfig] = None
) -> AgentState:
    """LangGraph node that designs the database schema and SQL DDL."""
    prompt = _build_prompt(state)

    raw_response = await ollama_client.generate_json(
        prompt=prompt,
        system_prompt=DATABASE_DESIGNER_SYSTEM_PROMPT,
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

    return {
        **state,
        "database_schema": schema_data,
    }
