from sqlalchemy import Column, Integer, String, Date, ForeignKey, UUID
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy.sql.functions import gen_random_uuid

Base = declarative_base()

class User(Base):
    __tablename__ = 'users'
    id = Column(UUID, primary_key=True, default=gen_random_uuid, unique=True)
    email = Column(String(255), unique=True, nullable=False)
    password = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False, default='User')
    auth_token = Column(String(255), nullable=True)

    tasks = relationship("Task", back_populates="user")

class Task(Base):
    __tablename__ = 'tasks'
    id = Column(UUID, primary_key=True, default=gen_random_uuid, unique=True)
    title = Column(String(255), nullable=False)
    description = Column(String, nullable=True)
    due_date = Column(Date, nullable=True)
    status = Column(String(50), nullable=False, default='Pending')
    user_id = Column(UUID, ForeignKey('users.id'), nullable=False)

    user = relationship("User", back_populates="tasks")