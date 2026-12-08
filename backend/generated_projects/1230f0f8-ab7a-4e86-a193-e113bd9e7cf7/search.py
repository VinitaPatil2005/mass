from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from .database import get_db
from .models import User, Task, Assignment
from .schemas import UserCreate, TaskCreate, AssignmentCreate
from .auth import get_current_user

router = APIRouter()

@router.get("/search/users", response_model=list[User])
async def search_users(
    db: Session = Depends(get_db),
    username: str = Query(None),
    email: str = Query(None),
    role: str = Query(None)
):
    query = db.query(User)
    if username:
        query = query.filter(User.username == username)
    if email:
        query = query.filter(User.email == email)
    if role:
        query = query.filter(User.role == role)
    return query.all()

@router.get("/search/tasks", response_model=list[Task])
async def search_tasks(
    db: Session = Depends(get_db),
    title: str = Query(None),
    status: str = Query(None),
    due_date: str = Query(None)
):
    query = db.query(Task)
    if title:
        query = query.filter(Task.title == title)
    if status:
        query = query.filter(Task.status == status)
    if due_date:
        query = query.filter(Task.due_date == due_date)
    return query.all()

@router.get("/search/assignments", response_model=list[Assignment])
async def search_assignments(
    db: Session = Depends(get_db),
    task_id: str = Query(None),
    user_id: str = Query(None),
    assignment_date: str = Query(None)
):
    query = db.query(Assignment)
    if task_id:
        query = query.filter(Assignment.task_id == task_id)
    if user_id:
        query = query.filter(Assignment.user_id == user_id)
    if assignment_date:
        query = query.filter(Assignment.assignment_date == assignment_date)
    return query.all()