"""Thread-safe WebSocket session manager for authenticated real-time communication."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
import threading
from typing import Any
import uuid
from fastapi import WebSocket


@dataclass
class ClientSession:
    session_id: str
    user_id: int
    username: str
    websocket: WebSocket
    connected_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class WebSocketManager:
    """Tracks active WebSocket client sessions and dispatches messages safely."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._sessions_by_user: dict[int, list[ClientSession]] = {}
        self._loop: asyncio.AbstractEventLoop | None = None

    def set_loop(self, loop: asyncio.AbstractEventLoop | None) -> None:
        with self._lock:
            self._loop = loop

    async def connect(self, user_id: int, username: str, websocket: WebSocket) -> ClientSession:
        await websocket.accept()
        session = ClientSession(
            session_id=str(uuid.uuid4()),
            user_id=user_id,
            username=username,
            websocket=websocket,
        )
        with self._lock:
            self._sessions_by_user.setdefault(user_id, []).append(session)
        return session

    def disconnect(self, user_id: int, session_id: str) -> None:
        with self._lock:
            sessions = self._sessions_by_user.get(user_id, [])
            remaining = [s for s in sessions if s.session_id != session_id]
            if remaining:
                self._sessions_by_user[user_id] = remaining
            else:
                self._sessions_by_user.pop(user_id, None)

    def get_online_user_ids(self) -> set[int]:
        with self._lock:
            return set(self._sessions_by_user.keys())

    def get_online_sessions(self) -> list[dict[str, Any]]:
        with self._lock:
            items = []
            for sessions in self._sessions_by_user.values():
                for s in sessions:
                    items.append(
                        {
                            "session_id": s.session_id,
                            "user_id": s.user_id,
                            "username": s.username,
                            "connected_at": s.connected_at,
                        }
                    )
            return items

    def is_user_online(self, user_id: int) -> bool:
        with self._lock:
            return bool(self._sessions_by_user.get(user_id))

    async def send_to_user(self, user_id: int, payload: dict[str, Any]) -> int:
        with self._lock:
            targets = list(self._sessions_by_user.get(user_id, []))
        delivered = 0
        for session in targets:
            try:
                await session.websocket.send_json(payload)
                delivered += 1
            except Exception:
                self.disconnect(user_id, session.session_id)
        return delivered

    async def send_to_users(self, user_ids: list[int] | None, payload: dict[str, Any]) -> int:
        if user_ids is None:
            return await self.broadcast_all(payload)
        total = 0
        for uid in set(user_ids):
            total += await self.send_to_user(uid, payload)
        return total

    async def broadcast_all(self, payload: dict[str, Any]) -> int:
        with self._lock:
            all_sessions = [s for lst in self._sessions_by_user.values() for s in lst]
        delivered = 0
        for session in all_sessions:
            try:
                await session.websocket.send_json(payload)
                delivered += 1
            except Exception:
                self.disconnect(session.user_id, session.session_id)
        return delivered

    def dispatch_from_thread(self, user_ids: list[int] | None, payload: dict[str, Any]) -> int:
        """Schedule WebSocket delivery from a synchronous worker thread and wait briefly for completion."""
        with self._lock:
            loop = self._loop
        if not loop or not loop.is_running():
            return 0
        future = asyncio.run_coroutine_threadsafe(self.send_to_users(user_ids, payload), loop)
        try:
            return future.result(timeout=2.0)
        except Exception:
            return 0


websocket_manager = WebSocketManager()
