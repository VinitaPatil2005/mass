import pytest
from fastapi.testclient import TestClient
from models import User, Task
from routes import app

@pytest.fixture
def client():
    return TestClient(app)

@pytest.fixture
def user(client):
    response = client.post("/auth/register", json={"username": "testuser", "password": "testpassword"})
    assert response.status_code == 201
    return User(**response.json())

@pytest.fixture
def admin_user(client):
    response = client.post("/auth/register", json={"username": "adminuser", "password": "adminpassword", "is_admin": True})
    assert response.status_code == 201
    return User(**response.json())

@pytest.fixture
def task(client, user):
    response = client.post("/tasks", json={"title": "Test Task", "description": "This is a test task", "user_id": user.id})
    assert response.status_code == 201
    return Task(**response.json())

def test_register_user(client):
    response = client.post("/auth/register", json={"username": "testuser", "password": "testpassword"})
    assert response.status_code == 201

def test_login_user(client):
    response = client.post("/auth/login", json={"username": "testuser", "password": "testpassword"})
    assert response.status_code == 200
    assert "access_token" in response.json()

def test_create_task(client, user):
    response = client.post("/tasks", json={"title": "Test Task", "description": "This is a test task", "user_id": user.id})
    assert response.status_code == 201

def test_list_tasks(client, user):
    response = client.get("/tasks")
    assert response.status_code == 200
    assert len(response.json()) > 0

def test_get_task(client, task):
    response = client.get(f"/tasks/{task.id}")
    assert response.status_code == 200
    assert response.json()["title"] == "Test Task"

def test_edit_task(client, task):
    response = client.put(f"/tasks/{task.id}", json={"title": "Updated Task"})
    assert response.status_code == 200
    assert response.json()["title"] == "Updated Task"

def test_delete_task(client, task):
    response = client.delete(f"/tasks/{task.id}")
    assert response.status_code == 204

def test_access_admin_dashboard(client, admin_user):
    response = client.get("/admin")
    assert response.status_code == 200
    assert response.json()["message"] == "Access granted"