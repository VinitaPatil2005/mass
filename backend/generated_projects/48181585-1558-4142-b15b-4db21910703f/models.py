from sqlalchemy import Column, Integer, String, Text, UUID, ForeignKey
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

class Task(Base):
    __tablename__ = 'tasks'
    id = Column(UUID, primary_key=True, default=UUID().hex)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(50), default='Pending')
    assigned_to = Column(UUID, ForeignKey('users.id'), nullable=True)

    user = relationship("User", back_populates="tasks")