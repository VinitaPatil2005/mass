import pytest
from unittest.mock import AsyncMock, patch

from app.agents import tester as tester_mod


def test_strip_fences_and_relative_imports():
    raw = "```python\nfrom .database import get_db\nfrom .models import User\n```"
    cleaned = tester_mod._strip_fences(raw)
    assert "```" not in cleaned
    assert "from database import get_db" in cleaned
    assert "from models import User" in cleaned


@pytest.mark.asyncio
async def test_run_pytest_in_workspace_passes():
    backend_files = [
        {
            "filename": "main.py",
            "code": "```python\nfrom fastapi import FastAPI\napp = FastAPI()\n@app.get('/health')\ndef health():\n    return {'status': 'ok'}\n```",
        }
    ]
    test_files = [
        {
            "filename": "test_api.py",
            "code": "```python\nfrom fastapi.testclient import TestClient\nfrom main import app\n\nclient = TestClient(app)\n\ndef test_health():\n    res = client.get('/health')\n    assert res.status_code == 200\n    assert res.json() == {'status': 'ok'}\n```",
        }
    ]

    result = await tester_mod._run_pytest_in_workspace("unit-test-runner", backend_files, test_files)
    assert result["exit_code"] == 0
    assert "PASSED" in result["stdout"]


@pytest.mark.asyncio
async def test_tester_node_full_flow():
    mock_json = {
        "framework": "pytest + FastAPI TestClient",
        "test_cases": [
            {
                "name": "test_health",
                "endpoint": "/health",
                "method": "GET",
                "scenario": "Health check returns 200",
                "expected_status": 200,
            }
        ],
        "test_files": [{"filename": "test_api.py", "purpose": "Health endpoint test"}],
        "coverage_summary": ["Covers /health"],
    }
    mock_test_code = (
        "from fastapi.testclient import TestClient\n"
        "from main import app\n\n"
        "client = TestClient(app)\n\n"
        "def test_health():\n"
        "    assert client.get('/health').status_code == 200\n"
    )

    state = {
        "task_id": "unit-test-node",
        "user_prompt": "Health check API",
        "requirements": None,
        "backend_code": {
            "framework": "FastAPI",
            "endpoints": [{"method": "GET", "path": "/health", "description": "Health"}],
            "files": [
                {
                    "filename": "main.py",
                    "code": "from fastapi import FastAPI\napp = FastAPI()\n@app.get('/health')\ndef health(): return {'ok': True}",
                }
            ],
        },
        "human_feedback": None,
        "debug_attempts": 0,
        "error_logs": [],
        "is_complete": False,
    }

    with (
        patch("app.agents.tester.ollama_client.generate_json", new=AsyncMock(return_value=mock_json)),
        patch("app.agents.tester.ollama_client.generate_text", new=AsyncMock(return_value=mock_test_code)),
    ):
        result = await tester_mod.tester_node(state)

    assert result["execution_result"]["exit_code"] == 0
    assert "PASSED" in result["execution_result"]["stdout"]
    assert result["debug_attempts"] == 0
