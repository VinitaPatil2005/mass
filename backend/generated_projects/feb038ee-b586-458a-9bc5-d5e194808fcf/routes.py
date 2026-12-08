from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext
from datetime import datetime, timedelta
from typing import Optional
from pydantic import BaseModel
from pymongo import MongoClient
from bson.objectid import ObjectId

app = FastAPI()

# Database connection
client = MongoClient("mongodb://localhost:27017/")
db = client["your_database_name"]

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# OAuth2 password bearer
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

# Token data model
class TokenData(BaseModel):
    username: Optional[str] = None

# User model
class User(BaseModel):
    email: str
    password: str

# Profile model
class Profile(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    preferences: Optional[dict] = None

# Role model
class Role(BaseModel):
    name: str

# User roles model
class UserRole(BaseModel):
    user_id: ObjectId
    role_id: ObjectId

# Token data model
class Token(BaseModel):
    access_token: str
    token_type: str

# Create user
@app.post("/users/")
async def create_user(user: User):
    hashed_password = pwd_context.hash(user.password)
    db.users.insert_one({"email": user.email, "password": hashed_password, "verified": False})
    return {"message": "User created successfully"}

# Login user
@app.post("/token/")
async def login_user(form_data: OAuth2PasswordRequestForm = Depends()):
    user = db.users.find_one({"email": form_data.username})
    if not user or not pwd_context.verify(form_data.password, user["password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=30)
    access_token = create_access_token(data={"sub": user["_id"].hex()}, expires_delta=access_token_expires)
    return {"access_token": access_token, "token_type": "bearer"}

# Get user profile
@app.get("/profiles/{user_id}")
async def get_user_profile(user_id: ObjectId, token: str = Depends(oauth2_scheme)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token", headers={"WWW-Authenticate": "Bearer"})
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token", headers={"WWW-Authenticate": "Bearer"})
    user = db.users.find_one({"_id": ObjectId(user_id)})
    profile = db.profiles.find_one({"user_id": ObjectId(user_id)})
    return {"user": user, "profile": profile}

# Update user profile
@app.put("/profiles/{user_id}")
async def update_user_profile(user_id: ObjectId, profile: Profile, token: str = Depends(oauth2_scheme)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token", headers={"WWW-Authenticate": "Bearer"})
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token", headers={"WWW-Authenticate": "Bearer"})
    db.profiles.update_one({"user_id": ObjectId(user_id)}, {"$set": profile.dict(exclude_unset=True)})
    return {"message": "Profile updated successfully"}

# Create role
@app.post("/roles/")
async def create_role(role: Role):
    db.roles.insert_one({"name": role.name})
    return {"message": "Role created successfully"}

# Assign role to user
@app.post("/user_roles/")
async def assign_role(user_role: UserRole):
    db.user_roles.insert_one(user_role.dict())
    return {"message": "Role assigned successfully"}

# Get user roles
@app.get("/user_roles/{user_id}")
async def get_user_roles(user_id: ObjectId, token: str = Depends(oauth2_scheme)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token", headers={"WWW-Authenticate": "Bearer"})
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token", headers={"WWW-Authenticate": "Bearer"})
    user_roles = db.user_roles.find({"user_id": ObjectId(user_id)})
    return {"user_roles": list(user_roles)}

# Helper function to create access token
def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt
```

Please replace `"your_database_name"` and `SECRET_KEY` with your actual database name and secret key for JWT.