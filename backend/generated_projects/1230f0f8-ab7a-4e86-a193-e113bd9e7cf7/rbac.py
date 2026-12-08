from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from . import models, schemas, database

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(database.get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    token_data = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    user_id: str = token_data.get("sub")
    if user_id is None:
        raise credentials_exception
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if user is None:
        raise credentials_exception
    return user

def get_current_active_user(current_user: models.User = Depends(get_current_user)):
    if current_user.disabled:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Inactive user")
    return current_user

def check_user_role(user: models.User, required_role: str):
    if user.role != required_role:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")

def check_task_assignment(user: models.User, task_id: str):
    assignments = db.query(models.Assignments).filter(models.Assignments.user_id == user.id, models.Assignments.task_id == task_id).all()
    if not assignments:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is not assigned to this task")

def check_task_creator(user: models.User, task_id: str):
    task = db.query(models.Tasks).filter(models.Tasks.id == task_id).first()
    if task.creator_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is not the creator of this task")