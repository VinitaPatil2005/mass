from sqlalchemy import create_engine, Column, Integer, String, Text, UUID, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.sql.functions import gen_random_uuid

Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    id = Column(UUID, primary_key=True, default=gen_random_uuid, unique=True)
    username = Column(String(50), unique=True, nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    password = Column(String(255), nullable=False)
    role = Column(String(50), default="User")

class Task(Base):
    __tablename__ = "tasks"
    id = Column(UUID, primary_key=True, default=gen_random_uuid, unique=True)
    title = Column(String(255), nullable=False)
    description = Column(Text)
    status = Column(String(50), default="Pending")
    assigned_user_id = Column(UUID, ForeignKey("users.id"))

def create_engine_and_session(database_type, database_url):
    engine = create_engine(database_url)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    return Session()

def get_session():
    # This function should be used to get a session for database operations
    # It should be decorated with @app.get("/session") or similar
    pass