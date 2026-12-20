"""Authentication routes: register, login, and profile inspection."""

import re
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.core.event_manager import event_manager
from backend.app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from backend.app.database.database import get_db
from backend.app.database.models import User
from backend.app.database.repositories import ConversationRepository, UserRepository
from backend.app.services.chat_service import ChatService

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

USERNAME_RE = re.compile(r"^[a-zA-Z0-9_-]{3,32}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    email: str = Field(..., min_length=5, max_length=120)
    display_name: str = Field(..., min_length=2, max_length=80)
    password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> dict:
    username = payload.username.strip().lower()
    email = payload.email.strip().lower()
    display_name = payload.display_name.strip()

    if not USERNAME_RE.match(username):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Username must be 3-32 characters using letters, numbers, underscores, or hyphens.",
        )
    if not EMAIL_RE.match(email):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid email format.",
        )
    if UserRepository.get_by_username(db, username):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already exists.")
    if UserRepository.get_by_email(db, email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered.")

    user = UserRepository.create(
        db=db,
        username=username,
        email=email,
        display_name=display_name,
        password_hash=hash_password(payload.password),
    )
    broadcast = ConversationRepository.get_or_create_global_broadcast(db, creator_id=user.id)
    ConversationRepository.ensure_member(db, broadcast.id, user.id)

    token = create_access_token(user.id, user.username)
    event_manager.publish(category="auth", message=f"New account registered: @{user.username}")
    return {"access_token": token, "token_type": "bearer", "user": ChatService.serialize_user(user)}


@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> dict:
    username = payload.username.strip().lower()
    user = UserRepository.get_by_username(db, username)
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )
    UserRepository.update_last_seen(db, user.id)
    broadcast = ConversationRepository.get_or_create_global_broadcast(db, creator_id=user.id)
    ConversationRepository.ensure_member(db, broadcast.id, user.id)

    token = create_access_token(user.id, user.username)
    event_manager.publish(category="auth", message=f"User logged in: @{user.username}")
    return {"access_token": token, "token_type": "bearer", "user": ChatService.serialize_user(user)}


@router.get("/me")
def me(current_user: User = Depends(get_current_user)) -> dict:
    return {"user": ChatService.serialize_user(current_user)}
