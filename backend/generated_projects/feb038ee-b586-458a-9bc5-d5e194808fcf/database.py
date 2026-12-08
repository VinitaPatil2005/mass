from fastapi import FastAPI
from sqlalchemy import create_engine, Column, Integer, String, Boolean, ForeignKey, ObjectId
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from pydantic import BaseModel
from typing import List

Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    _id = Column(ObjectId, primary_key=True, unique=True)
    email = Column(String, nullable=False, unique=True)
    password = Column(String, nullable=False)
    verified = Column(Boolean, nullable=False, default=False)

class Profile(Base):
    __tablename__ = "profiles"
    _id = Column(ObjectId, primary_key=True, unique=True)
    user_id = Column(ObjectId, ForeignKey("users._id"), nullable=False)
    name = Column(String, nullable=True)
    email = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    preferences = Column(ObjectId, nullable=True)

class Role(Base):
    __tablename__ = "roles"
    _id = Column(ObjectId, primary_key=True, unique=True)
    name = Column(String, nullable=False, unique=True)

class UserRole(Base):
    __tablename__ = "user_roles"
    _id = Column(ObjectId, primary_key=True, unique=True)
    user_id = Column(ObjectId, ForeignKey("users._id"), nullable=False)
    role_id = Column(ObjectId, ForeignKey("roles._id"), nullable=False)

class UserCreate(BaseModel):
    email: str
    password: str

class UserUpdate(BaseModel):
    email: str = None
    password: str = None
    verified: bool = None

class ProfileCreate(BaseModel):
    user_id: str
    name: str = None
    email: str = None
    phone: str = None
    preferences: dict = None

class RoleCreate(BaseModel):
    name: str

class UserRoleCreate(BaseModel):
    user_id: str
    role_id: str

app = FastAPI()

# Database connection
engine = create_engine('mongodb://localhost:27017/your_database_name')
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Dependency to get the database session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Example route to create a user
@app.post("/users/", response_model=User)
async def create_user(user: UserCreate, db: SessionLocal = Depends(get_db)):
    db_user = User(email=user.email, password=user.password, verified=user.verified)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

# Example route to get a user by email
@app.get("/users/{user_id}", response_model=User)
async def read_user(user_id: str, db: SessionLocal = Depends(get_db)):
    db_user = db.query(User).filter(User._id == ObjectId(user_id)).first()
    if db_user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return db_user

# Example route to update a user
@app.put("/users/{user_id}", response_model=User)
async def update_user(user_id: str, user: UserUpdate, db: SessionLocal = Depends(get_db)):
    db_user = db.query(User).filter(User._id == ObjectId(user_id)).first()
    if db_user is None:
        raise HTTPException(status_code=404, detail="User not found")
    for key, value in user.dict(exclude_unset=True).items():
        setattr(db_user, key, value)
    db.commit()
    db.refresh(db_user)
    return db_user

# Example route to delete a user
@app.delete("/users/{user_id}")
async def delete_user(user_id: str, db: SessionLocal = Depends(get_db)):
    db_user = db.query(User).filter(User._id == ObjectId(user_id)).first()
    if db_user is None:
        raise HTTPException(status_code=404, detail="User not found")
    db.delete(db_user)
    db.commit()
    return {"message": "User deleted"}