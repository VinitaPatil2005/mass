import pytest
from fastapi.testclient import TestClient
from models import User
from database import engine
from sqlalchemy.orm import sessionmaker
from auth import create_access_token

@pytest.fixture
def client():
    from routes import app
    client = TestClient(app)
    yield client
    engine.dispose()

@pytest.fixture
def session():
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()
    yield db
    db.close()

def test_register(client, session):
    user_data = {
        "email": "test@example.com",
        "password": "password123"
    }
    response = client.post("/auth/register", json=user_data)
    assert response.status_code == 201
    assert response.json()["email"] == user_data["email"]

def test_login(client, session):
    user_data = {
        "email": "test@example.com",
        "password": "password123"
    }
    response = client.post("/auth/register", json=user_data)
    assert response.status_code == 201

    login_data = {
        "email": "test@example.com",
        "password": "password123"
    }
    response = client.post("/auth/login", json=login_data)
    assert response.status_code == 200
    assert "access_token" in response.json()

def test_email_verification(client, session):
    user_data = {
        "email": "test@example.com",
        "password": "password123"
    }
    response = client.post("/auth/register", json=user_data)
    assert response.status_code == 201

    # Assuming there's a function to verify email in the auth module
    # For demonstration, let's assume it's a simple check
    def verify_email(email):
        return email == "test@example.com"

    # Simulate email verification
    if verify_email(user_data["email"]):
        response = client.post("/auth/verify-email", json={"email": user_data["email"]})
        assert response.status_code == 200
        assert response.json()["message"] == "Email verified successfully"
    else:
        assert False, "Email verification failed"

def test_profile_retrieval(client, session):
    user_data = {
        "email": "test@example.com",
        "password": "password123"
    }
    response = client.post("/auth/register", json=user_data)
    assert response.status_code == 201

    # Assuming there's a function to get user profile in the auth module
    # For demonstration, let's assume it's a simple check
    def get_user_profile(email):
        return User(email=email)

    # Simulate user profile retrieval
    user = get_user_profile(user_data["email"])
    response = client.get("/profile")
    assert response.status_code == 200
    assert response.json() == user.dict()

def test_profile_update(client, session):
    user_data = {
        "email": "test@example.com",
        "password": "password123"
    }
    response = client.post("/auth/register", json=user_data)
    assert response.status_code == 201

    # Assuming there's a function to update user profile in the auth module
    # For demonstration, let's assume it's a simple check
    def update_user_profile(email, new_data):
        return User(email=email, **new_data)

    # Simulate user profile update
    new_user_data = {
        "email": "newtest@example.com",
        "password": "newpassword123"
    }
    user = update_user_profile(user_data["email"], new_user_data)
    response = client.put("/profile", json=user_data)
    assert response.status_code == 200
    assert response.json() == user.dict()