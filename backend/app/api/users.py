"""User directory and online presence endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.core.security import get_current_user
from backend.app.core.websocket_manager import websocket_manager
from backend.app.database.database import get_db
from backend.app.database.models import User
from backend.app.database.repositories import UserRepository
from backend.app.services.chat_service import ChatService

router = APIRouter(prefix="/api/users", tags=["Users"])


@router.get("")
def list_users(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    users = UserRepository.list_all(db)
    return {
        "users": [ChatService.serialize_user(u) for u in users],
        "online_sessions": websocket_manager.get_online_sessions(),
    }


@router.get("/online")
def list_online_sessions(current_user: User = Depends(get_current_user)) -> dict:
    sessions = websocket_manager.get_online_sessions()
    return {"online_count": len(websocket_manager.get_online_user_ids()), "sessions": sessions}
