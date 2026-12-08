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

class Task(Base):
    __tablename__ = 'tasks'
    id = Column(UUID, primary_key=True, default=UUID().hex)
    title = Column(String(255), nullable=False)
    description = Column(Text)
    status = Column(String(50), default='Pending')
    assigned_user_id = Column(UUID, ForeignKey('users.id'))

    assigned_user = relationship("User", back_populates="tasks")

User.tasks = relationship("Task", order_by=Task.id, back_populates="assigned_user")