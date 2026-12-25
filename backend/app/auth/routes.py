from hashlib import sha256
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..config import settings
from ..models.db import User, get_db
from . import attempts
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


class Leave(BaseModel):
    password: str = Field(max_length=200)


class Language(BaseModel):
    language: Lang


def _key(email: str) -> str:
    return "login " + sha256(email.lower().encode()).hexdigest()


def _out(user: User) -> dict:
    return {"token": make_token(user), "email": user.email, "language": user.language}


@router.post("/signup", status_code=201)
def signup(body: Signup, db: Session = Depends(get_db)):
    attempts.check(db, "signup", settings().signups_per_hour, 60)
    user = User(email=body.email.lower(), password_hash=hash_password(body.password), language=body.language)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "An account with this email already exists.") from None
    attempts.add(db, "signup")
    return _out(user)


@router.post("/login")
def login(body: Login, db: Session = Depends(get_db)):
    key = _key(body.email)
    attempts.check(db, key, 10, 15)
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not verify(body.password, user.password_hash if user else DUMMY) or user is None:
        attempts.add(db, key)
        raise HTTPException(401, "The email or password is not right.")
    attempts.clear(db, key)
    return _out(user)


@router.post("/delete-account", status_code=204)
def delete_account(body: Leave, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Removes the account with every house in it."""
    key = _key(user.email)
    attempts.check(db, key, 10, 15)
    if not verify(body.password, user.password_hash):
        attempts.add(db, key)
        raise HTTPException(403, "The password is not right.")
    db.delete(user)
    db.commit()


@router.put("/language")
def language(body: Language, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.language = body.language
    db.commit()
    return {"language": user.language}
