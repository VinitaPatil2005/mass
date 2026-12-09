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
