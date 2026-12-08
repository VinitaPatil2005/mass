from sqlalchemy import Column, Integer, String, Text, Date, UUID, ForeignKey, TIMESTAMP
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()

class User(Base):
    __tablename__ = 'users'
    id = Column(UUID, primary_key=True, default=UUID().hex)
    username = Column(String(50), unique=True, nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    password = Column(String(255), nullable=False)
    role = Column(String(50), default='User')
    auth_token = Column(String(255), nullable=True)

    tasks = relationship("Task", back_populates="creator")
    assignments = relationship("Assignment", back_populates="assignee")

class Task(Base):
    __tablename__ = 'tasks'
    id = Column(UUID, primary_key=True, default=UUID().hex)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(50), nullable=False, default='Pending')
    due_date = Column(Date, nullable=True)
    creator_id = Column(UUID, ForeignKey('users.id'), nullable=False)

    creator = relationship("User", back_populates="tasks")

class Assignment(Base):
    __tablename__ = 'assignments'
    id = Column(UUID, primary_key=True, default=UUID().hex)
    task_id = Column(UUID, ForeignKey('tasks.id'), nullable=False)
    assignee_id = Column(UUID, ForeignKey('users.id'), nullable=False)
    assignment_date = Column(TIMESTAMP, nullable=False, default=TIMESTAMP())

    task = relationship("Task", back_populates="assignments")
    assignee = relationship("User", back_populates="assignments")