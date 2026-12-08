import pytest
from fastapi.testclient import TestClient
from routes import app  # Import the FastAPI app from the actual backend module

@pytest.fixture
def client():
    return TestClient(app)

def test_auth_register(client):
    response = client.post("/auth/register", json={"username": "testuser", "password": "testpass"})
    assert response.status_code == 201
    assert "access_token" in response.json()

def test_auth_login(client):
    response = client.post("/auth/login", json={"username": "testuser", "password": "testpass"})
    assert response.status_code == 200
    assert "access_token" in response.json()

def test_tasks_create(client):
    client.post("/auth/login", json={"username": "testuser", "password": "testpass"})
    token = response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    response = client.post("/tasks", json={"title": "Test Task", "description": "This is a test task"}, headers=headers)
    assert response.status_code == 201
    assert response.json()["title"] == "Test Task"

def test_tasks_list(client):
    client.post("/auth/login", json={"username": "testuser", "password": "testpass"})
    token = response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    response = client.get("/tasks", headers=headers)
    assert response.status_code == 200
    assert len(response.json()) > 0

def test_tasks_get(client):
    client.post("/auth/login", json={"username": "testuser", "password": "testpass"})
    token = response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    response = client.post("/tasks", json={"title": "Test Task", "description": "This is a test task"}, headers=headers)
    task_id = response.json()["id"]
    response = client.get(f"/tasks/{task_id}", headers=headers)
    assert response.status_code == 200
    assert response.json()["title"] == "Test Task"

def test_tasks_edit(client):
    client.post("/auth/login", json={"username": "testuser", "password": "testpass"})
    token = response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    response = client.post("/tasks", json={"title": "Test Task", "description": "This is a test task"}, headers=headers)
    task_id = response.json()["id"]
    response = client.put(f"/tasks/{task_id}", json={"title": "Updated Task"}, headers=headers)
    assert response.status_code == 200
    assert response.json()["title"] == "Updated Task"

def test_tasks_delete(client):
    client.post("/auth/login", json={"username": "testuser", "password": "testpass"})
    token = response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    response = client.post("/tasks", json={"title": "Test Task", "description": "This is a test task"}, headers=headers)
    task_id = response.json()["id"]
    response = client.delete(f"/tasks/{task_id}", headers=headers)
    assert response.status_code == 204

def test_admin_access(client):
    response = client.get("/admin")
    assert response.status_code == 403  # Admin access is not implemented in the provided routes