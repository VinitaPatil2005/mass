import pytest
from fastapi.testclient import TestClient
from your_fastapi_app import app  # Import your FastAPI app module

@pytest.fixture
def client():
    return TestClient(app)

def test_register_user(client):
    response = client.post("/auth/register", json={"username": "testuser", "password": "testpassword"})
    assert response.status_code == 201
    assert "token" in response.json()

def test_retrieve_profile(client):
    # Assuming you have a token from the previous test
    token = "your_token_here"
    headers = {"Authorization": f"Bearer {token}"}
    response = client.get("/profile", headers=headers)
    assert response.status_code == 200
    assert "username" in response.json()

def test_login_user(client):
    response = client.post("/auth/login", json={"username": "testuser", "password": "testpassword"})
    assert response.status_code == 200
    assert "token" in response.json()

def test_create_role(client):
    # Assuming you have a token from the previous test
    token = "your_token_here"
    headers = {"Authorization": f"Bearer {token}"}
    response = client.post("/admin/role", json={"name": "admin"}, headers=headers)
    assert response.status_code == 201
    assert "name" in response.json()

def test_retrieve_roles(client):
    # Assuming you have a token from the previous test
    token = "your_token_here"
    headers = {"Authorization": f"Bearer {token}"}
    response = client.get("/admin/roles", headers=headers)
    assert response.status_code == 200
    assert "roles" in response.json()

def test_assign_role_to_user(client):
    # Assuming you have a token from the previous test
    token = "your_token_here"
    headers = {"Authorization": f"Bearer {token}"}
    response = client.post("/admin/user-role", json={"user_id": 1, "role_id": 1}, headers=headers)
    assert response.status_code == 201
    assert "user_id" in response.json()

def test_retrieve_user_roles(client):
    # Assuming you have a token from the previous test
    token = "your_token_here"
    headers = {"Authorization": f"Bearer {token}"}
    response = client.get("/admin/user-roles", headers=headers)
    assert response.status_code == 200
    assert "user_roles" in response.json()