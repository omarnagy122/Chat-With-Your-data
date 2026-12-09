"""Sign-up, sign-in, sign-out, a fresh access token from a refresh token, and a forgotten password."""
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import mailer
from ..config import PASSWORD_RESET_TTL_SECONDS, REFRESH_TOKEN_TTL_SECONDS, settings
from ..deps import get_db
from ..models import PasswordResetToken
from ..models import Session as SessionRow
from ..models import User
from ..schemas import (DetailResponse, EmailRequest, ForgotPasswordResponse, LoginRequest,
                       LogoutRequest, RefreshRequest, RegisterRequest, ResetPasswordRequest,
                       TokenResponse)
from ..security import (hash_password, hash_token, issue_access_token, new_refresh_token,
                        new_reset_token, verify_password)

router = APIRouter(prefix="/auth", tags=["auth"])

log = logging.getLogger("app.auth")

# One answer for an address with an account and one without, so the endpoint cannot be used to ask
# whether an address is registered.
FORGOT_DETAIL = "if that address has an account, a reset link is on its way"
# One answer for every reason a reset link does not work: unknown, expired, already used, closed account.
BAD_TOKEN_DETAIL = "that reset link is invalid or has expired; ask for a new one"


def _user_by_email(db: Session, email: str) -> Optional[User]:
    """The account for an address, or None."""
    return db.execute(select(User).where(User.email == email)).scalar_one_or_none()


def _aware(moment: datetime) -> datetime:
    """The same instant as UTC-aware; SQLite hands back naive datetimes."""
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _start_session(db: Session, user: User, user_agent: str) -> TokenResponse:
    """Store one refresh session and return both tokens."""
    token = new_refresh_token()
    now = datetime.now(timezone.utc)
    db.add(SessionRow(user_id=user.id, refresh_hash=hash_token(token),
                      token_version=user.token_version,
                      expires_at=now + timedelta(seconds=REFRESH_TOKEN_TTL_SECONDS),
                      user_agent=user_agent or None))
    db.commit()
    return TokenResponse(access_token=issue_access_token(user.id, user.token_version),
                        refresh_token=token)


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=DetailResponse)
def register(body: RegisterRequest, db: Session = Depends(get_db)) -> DetailResponse:
    """Create an active account. There is no verification step: sign in straight away."""
    if _user_by_email(db, body.email) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="that email already has an account")
    user = User(email=body.email, password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:  # another signup took the address in the same instant
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="that email already has an account") from exc
    return DetailResponse(detail="account created; sign in")


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, user_agent: str = Header(default=""),
          db: Session = Depends(get_db)) -> TokenResponse:
    """Exchange credentials for an access token and a refresh session."""
    user = _user_by_email(db, body.email)
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="email or password is wrong")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="this account is closed")
    return _start_session(db, user, user_agent)


@router.post("/refresh", response_model=TokenResponse)
def refresh(body: RefreshRequest, user_agent: str = Header(default=""),
            db: Session = Depends(get_db)) -> TokenResponse:
    """Exchange a live refresh token for a new access token, rotating the refresh token."""
    row = db.execute(select(SessionRow).where(
        SessionRow.refresh_hash == hash_token(body.refresh_token))).scalar_one_or_none()
    user = db.get(User, row.user_id) if row is not None else None
    if row is None or user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="sign in again")
    if row.revoked_at is not None or row.token_version != user.token_version:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="that session was ended; sign in again")
    if _aware(row.expires_at) <= datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="that session has expired; sign in again")
    row.revoked_at = datetime.now(timezone.utc)
    db.commit()
    return _start_session(db, user, user_agent or row.user_agent or "")


@router.post("/logout", response_model=DetailResponse)
def logout(body: LogoutRequest, db: Session = Depends(get_db)) -> DetailResponse:
    """Revoke one refresh session."""
    row = db.execute(select(SessionRow).where(
        SessionRow.refresh_hash == hash_token(body.refresh_token))).scalar_one_or_none()
    if row is not None and row.revoked_at is None:
        row.revoked_at = datetime.now(timezone.utc)
        db.commit()
    return DetailResponse(detail="signed out")


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(body: EmailRequest, db: Session = Depends(get_db)) -> ForgotPasswordResponse:
    """Start a password reset, and answer the same way whatever the address is.

    One live link per account: asking again drops the earlier token, so only the newest mail works.
    The token itself is never stored, only its SHA-256.
    """
    user = _user_by_email(db, body.email)
    link = None
    if user is not None and user.is_active:
        token = new_reset_token()
        db.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id == user.id))
        db.add(PasswordResetToken(
            user_id=user.id, token_hash=hash_token(token),
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=PASSWORD_RESET_TTL_SECONDS)))
        db.commit()
        link = mailer.reset_url(token)
        try:
            mailer.mailer().send_password_reset(user.email, link, PASSWORD_RESET_TTL_SECONDS // 60)
        except Exception:  # a sender that cannot send must not change the answer below
            log.exception("the password reset mail could not be sent to %s", user.email)
    # The link comes back only in the one configuration that has no mailbox and is not production:
    # a console sender with DEBUG on. Anything else, including a deployment, gets the plain answer.
    dev_link = link if settings.debug and settings.email_sender == "console" else None
    return ForgotPasswordResponse(detail=FORGOT_DETAIL, reset_url=dev_link)


@router.post("/reset-password", response_model=DetailResponse)
def reset_password(body: ResetPasswordRequest,
                   db: Session = Depends(get_db)) -> DetailResponse:
    """Set a new password from a reset token, then end every session the account had.

    Bumping `users.token_version` refuses every access token issued before now, and every refresh
    session is revoked: a reset is also the way to throw out a session someone else holds.
    """
    row = db.execute(select(PasswordResetToken).where(
        PasswordResetToken.token_hash == hash_token(body.token))).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=BAD_TOKEN_DETAIL)
    now = datetime.now(timezone.utc)
    user = db.get(User, row.user_id)
    if _aware(row.expires_at) <= now or user is None or not user.is_active:
        db.delete(row)
        db.commit()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=BAD_TOKEN_DETAIL)
    user.password_hash = hash_password(body.password)
    user.token_version += 1
    db.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id == user.id))
    db.execute(update(SessionRow)
               .where(SessionRow.user_id == user.id, SessionRow.revoked_at.is_(None))
               .values(revoked_at=now))
    db.commit()
    return DetailResponse(detail="password changed; sign in with the new one")
