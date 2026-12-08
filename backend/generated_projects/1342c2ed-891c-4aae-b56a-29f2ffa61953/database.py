from sqlalchemy import create_engine, Column, Integer, String, Boolean, TIMESTAMP, JSONB, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.dialects.postgresql import UUID
from uuid import uuid4

Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4, unique=True)
    email = Column(String(255), nullable=False, unique=True)
    password = Column(String(255), nullable=False)
    verified = Column(Boolean, nullable=False, default=False)
    created_at = Column(TIMESTAMP, nullable=False, default=TIMESTAMP.now())

class Role(Base):
    __tablename__ = "roles"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4, unique=True)
    name = Column(String(255), nullable=False, unique=True)
    permissions = Column(JSONB, nullable=False, default={})
    created_at = Column(TIMESTAMP, nullable=False, default=TIMESTAMP.now())

class UserRole(Base):
    __tablename__ = "user_roles"
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    role_id = Column(UUID(as_uuid=True), ForeignKey("roles.id"), nullable=False)
    created_at = Column(TIMESTAMP, nullable=False, default=TIMESTAMP.now())

def create_database_engine(database_url):
    return create_engine(database_url)

def create_sessionmaker(engine):
    return sessionmaker(bind=engine)

def get_db(database_url):
    engine = create_database_engine(database_url)
    Session = create_sessionmaker(engine)
    db = Session()
    try:
        yield db
    finally:
        db.close()