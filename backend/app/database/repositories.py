"""Repository helpers for database CRUD operations."""

from datetime import datetime, timezone
from sqlalchemy import select, desc
from sqlalchemy.orm import Session, selectinload

from backend.app.database.models import (
    Conversation,
    ConversationMember,
    Message,
    PerformanceRun,
    User,
)


class UserRepository:
    @staticmethod
    def get_by_id(db: Session, user_id: int) -> User | None:
        return db.get(User, user_id)

    @staticmethod
    def get_by_username(db: Session, username: str) -> User | None:
        return db.scalar(select(User).where(User.username == username))

    @staticmethod
    def get_by_email(db: Session, email: str) -> User | None:
        return db.scalar(select(User).where(User.email == email))

    @staticmethod
    def list_all(db: Session) -> list[User]:
        return list(db.scalars(select(User).order_by(User.username.asc())).all())

    @staticmethod
    def create(db: Session, username: str, email: str, display_name: str, password_hash: str) -> User:
        user = User(
            username=username,
            email=email,
            display_name=display_name,
            password_hash=password_hash,
            last_seen=datetime.now(timezone.utc),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def update_last_seen(db: Session, user_id: int) -> None:
        user = db.get(User, user_id)
        if user:
            user.last_seen = datetime.now(timezone.utc)
            db.commit()


class ConversationRepository:
    @staticmethod
    def get_by_id(db: Session, conv_id: int) -> Conversation | None:
        stmt = (
            select(Conversation)
            .where(Conversation.id == conv_id)
            .options(selectinload(Conversation.members).selectinload(ConversationMember.user))
        )
        return db.scalar(stmt)

    @staticmethod
    def get_or_create_global_broadcast(db: Session, creator_id: int | None = None) -> Conversation:
        existing = db.scalar(
            select(Conversation).where(Conversation.conv_type == "broadcast").order_by(Conversation.id.asc())
        )
        if existing:
            return existing
        conv = Conversation(name="Global System Broadcast", conv_type="broadcast", created_by=creator_id)
        db.add(conv)
        db.commit()
        db.refresh(conv)
        return conv

    @staticmethod
    def ensure_member(db: Session, conversation_id: int, user_id: int) -> ConversationMember:
        existing = db.scalar(
            select(ConversationMember).where(
                ConversationMember.conversation_id == conversation_id,
                ConversationMember.user_id == user_id,
            )
        )
        if existing:
            return existing
        member = ConversationMember(conversation_id=conversation_id, user_id=user_id)
        db.add(member)
        db.commit()
        db.refresh(member)
        return member

    @staticmethod
    def is_member(db: Session, conversation_id: int, user_id: int) -> bool:
        conv = db.get(Conversation, conversation_id)
        if not conv:
            return False
        if conv.conv_type == "broadcast":
            return True
        existing = db.scalar(
            select(ConversationMember).where(
                ConversationMember.conversation_id == conversation_id,
                ConversationMember.user_id == user_id,
            )
        )
        return existing is not None

    @staticmethod
    def find_private_between(db: Session, user_a: int, user_b: int) -> Conversation | None:
        convs = db.scalars(
            select(Conversation)
            .where(Conversation.conv_type == "private")
            .options(selectinload(Conversation.members))
        ).all()
        target_pair = {user_a, user_b}
        for conv in convs:
            member_ids = {m.user_id for m in conv.members}
            if member_ids == target_pair:
                return conv
        return None

    @staticmethod
    def create_conversation(
        db: Session,
        name: str,
        conv_type: str,
        created_by: int,
        member_ids: list[int],
    ) -> Conversation:
        conv = Conversation(name=name, conv_type=conv_type, created_by=created_by)
        db.add(conv)
        db.flush()
        unique_ids = list(dict.fromkeys([created_by, *member_ids]))
        for uid in unique_ids:
            db.add(ConversationMember(conversation_id=conv.id, user_id=uid))
        db.commit()
        return ConversationRepository.get_by_id(db, conv.id)  # type: ignore[return-value]

    @staticmethod
    def list_for_user(db: Session, user_id: int) -> list[Conversation]:
        member_conv_ids = select(ConversationMember.conversation_id).where(
            ConversationMember.user_id == user_id
        )
        stmt = (
            select(Conversation)
            .where(
                (Conversation.conv_type == "broadcast")
                | (Conversation.id.in_(member_conv_ids))
            )
            .options(selectinload(Conversation.members).selectinload(ConversationMember.user))
            .order_by(Conversation.id.asc())
        )
        return list(db.scalars(stmt).all())

    @staticmethod
    def list_public_groups(db: Session) -> list[Conversation]:
        stmt = (
            select(Conversation)
            .where(Conversation.conv_type == "group")
            .options(selectinload(Conversation.members).selectinload(ConversationMember.user))
            .order_by(Conversation.id.asc())
        )
        return list(db.scalars(stmt).all())


class MessageRepository:
    @staticmethod
    def create_message(
        db: Session,
        message_uuid: str,
        conversation_id: int,
        sender_id: int,
        content: str,
        status: str = "delivered",
        queue_wait_ms: float = 0.0,
        processing_ms: float = 0.0,
        delivery_ms: float = 0.0,
        worker_thread: str | None = None,
    ) -> Message:
        msg = Message(
            message_uuid=message_uuid,
            conversation_id=conversation_id,
            sender_id=sender_id,
            content=content,
            status=status,
            queue_wait_ms=queue_wait_ms,
            processing_ms=processing_ms,
            delivery_ms=delivery_ms,
            worker_thread=worker_thread,
        )
        db.add(msg)
        db.commit()
        db.refresh(msg)
        return msg

    @staticmethod
    def list_by_conversation(db: Session, conversation_id: int, limit: int = 100) -> list[Message]:
        stmt = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .options(selectinload(Message.sender))
            .order_by(desc(Message.created_at), desc(Message.id))
            .limit(limit)
        )
        rows = list(db.scalars(stmt).all())
        rows.reverse()
        return rows


class PerformanceRunRepository:
    @staticmethod
    def create(db: Session, **kwargs) -> PerformanceRun:
        run = PerformanceRun(**kwargs)
        db.add(run)
        db.commit()
        db.refresh(run)
        return run

    @staticmethod
    def list_all(db: Session, limit: int = 50) -> list[PerformanceRun]:
        stmt = select(PerformanceRun).order_by(desc(PerformanceRun.created_at), desc(PerformanceRun.id)).limit(limit)
        return list(db.scalars(stmt).all())

    @staticmethod
    def get_by_id(db: Session, run_id: int) -> PerformanceRun | None:
        return db.get(PerformanceRun, run_id)

    @staticmethod
    def delete(db: Session, run_id: int) -> bool:
        run = db.get(PerformanceRun, run_id)
        if not run:
            return False
        db.delete(run)
        db.commit()
        return True
