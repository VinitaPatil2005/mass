from fastapi import FastAPI
from pydantic import BaseModel
from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, ObjectId
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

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
    preferences = Column(String, nullable=True)

class Role(Base):
    __tablename__ = "roles"
    _id = Column(ObjectId, primary_key=True, unique=True)
    name = Column(String, nullable=False, unique=True)

class UserRole(Base):
    __tablename__ = "user_roles"
    _id = Column(ObjectId, primary_key=True, unique=True)
    user_id = Column(ObjectId, ForeignKey("users._id"), nullable=False)
    role_id = Column(ObjectId, ForeignKey("roles._id"), nullable=False)