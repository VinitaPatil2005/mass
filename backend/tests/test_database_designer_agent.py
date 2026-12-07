import pytest
from unittest.mock import AsyncMock, patch

from app.agents.database_designer import database_designer_node


@pytest.mark.asyncio
async def test_database_designer_node_valid_schema():
    mock_llm_response = {
        "database_type": "postgresql",
        "tables": [
            {
                "name": "users",
                "description": "Registered users",
                "columns": [
                    {
                        "name": "id",
                        "type": "UUID",
                        "nullable": False,
                        "primary_key": True,
                        "unique": True,
                        "default": "gen_random_uuid()",
                        "references": None,
                    },
                    {
                        "name": "email",
                        "type": "VARCHAR(255)",
                        "nullable": False,
                        "primary_key": False,
                        "unique": True,
                        "default": None,
                        "references": None,
                    },
                ],
                "indexes": ["CREATE INDEX idx_users_email ON users(email);"],
            }
        ],
        "relationships": [],
        "sql_ddl": "CREATE TABLE users (id UUID PRIMARY KEY, email VARCHAR(255) UNIQUE NOT NULL);",
        "design_notes": ["Email is indexed and unique."],
    }

    initial_state = {
        "task_id": "test-1",
        "user_prompt": "Design a website for user form registration",
        "requirements": {"features": ["User registration with email and password"]},
        "architecture_plan": None,
        "database_schema": None,
        "human_feedback": None,
        "generated_code": None,
        "execution_result": None,
        "debug_attempts": 0,
        "error_logs": [],
        "is_complete": False,
    }

    with patch(
        "app.agents.database_designer.ollama_client.generate_json",
        new=AsyncMock(return_value=mock_llm_response),
    ):
        result = await database_designer_node(initial_state)

    assert result["database_schema"]["database_type"] == "postgresql"
    assert len(result["database_schema"]["tables"]) == 1
    assert result["database_schema"]["tables"][0]["name"] == "users"
    assert "CREATE TABLE users" in result["database_schema"]["sql_ddl"]
