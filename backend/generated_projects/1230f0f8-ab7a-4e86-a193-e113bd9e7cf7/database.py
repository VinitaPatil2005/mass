from sqlalchemy import create_engine, Column, Integer, String, Text, Date, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from sqlalchemy.dialects.postgresql import UUID
from uuid import uuid4

Base = declarative_base()

class User(Base):
    __tablename__ = 'users'
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4, unique=True)
    username = Column(String(50), unique=True, nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    password = Column(String(255), nullable=False)
    role = Column(String(50), default='User')
    auth_token = Column(String(255))

    tasks = relationship("Task", back_populates="creator")
    assignments = relationship("Assignment", back_populates="user")

class Task(Base):
    __tablename__ = 'tasks'
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4, unique=True)
    title = Column(String(255), nullable=False)
    description = Column(Text)
    status = Column(String(50), default='pending')
    due_date = Column(Date)
    creator_id = Column(UUID(as_uuid=True), ForeignKey('users.id'))

    creator = relationship("User", back_populates="tasks")

class Assignment(Base):
    __tablename__ = 'assignments'
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4, unique=True)
    task_id = Column(UUID(as_uuid=True), ForeignKey('tasks.id'))
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id'))
    assignment_date = Column(Date)

    task = relationship("Task", back_populates="assignments")
    user = relationship("User", back_populates="assignments")

def create_database_engine(database_url):
    return create_engine(database_url)

def create_session(engine):
    Session = sessionmaker(bind=engine)
    return Session()

def create_tables(engine):
    Base.metadata.create_all(engine)