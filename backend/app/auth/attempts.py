"""Slows down password guessing and mass sign-ups. Kept in the database, so it also counts when a website runs several copies of the server."""
from datetime import timedelta
from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from ..models.db import Attempt, now


def check(db: Session, key: str, most: int, minutes: int) -> None:
    since = now() - timedelta(minutes=minutes)
    if db.scalar(select(func.count()).select_from(Attempt).where(Attempt.key == key, Attempt.at > since)) >= most:
        raise HTTPException(429, "Too many tries. Please wait a few minutes and try again.")


def add(db: Session, key: str) -> None:
    db.execute(delete(Attempt).where(Attempt.at < now() - timedelta(days=1)))
    db.add(Attempt(key=key))
    db.commit()


def clear(db: Session, key: str) -> None:
    db.execute(delete(Attempt).where(Attempt.key == key))
    db.commit()
