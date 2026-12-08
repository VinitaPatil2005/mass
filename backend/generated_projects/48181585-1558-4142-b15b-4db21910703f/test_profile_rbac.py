import pytest
from fastapi.testclient import TestClient
from your_fastapi_app import app  # Import your FastAPI app

@pytest.fixture
def client():
    return TestClient(app)

@pytest.fixture
def user_token(client):
    response = client.post("/auth/register", json={"username": "testuser", "password": "testpassword"})
    response = client.post("/auth/login", json={"username": "testuser", "password": "testpassword"})
    return response.json()["access_token"]

@pytest.fixture
def admin_token(client):
    response = client.post("/auth/register", json={"username": "adminuser", "password": "adminpassword", "role": "admin"})
    response = client.post("/auth/login", json={"username": "adminuser", "password": "adminpassword"})
    return response.json()["access_token"]

def test_register_user(client):
    response = client.post("/auth/register", json={"username": "testuser", "password": "testpassword"})
    assert response.status_code == 201

def test_login_user(client):
    response = client.post("/auth/login", json={"username": "testuser", "password": "testpassword"})
    assert response.status_code == 200

def test_access_dashboard(client, user_token):
    headers = {"Authorization": f"Bearer {user_token}"}
    response = client.get("/dashboard", headers=headers)
    assert response.status_code == 200

def test_access_admin_dashboard(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    response = client.get("/admin", headers=headers)
    assert response.status_code == 200

def test_create_task(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    response = client.post("/tasks", json={"title": "Test Task", "description": "This is a test task"}, headers=headers)
    assert response.status_code == 201

def test_retrieve_all_tasks(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    response = client.get("/tasks", headers=headers)
    assert response.status_code == 200

def test_retrieve_specific_task(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    response = client.get("/tasks/1", headers=headers)
    assert response.status_code == 200

def test_update_task(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    response = client.put("/tasks/1", json={"title": "Updated Task"}, headers=headers)
    assert response.status_code == 200

def test_delete_task(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    response = client.delete("/tasks/1", headers=headers)
    assert response.status_code == 204

def test_assign_task(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    response = client.post("/tasks/1/assign", json={"user_id": 2}, headers=headers)
    assert response.status_code == 200

def test_update_task_status(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    response = client.post("/tasks/1/status", json={"status": "completed"}, headers=headers)
    assert response.status_code == 200

def test_search_tasks(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    response = client.get("/tasks/search", params={"query": "test"}, headers=headers)
    assert response