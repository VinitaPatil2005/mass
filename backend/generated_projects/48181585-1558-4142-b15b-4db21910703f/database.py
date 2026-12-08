from sqlalchemy import create_engine, Column, Integer, String, Text, UUID, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from sqlalchemy.sql.functions import gen_random_uuid

Base = declarative_base()

class User(Base):
    __tablename__ = 'users'
    id = Column(UUID, primary_key=True, default=gen_random_uuid)
    username = Column(String(50), unique=True, nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    password = Column(String(255), nullable=False)
    role = Column(String(50), default='User')
    auth_token = Column(String(255))

    tasks = relationship("Task", back_populates="assigned_to")

class Task(Base):
    __tablename__ = 'tasks'
    id = Column(UUID, primary_key=True, default=gen_random_uuid)
    title = Column(String(255), nullable=False)
    description = Column(Text)
    status = Column(String(50), default='Pending')
    assigned_to = Column(UUID, ForeignKey('users.id'))

    assigned_to_user = relationship("User", back_populates="tasks")

# Database configuration
DATABASE_URL = "postgresql://user:password@localhost:5432/mydatabase"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create tables
Base.metadata.create_all(engine)