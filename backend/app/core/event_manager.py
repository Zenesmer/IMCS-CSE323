"""Thread-safe event bus bridging synchronous OS worker threads to async WebSocket feeds."""

from __future__ import annotations

import asyncio
from collections import deque
from datetime import datetime, timezone
import threading
from typing import Any
import uuid


class EventManager:
    """Thread-safe event hub storing recent events and pushing live updates to subscribers."""

    def __init__(self, history_limit: int = 150) -> None:
        self._lock = threading.Lock()
        self._history: deque[dict[str, Any]] = deque(maxlen=history_limit)
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()
        self._loop: asyncio.AbstractEventLoop | None = None

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        with self._lock:
            self._loop = loop

    def clear_loop(self) -> None:
        with self._lock:
            self._loop = None

    def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=200)
        with self._lock:
            self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[dict[str, Any]]) -> None:
        with self._lock:
            self._subscribers.discard(queue)

    def get_recent_events(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._history)
        return items[-limit:]

    def publish(self, category: str, message: str, payload: dict[str, Any] | None = None, level: str = "info") -> dict[str, Any]:
        """Publish an event safely from either a sync worker thread or an async coroutine."""
        event = {
            "id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "category": category,
            "level": level,
            "message": message,
            "thread": threading.current_thread().name,
            "payload": payload or {},
        }
        with self._lock:
            self._history.append(event)
            loop = self._loop
            subscribers = list(self._subscribers)

        if loop and loop.is_running() and subscribers:
            try:
                running_loop = asyncio.get_running_loop()
            except RuntimeError:
                running_loop = None

            if running_loop is loop:
                self._fan_out(subscribers, event)
            else:
                loop.call_soon_threadsafe(self._fan_out, subscribers, event)
        return event

    @staticmethod
    def _fan_out(subscribers: list[asyncio.Queue[dict[str, Any]]], event: dict[str, Any]) -> None:
        for q in subscribers:
            if q.full():
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass


event_manager = EventManager()
