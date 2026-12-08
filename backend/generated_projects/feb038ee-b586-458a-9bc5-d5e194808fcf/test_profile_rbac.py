import pytest
from fastapi.testclient import TestClient
from models import User
from database import engine
from sqlalchemy.orm import sessionmaker
from routes import app

# Create a sessionmaker bound to the test database
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture
def client():
    # Drop all tables and recreate them
    with engine.connect() as conn:
        conn.execute("DROP TABLE IF EXISTS users")
        conn.execute("CREATE TABLE users (id SERIAL PRIMARY KEY, username VARCHAR(255) NOT NULL, email VARCHAR(255) NOT NULL, password VARCHAR(255) NOT NULL)")
    
    # Create a new session
    db = SessionLocal()
    yield TestClient(app, base_url="http://testserver")
    db.close()
    # Drop all tables again
    with engine.connect() as conn:
        conn.execute("DROP TABLE IF EXISTS users")

@pytest.fixture
def user():
    db = SessionLocal()
    user = User(username="testuser", email="testuser@example.com", password="testpassword")
    db.add(user)
    db.commit()
    db.refresh(user)
    yield user
    db.delete(user)
    db.commit()

def test_register_user(client):
    response = client.post("/auth/register", json={"username": "newuser", "email": "newuser@example.com", "password": "newpassword"})
    assert response.status_code == 201
    assert response.json() == {"message": "User registered successfully"}

def test_get_profile(client, user):
    client.post("/auth/login", json={"username": user.username, "password": user.password})
    response = client.get("/profile")
    assert response.status_code == 200
    assert response.json() == {"username": user.username, "email": user.email}

def test_update_profile(client, user):
    client.post("/auth/login", json={"username": user.username, "password": user.password})
    response = client.put("/profile", json={"username": "updateduser", "email": "updateduser@example.com"})
    assert response.status_code == 200
    assert response.json() == {"message": "Profile updated successfully"}