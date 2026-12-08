import pytest
from fastapi.testclient import TestClient
from routes import app  # Adjust the import path as needed

@pytest.fixture
def client():
    return TestClient(app)

def test_auth_register(client):
    response = client.post("/auth/register", json={"username": "testuser", "password": "testpass"})
    assert response.status_code == 201
    assert "token" in response.json()

def test_auth_login(client):
    response = client.post("/auth/login", json={"username": "testuser", "password": "testpass"})
    assert response.status_code == 200
    assert "token" in response.json()

def test_dashboard(client):
    response = client.get("/dashboard")
    assert response.status_code == 200
    assert response.json() == {"message": "Welcome to the user dashboard"}

def test_admin_dashboard(client):
    response = client.get("/admin/dashboard")
    assert response.status_code == 200
    assert response.json() == {"message": "Welcome to the admin dashboard"}

def test_tasks_create(client):
    token = client.post("/auth/login", json={"username": "testuser", "password": "testpass"}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    response = client.post("/tasks", json={"title": "Test Task", "description": "This is a test task"}, headers=headers)
    assert response.status_code == 201
    assert response.json() == {"id": 1, "title": "Test Task", "description": "This is a test task"}

def test_tasks_retrieve_all(client):
    token = client.post("/auth/login", json={"username": "testuser", "password": "testpass"}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    response = client.get("/tasks", headers=headers)
    assert response.status_code == 200
    assert len(response.json()) > 0

def test_tasks_retrieve_specific(client):
    token = client.post("/auth/login", json={"username": "testuser", "password": "testpass"}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    response = client.get("/tasks/1", headers=headers)
    assert response.status_code == 200
    assert response.json() == {"id": 1, "title": "Test Task", "description": "This is a test task"}

def test_tasks_update(client):
    token = client.post("/auth/login", json={"username": "testuser", "password": "testpass"}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    response = client.put("/tasks/1", json={"title": "Updated Task", "description": "This is an updated task"}, headers=headers)
    assert response.status_code == 200
    assert response.json() == {"id": 1, "title": "Updated Task", "description": "This is an updated task"}

def test_tasks_delete(client):
    token = client.post("/auth/login", json={"username": "testuser", "password": "testpass"}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    response = client.delete("/tasks/1", headers=headers)
    assert response.status_code == 204

def test_tasks_assign(client):
    token = client.post("/auth/login", json={"username": "testuser", "password": "testpass"}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    response = client.post