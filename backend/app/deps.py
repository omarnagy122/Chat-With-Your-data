"""Request dependencies: one database session per request, and the signed-in user."""
from typing import Iterator, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .db import SessionLocal
from .models import User
from .security import read_access_token


def get_db() -> Iterator[Session]:
    """One session per request, closed afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Declared as a security scheme, not a plain header parameter: /docs then shows one Authorize
# button and sends the header itself. auto_error=False keeps the 401 below instead of a 403.
BEARER = HTTPBearer(auto_error=False)


def current_user(credentials: Optional[HTTPAuthorizationCredentials] = Depends(BEARER),
                 db: Session = Depends(get_db)) -> User:
    """The user behind the Bearer token; 401 when the token is missing, stale or unknown."""
    token = credentials.credentials if credentials is not None else ""
    claims = read_access_token(token) if token else None
    user = db.get(User, claims[0]) if claims else None
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="sign in again",
                            headers={"WWW-Authenticate": "Bearer"})
    if claims[1] != user.token_version:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="that token was issued before a password change",
                            headers={"WWW-Authenticate": "Bearer"})
    return user

