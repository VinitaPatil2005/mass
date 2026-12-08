import pytest
from fastapi.testclient import TestClient
from models import User
from routes import app

@pytest.fixture
def client():
    return TestClient(app)

def test_register(client):
    data = {
        "username": "testuser",
        "email": "testuser@example.com",
        "password": "testpassword"
    }
    response = client.post("/auth/register", json=data)
    assert response.status_code == 201
    assert response.json()["username"] == "testuser"
    assert response.json()["email"] == "testuser@example.com"

def test_login(client):
    data = {
        "username": "testuser",
        "password": "testpassword"
    }
    response = client.post("/auth/login", json=data)
    assert response.status_code == 200
    assert "access_token" in response.json()

def test_email_verification(client):
    # This test assumes there's a way to simulate email verification
    # For example, by sending a verification email and checking the database
    # Here, we'll just check that the endpoint exists and returns a 200 status code
    response = client.post("/auth/verify-email")
    assert response.status_code == 200