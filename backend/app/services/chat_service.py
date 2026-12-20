"""Chat domain service: formatting, authorization, and pipeline submission."""

from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.core.websocket_manager import websocket_manager
from backend.app.database.models import Conversation, Message, User
from backend.app.database.repositories import ConversationRepository, MessageRepository, UserRepository
from backend.app.services.message_queue import message_queue_pipeline


class ChatService:
    @staticmethod
    def serialize_user(user: User) -> dict:
        return {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "display_name": user.display_name,
            "is_online": websocket_manager.is_user_online(user.id),
            "last_seen": user.last_seen.isoformat() if user.last_seen else None,
            "created_at": user.created_at.isoformat(),
        }

    @staticmethod
    def serialize_conversation(conv: Conversation, current_user_id: int | None = None) -> dict:
        members = [
            {
                "user_id": m.user_id,
                "username": m.user.username if m.user else f"user#{m.user_id}",
                "display_name": m.user.display_name if m.user else f"User {m.user_id}",
                "is_online": websocket_manager.is_user_online(m.user_id),
            }
            for m in conv.members
        ]
        display_title = conv.name
        if conv.conv_type == "private" and current_user_id is not None:
            peer = next((m for m in members if m["user_id"] != current_user_id), None)
            if peer:
                display_title = peer["display_name"]

        return {
            "id": conv.id,
            "name": display_title,
            "raw_name": conv.name,
            "conv_type": conv.conv_type,
            "created_by": conv.created_by,
            "created_at": conv.created_at.isoformat(),
            "members": members,
        }

    @staticmethod
    def serialize_message(msg: Message) -> dict:
        return {
            "id": msg.id,
            "message_uuid": msg.message_uuid,
            "conversation_id": msg.conversation_id,
            "sender_id": msg.sender_id,
            "sender_username": msg.sender.username if msg.sender else f"user#{msg.sender_id}",
            "sender_display_name": msg.sender.display_name if msg.sender else f"User {msg.sender_id}",
            "content": msg.content,
            "status": msg.status,
            "queue_wait_ms": msg.queue_wait_ms,
            "processing_ms": msg.processing_ms,
            "delivery_ms": msg.delivery_ms,
            "worker_thread": msg.worker_thread,
            "created_at": msg.created_at.isoformat(),
        }

    @staticmethod
    def validate_message_content(content: str) -> str:
        settings = get_settings()
        cleaned = content.strip()
        if not cleaned:
            raise ValueError("Message content cannot be empty.")
        if len(cleaned) > settings.max_message_length:
            raise ValueError(f"Message exceeds maximum length of {settings.max_message_length} characters.")
        return cleaned

    @staticmethod
    def send_message(db: Session, sender: User, conversation_id: int, content: str) -> dict:
        cleaned = ChatService.validate_message_content(content)
        conv = ConversationRepository.get_by_id(db, conversation_id)
        if not conv:
            raise LookupError("Conversation not found.")
        if not ConversationRepository.is_member(db, conversation_id, sender.id):
            raise PermissionError("You are not authorized to send messages to this conversation.")

        return message_queue_pipeline.enqueue(
            conversation_id=conversation_id,
            sender_id=sender.id,
            sender_username=sender.username,
            sender_display_name=sender.display_name,
            content=cleaned,
            wait_for_result=True,
        )

    @staticmethod
    def get_history(db: Session, user_id: int, conversation_id: int, limit: int = 100) -> list[dict]:
        conv = ConversationRepository.get_by_id(db, conversation_id)
        if not conv:
            raise LookupError("Conversation not found.")
        if not ConversationRepository.is_member(db, conversation_id, user_id):
            raise PermissionError("You are not authorized to view this conversation's history.")
        rows = MessageRepository.list_by_conversation(db, conversation_id, limit=limit)
        return [ChatService.serialize_message(r) for r in rows]

    @staticmethod
    def start_private_chat(db: Session, current_user: User, target_user_id: int) -> dict:
        if target_user_id == current_user.id:
            raise ValueError("Cannot open a private chat with yourself.")
        target = UserRepository.get_by_id(db, target_user_id)
        if not target:
            raise LookupError("Target user not found.")
        existing = ConversationRepository.find_private_between(db, current_user.id, target_user_id)
        if existing:
            loaded = ConversationRepository.get_by_id(db, existing.id)
            return ChatService.serialize_conversation(loaded, current_user.id)  # type: ignore[arg-type]
        created = ConversationRepository.create_conversation(
            db=db,
            name=f"{current_user.username} & {target.username}",
            conv_type="private",
            created_by=current_user.id,
            member_ids=[current_user.id, target_user_id],
        )
        return ChatService.serialize_conversation(created, current_user.id)
