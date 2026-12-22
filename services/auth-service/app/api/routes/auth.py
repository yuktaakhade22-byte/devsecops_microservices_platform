"""Registration, login, and the current-user endpoint."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.security import create_access_token, dummy_password_hash, hash_password, verify_password
from app.db.session import get_db
from app.metrics import LOGIN_ATTEMPTS, REGISTRATIONS
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserResponse

logger = logging.getLogger(__name__)
router = APIRouter()

def _invalid_credentials() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid email or password",
        headers={"WWW-Authenticate": "Bearer"},
    )


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, db: Annotated[Session, Depends(get_db)]) -> User:
    existing = db.scalar(select(User).where(User.email == body.email))
    if existing is not None:
        REGISTRATIONS.labels(result="duplicate").inc()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")

    user = User(email=body.email, password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        REGISTRATIONS.labels(result="duplicate").inc()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered") from None

    db.refresh(user)
    REGISTRATIONS.labels(result="success").inc()
    logger.info("user_registered", extra={"user_id": str(user.id)})
    return user


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: Annotated[Session, Depends(get_db)]) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == body.email))
    password_hash = user.password_hash if user is not None else dummy_password_hash()
    password_matches = verify_password(body.password, password_hash)

    if user is None or not password_matches or not user.is_active:
        LOGIN_ATTEMPTS.labels(result="failure").inc()
        raise _invalid_credentials()

    settings = get_settings()
    LOGIN_ATTEMPTS.labels(result="success").inc()
    logger.info("user_logged_in", extra={"user_id": str(user.id)})
    return TokenResponse(
        access_token=create_access_token(str(user.id)),
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.get("/me", response_model=UserResponse)
def me(current_user: Annotated[User, Depends(get_current_user)]) -> User:
    return current_user
