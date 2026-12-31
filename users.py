from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, HTTPException, Depends, Header
from pydantic import BaseModel, Field, EmailStr
from pwdlib import PasswordHash
from sqlalchemy import select

from database import get_session
from models import UserModel
from secret import ALGORITHM, SECRET_KEY

password_hash = PasswordHash.recommended()
user_router = APIRouter()


class Registration(BaseModel):
    email: EmailStr = Field(min_length=5, max_length=200)
    password: str = Field(min_length=5, max_length=200)

@user_router.post("/register", status_code=201)
def register(data: Registration, session = Depends(get_session)):
    print("REGISTER DATABASE:", session.get_bind().url)
    email = data.email
    password = data.password

    existing_email = session.scalar(select(UserModel).where(UserModel.email == email))
    if existing_email is not None:
        raise HTTPException(status_code=409, detail="Email already registered")

    hashed_password = password_hash.hash(password)
    session.add(UserModel(email=email, hashed_password=hashed_password))
    session.commit()
    return {"message": "User created successfully"}

def create_access_token(user_id):
    payload = {
        "sub" : str(user_id),
        "exp" : datetime.now(timezone.utc) + timedelta(hours=2)
    }
    return \
        {
            "message" : "Login successful",
            "access_token" : jwt.encode(payload, key=SECRET_KEY, algorithm=ALGORITHM),
        }

@user_router.post("/login", status_code=200)
def login(data: Registration, session = Depends(get_session)):
    print("LOGIN DATABASE:", session.get_bind().url)
    email = data.email
    password = data.password

    existing_email = session.scalar(select(UserModel).where(UserModel.email == email))
    if existing_email is None:
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    is_correct_password = password_hash.verify(password, existing_email.hashed_password)
    if not is_correct_password:
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    return create_access_token(existing_email.id)

def verify_access_token(token):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Signature expired. Please log in again")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token. Please log in again")
    return payload

def verify_current_user(authorization : str | None = Header(default=None), session = Depends(get_session)):
    if authorization is None:
        raise HTTPException(status_code=401, detail="Invalid header. Please try again")
    if not authorization.startswith('Bearer ') or len(authorization.split()) != 2:
        raise HTTPException(status_code=401, detail="Invalid header. Please try again")
    token = authorization.split()[1]
    user_id = int(verify_access_token(token)["sub"])
    existing_user = session.get(UserModel, user_id)
    if existing_user is None:
        raise HTTPException(status_code=401, detail="No such user")
    return existing_user

@user_router.get("/me")
def get_me(user = Depends(verify_current_user)):
    return {
        "id": user.id,
        "email": user.email,
        "role": user.role
    }