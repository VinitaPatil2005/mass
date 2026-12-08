from fastapi import FastAPI
from sqlalchemy import create_engine, Column, Integer, String, Text, Date, UUID, ForeignKey, TIMESTAMP
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.sql.functions import gen_random_uuid

Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    id = Column(UUID, primary_key=True, default=gen_random_uuid)
    username = Column(String(50), unique=True, nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    password = Column(String(255), nullable=False)
    role = Column(String(50), default="User")
    auth_token = Column(String(255), nullable=True)

class Task(Base):
    __tablename__ = "tasks"
    id = Column(UUID, primary_key=True, default=gen_random_uuid)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(50), nullable=False, default="Pending")
    due_date = Column(Date, nullable=True)
    creator_id = Column(UUID, ForeignKey("users.id"), nullable=False)

class Assignment(Base):
    __tablename__ = "assignments"
    id = Column(UUID, primary_key=True, default=gen_random_uuid)
    task_id = Column(UUID, ForeignKey("tasks.id"), nullable=False)
    assignee_id = Column(UUID, ForeignKey("users.id"), nullable=False)
    assignment_date = Column(TIMESTAMP, nullable=False, default=TIMESTAMP.now())

def create_database_engine():
    database_url = "postgresql://username:password@localhost:5432/database_name"
    engine = create_engine(database_url)
    Base.metadata.create_all(engine)
    return engine

def get_db():
    engine = create_database_engine()
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

app = FastAPI()

@app.on_event("startup")
async def startup():
    engine = create_database_engine()
    Base.metadata.create_all(engine)