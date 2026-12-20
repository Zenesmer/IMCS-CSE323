"""Chat conversations, history, pipeline stats, and WebSocket endpoints."""

import asyncio
from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.core.event_manager import event_manager
from backend.app.core.security import decode_access_token, get_current_user
from backend.app.core.websocket_manager import websocket_manager
from backend.app.database.database import SessionLocal, get_db
from backend.app.database.models import User
from backend.app.database.repositories import ConversationRepository, UserRepository
from backend.app.services.chat_service import ChatService
from backend.app.services.message_queue import message_queue_pipeline

router = APIRouter(tags=["Communication & Chat"])


class PrivateConversationRequest(BaseModel):
    target_user_id: int = Field(..., gt=0)


class GroupConversationRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    member_ids: list[int] = Field(default_factory=list)


class SendMessageRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=4000)


class PipelineConfigRequest(BaseModel):
    capacity: int | None = Field(default=None, ge=1, le=500)
    worker_count: int | None = Field(default=None, ge=1, le=16)


@router.get("/api/conversations")
def list_my_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    ConversationRepository.get_or_create_global_broadcast(db, creator_id=current_user.id)
    convs = ConversationRepository.list_for_user(db, current_user.id)
    groups = ConversationRepository.list_public_groups(db)
    return {
        "conversations": [ChatService.serialize_conversation(c, current_user.id) for c in convs],
        "available_groups": [ChatService.serialize_conversation(g, current_user.id) for g in groups],
    }


@router.post("/api/conversations/private")
def open_private_conversation(
    payload: PrivateConversationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        conv = ChatService.start_private_chat(db, current_user, payload.target_user_id)
        return {"conversation": conv}
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/api/conversations/group", status_code=status.HTTP_201_CREATED)
def create_group_conversation(
    payload: GroupConversationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    valid_members = [
        uid for uid in payload.member_ids if UserRepository.get_by_id(db, uid) is not None
    ]
    conv = ConversationRepository.create_conversation(
        db=db,
        name=payload.name.strip(),
        conv_type="group",
        created_by=current_user.id,
        member_ids=valid_members,
    )
    event_manager.publish(
        category="chat",
        message=f"Group '{conv.name}' created by @{current_user.username}.",
    )
    return {"conversation": ChatService.serialize_conversation(conv, current_user.id)}


@router.post("/api/conversations/{conversation_id}/join")
def join_group_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    conv = ConversationRepository.get_by_id(db, conversation_id)
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    if conv.conv_type == "private":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot self-join another user's private conversation.",
        )
    ConversationRepository.ensure_member(db, conversation_id, current_user.id)
    updated = ConversationRepository.get_by_id(db, conversation_id)
    return {"conversation": ChatService.serialize_conversation(updated, current_user.id)}  # type: ignore[arg-type]


@router.get("/api/conversations/{conversation_id}/messages")
def get_conversation_messages(
    conversation_id: int,
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        messages = ChatService.get_history(db, current_user.id, conversation_id, limit=limit)
        return {"messages": messages}
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.post("/api/conversations/{conversation_id}/messages")
async def post_conversation_message(
    conversation_id: int,
    payload: SendMessageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        # Execute blocking bounded-queue handoff outside the FastAPI event loop
        result = await asyncio.to_thread(
            ChatService.send_message,
            db,
            current_user,
            conversation_id,
            payload.content,
        )
        return {"message": result}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except OverflowError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    except TimeoutError as exc:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(exc)) from exc


@router.get("/api/chat/pipeline/stats")
def get_pipeline_stats() -> dict:
    return message_queue_pipeline.get_stats()


@router.post("/api/chat/pipeline/reconfigure")
def reconfigure_pipeline(
    payload: PipelineConfigRequest,
    current_user: User = Depends(get_current_user),
) -> dict:
    stats = message_queue_pipeline.reconfigure(
        capacity=payload.capacity,
        worker_count=payload.worker_count,
    )
    return stats


@router.websocket("/ws/chat")
async def chat_websocket(websocket: WebSocket, token: str = Query(default="")) -> None:
    if not token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Missing token")
        return

    try:
        claims = decode_access_token(token)
        user_id = int(claims["sub"])
    except Exception:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid token")
        return

    with SessionLocal() as db:
        user = UserRepository.get_by_id(db, user_id)
        if not user:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="User not found")
            return
        username = user.username
        display_name = user.display_name

    session = await websocket_manager.connect(user_id, username, websocket)
    event_manager.publish(category="presence", message=f"@{username} connected via WebSocket.")
    await websocket_manager.broadcast_all(
        {
            "type": "presence_update",
            "user_id": user_id,
            "username": username,
            "is_online": True,
            "online_user_ids": list(websocket_manager.get_online_user_ids()),
        }
    )

    try:
        await websocket.send_json(
            {
                "type": "connection_ack",
                "session_id": session.session_id,
                "user_id": user_id,
                "username": username,
            }
        )
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type", "chat_message")
            if msg_type == "ping":
                await websocket.send_json({"type": "pong"})
                continue

            if msg_type == "chat_message":
                conv_id = data.get("conversation_id")
                content = str(data.get("content", ""))
                if not isinstance(conv_id, int):
                    await websocket.send_json({"type": "error", "detail": "Invalid conversation_id."})
                    continue

                def _dispatch() -> dict:
                    with SessionLocal() as inner_db:
                        sender_obj = UserRepository.get_by_id(inner_db, user_id)
                        if not sender_obj:
                            raise LookupError("Sender not found.")
                        return ChatService.send_message(inner_db, sender_obj, conv_id, content)

                try:
                    result = await asyncio.to_thread(_dispatch)
                    await websocket.send_json(
                        {
                            "type": "message_ack",
                            "message_uuid": result["message_uuid"],
                            "delivery_ms": result["delivery_ms"],
                        }
                    )
                except Exception as exc:
                    await websocket.send_json({"type": "error", "detail": str(exc)})
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        event_manager.publish(
            category="presence",
            level="warning",
            message=f"WebSocket error for @{username}: {exc}",
        )
    finally:
        websocket_manager.disconnect(user_id, session.session_id)
        with SessionLocal() as db:
            UserRepository.update_last_seen(db, user_id)
        event_manager.publish(category="presence", message=f"@{username} disconnected.")
        await websocket_manager.broadcast_all(
            {
                "type": "presence_update",
                "user_id": user_id,
                "username": username,
                "is_online": websocket_manager.is_user_online(user_id),
                "online_user_ids": list(websocket_manager.get_online_user_ids()),
            }
        )


@router.websocket("/ws/events")
async def events_websocket(websocket: WebSocket) -> None:
    """Streams real-time OS lab & server events to dashboard monitors."""
    await websocket.accept()
    queue = event_manager.subscribe()
    try:
        for ev in event_manager.get_recent_events(limit=25):
            await websocket.send_json({"type": "system_event", "event": ev})
        while True:
            ev = await queue.get()
            await websocket.send_json({"type": "system_event", "event": ev})
    except WebSocketDisconnect:
        pass
    finally:
        event_manager.unsubscribe(queue)
