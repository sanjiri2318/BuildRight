from datetime import UTC, datetime, timedelta
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from ..config import settings
from ..models.db import User, get_db

bearer = HTTPBearer(auto_error=False)


def make_token(user: User) -> str:
    until = datetime.now(UTC) + timedelta(days=settings().token_days)
    return jwt.encode({"sub": user.id, "exp": until}, settings().secret, algorithm="HS256")


def current_user(cred: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    try:
        claims = jwt.decode(cred.credentials if cred else "", settings().secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Please log in again.") from None
    user = db.get(User, claims["sub"])
    if user is None:
        raise HTTPException(401, "Please log in again.")
    return user
