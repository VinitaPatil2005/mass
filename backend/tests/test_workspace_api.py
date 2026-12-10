import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI

from app.core.config import get_settings


@pytest_asyncio.fixture
async def client(tmp_path, monkeypatch):
    monkeypatch.setenv("WORKSPACE_ROOT", str(tmp_path))
    get_settings.cache_clear()
    from app.api.routes import router

    app = FastAPI()
    app.include_router(router)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_workspace_api_roundtrip(client):
    put = await client.put(
        "/api/workspace/t1/file", json={"path": "app/main.py", "content": "print('hi')\n"}
    )
    assert put.status_code == 200 and put.json()["saved"] is True

    read = await client.get("/api/workspace/t1/file", params={"path": "app/main.py"})
    assert read.status_code == 200
    assert read.json()["content"] == "print('hi')\n"

    listing = await client.get("/api/workspace/t1/files")
    assert listing.status_code == 200
    assert "app/main.py" in listing.json()["files"]


@pytest.mark.asyncio
async def test_workspace_api_rejects_escape(client):
    read = await client.get("/api/workspace/t1/file", params={"path": "../escape.txt"})
    assert read.status_code == 404

    put = await client.put(
        "/api/workspace/t1/file", json={"path": "/etc/passwd", "content": "x"}
    )
    assert put.status_code == 400


@pytest.mark.asyncio
async def test_workspace_projects_listing(client):
    await client.put("/api/workspace/proj-1/file", json={"path": "app/main.py", "content": "x"})
    await client.put("/api/workspace/proj-2/file", json={"path": "src/App.tsx", "content": "y"})

    listing = await client.get("/api/workspace/projects")
    assert listing.status_code == 200
    body = listing.json()
    assert body["workspace_root"]
    ids = {project["task_id"] for project in body["projects"]}
    assert {"proj-1", "proj-2"} <= ids
    proj = next(p for p in body["projects"] if p["task_id"] == "proj-1")
    assert proj["file_count"] == 1
    assert proj["active"] is False


@pytest.mark.asyncio
async def test_orchestration_state_returns_replayable_events(client):
    from app.api import routes

    routes._THREAD_EVENTS["thread-replay"] = [
        {
            "thread_id": "thread-replay",
            "status": "progress",
            "agent": "tester",
            "step": "Running tests",
        }
    ]
    routes._ACTIVE_THREADS["thread-replay"] = "waiting_for_review"
    try:
        state = await client.get("/api/orchestrate/state/thread-replay")
        assert state.status_code == 200
        body = state.json()
        assert body["active"] is True
        assert body["status"] == "waiting_for_review"
        assert body["events"][0]["step"] == "Running tests"
        assert body["exists"] is False
        assert body["completed_agents"] == []
    finally:
        routes._THREAD_EVENTS.pop("thread-replay", None)
        routes._ACTIVE_THREADS.pop("thread-replay", None)
