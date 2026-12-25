from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..models.db import User, get_db
from .hashing import DUMMY, hash_password, verify
from .jwt import current_user, make_token

router = APIRouter(prefix="/auth", tags=["auth"])
Lang = Literal["en", "ta"]


class Signup(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)
    language: Lang = "en"


class Login(BaseModel):
    email: EmailStr
    password: str = Field(max_length=200)


class Language(BaseModel):
    language: Lang


def _out(user: User) -> dict:
    return {"token": make_token(user), "email": user.email, "language": user.language}


@router.post("/signup", status_code=201)
def signup(body: Signup, db: Session = Depends(get_db)):
    user = User(email=body.email.lower(), password_hash=hash_password(body.password), language=body.language)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "An account with this email already exists.") from None
    return _out(user)


@router.post("/login")
def login(body: Login, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not verify(body.password, user.password_hash if user else DUMMY) or user is None:
        raise HTTPException(401, "The email or password is not right.")
    return _out(user)


@router.put("/language")
def language(body: Language, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.language = body.language
    db.commit()
    return {"language": user.language}
