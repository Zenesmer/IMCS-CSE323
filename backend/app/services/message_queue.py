"""Bounded message-processing queue and worker thread pool for IMCS chat delivery."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
import queue
import threading
import time
from typing import Any
import uuid

from backend.app.config import get_settings
from backend.app.core.event_manager import event_manager
from backend.app.core.websocket_manager import websocket_manager
from backend.app.database.database import SessionLocal
from backend.app.database.repositories import ConversationRepository, MessageRepository


@dataclass
class QueuedMessageTask:
    message_uuid: str
    conversation_id: int
    sender_id: int
    sender_username: str
    sender_display_name: str
    content: str
    enqueued_mono: float = field(default_factory=time.perf_counter)
    created_iso: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completion_event: threading.Event = field(default_factory=threading.Event)
    result: dict[str, Any] | None = None
    error: str | None = None


class MessageQueuePipeline:
    """
    Production bounded queue (queue.Queue) drained by a fixed pool of OS worker threads.
    Demonstrates bounded buffering, queue wait latency, worker processing, and clean shutdown.
    """

    def __init__(self, capacity: int = 50, worker_count: int = 4) -> None:
        self._capacity = max(1, capacity)
        self._worker_count = max(1, worker_count)
        self._queue: queue.Queue[QueuedMessageTask | None] = queue.Queue(maxsize=self._capacity)
        self._stop_event = threading.Event()
        self._workers: list[threading.Thread] = []
        self._stats_lock = threading.Lock()
        self._running = False

        self._total_enqueued = 0
        self._total_processed = 0
        self._total_rejected_full = 0
        self._total_failed = 0
        self._sum_wait_ms = 0.0
        self._sum_proc_ms = 0.0
        self._recent_records: deque[dict[str, Any]] = deque(maxlen=40)
        self._worker_states: dict[str, str] = {}

    def start(self) -> None:
        with self._stats_lock:
            if self._running:
                return
            self._stop_event.clear()
            self._queue = queue.Queue(maxsize=self._capacity)
            self._workers = []
            self._worker_states = {}
            self._running = True

        for idx in range(1, self._worker_count + 1):
            name = f"IMCS-MsgWorker-{idx}"
            t = threading.Thread(target=self._worker_loop, args=(name,), name=name, daemon=True)
            with self._stats_lock:
                self._worker_states[name] = "Waiting"
            t.start()
            self._workers.append(t)

        event_manager.publish(
            category="pipeline",
            message=f"Message processing pool started ({self._worker_count} workers, capacity={self._capacity}).",
        )

    def stop(self, timeout: float = 3.0) -> None:
        with self._stats_lock:
            if not self._running:
                return
            self._running = False
        self._stop_event.set()
        for _ in self._workers:
            try:
                self._queue.put_nowait(None)
            except queue.Full:
                break
        for t in self._workers:
            t.join(timeout=timeout)
        with self._stats_lock:
            for name in list(self._worker_states.keys()):
                self._worker_states[name] = "Terminated"
        self._workers.clear()

    def reconfigure(self, capacity: int | None = None, worker_count: int | None = None) -> dict[str, Any]:
        self.stop()
        if capacity is not None:
            self._capacity = max(1, min(capacity, 500))
        if worker_count is not None:
            self._worker_count = max(1, min(worker_count, 16))
        self.start()
        return self.get_stats()

    def enqueue(
        self,
        conversation_id: int,
        sender_id: int,
        sender_username: str,
        sender_display_name: str,
        content: str,
        wait_for_result: bool = True,
        timeout: float = 5.0,
    ) -> dict[str, Any]:
        if not self._running:
            self.start()

        task = QueuedMessageTask(
            message_uuid=str(uuid.uuid4()),
            conversation_id=conversation_id,
            sender_id=sender_id,
            sender_username=sender_username,
            sender_display_name=sender_display_name,
            content=content,
        )

        try:
            self._queue.put_nowait(task)
            with self._stats_lock:
                self._total_enqueued += 1
        except queue.Full as exc:
            with self._stats_lock:
                self._total_rejected_full += 1
            event_manager.publish(
                category="pipeline",
                level="warning",
                message=f"Bounded message queue full (capacity={self._capacity}); rejected message from @{sender_username}.",
            )
            raise OverflowError(
                f"Message processing queue is full (capacity={self._capacity}). Try again shortly."
            ) from exc

        if wait_for_result:
            finished = task.completion_event.wait(timeout=timeout)
            if not finished:
                raise TimeoutError("Message processing timed out in worker pool.")
            if task.error:
                raise RuntimeError(task.error)
            assert task.result is not None
            return task.result

        return {
            "message_uuid": task.message_uuid,
            "conversation_id": conversation_id,
            "status": "queued",
        }

    def _worker_loop(self, worker_name: str) -> None:
        while not self._stop_event.is_set():
            with self._stats_lock:
                self._worker_states[worker_name] = "Waiting"
            try:
                task = self._queue.get(timeout=0.3)
            except queue.Empty:
                continue

            if task is None:
                self._queue.task_done()
                break

            with self._stats_lock:
                self._worker_states[worker_name] = "Running"

            try:
                self._process_task(task, worker_name)
            except Exception as exc:
                task.error = str(exc)
                with self._stats_lock:
                    self._total_failed += 1
                event_manager.publish(
                    category="pipeline",
                    level="error",
                    message=f"Worker {worker_name} failed processing message {task.message_uuid}: {exc}",
                )
            finally:
                task.completion_event.set()
                self._queue.task_done()

    def _process_task(self, task: QueuedMessageTask, worker_name: str) -> None:
        dequeue_mono = time.perf_counter()
        queue_wait_ms = round((dequeue_mono - task.enqueued_mono) * 1000.0, 3)

        with SessionLocal() as db:
            conv = ConversationRepository.get_by_id(db, task.conversation_id)
            if not conv:
                raise ValueError(f"Conversation {task.conversation_id} not found.")
            if not ConversationRepository.is_member(db, task.conversation_id, task.sender_id):
                raise PermissionError("Sender is not a member of this conversation.")

            if conv.conv_type == "broadcast":
                recipient_ids = None
                offline_recipients: list[int] = []
            else:
                recipient_ids = [m.user_id for m in conv.members]
                online_ids = websocket_manager.get_online_user_ids()
                offline_recipients = [uid for uid in recipient_ids if uid != task.sender_id and uid not in online_ids]

            proc_done_mono = time.perf_counter()
            processing_ms = round((proc_done_mono - dequeue_mono) * 1000.0, 3)

            msg_row = MessageRepository.create_message(
                db=db,
                message_uuid=task.message_uuid,
                conversation_id=task.conversation_id,
                sender_id=task.sender_id,
                content=task.content,
                status="delivered",
                queue_wait_ms=queue_wait_ms,
                processing_ms=processing_ms,
                delivery_ms=0.0,
                worker_thread=worker_name,
            )

            dto = {
                "id": msg_row.id,
                "message_uuid": msg_row.message_uuid,
                "conversation_id": msg_row.conversation_id,
                "sender_id": msg_row.sender_id,
                "sender_username": task.sender_username,
                "sender_display_name": task.sender_display_name,
                "content": msg_row.content,
                "status": msg_row.status,
                "queue_wait_ms": queue_wait_ms,
                "processing_ms": processing_ms,
                "delivery_ms": round(queue_wait_ms + processing_ms, 3),
                "worker_thread": worker_name,
                "offline_recipients": offline_recipients,
                "created_at": msg_row.created_at.isoformat(),
            }

        ws_payload = {"type": "chat_message", "message": dto}
        delivered_sockets = websocket_manager.dispatch_from_thread(recipient_ids, ws_payload)
        delivery_ms = round((time.perf_counter() - task.enqueued_mono) * 1000.0, 3)
        dto["delivery_ms"] = delivery_ms
        dto["delivered_sockets"] = delivered_sockets

        with SessionLocal() as db:
            saved = db.get(type(msg_row), msg_row.id)
            if saved:
                saved.delivery_ms = delivery_ms
                db.commit()

        with self._stats_lock:
            self._total_processed += 1
            self._sum_wait_ms += queue_wait_ms
            self._sum_proc_ms += processing_ms
            self._recent_records.append(
                {
                    "message_uuid": dto["message_uuid"],
                    "conversation_id": dto["conversation_id"],
                    "sender_username": task.sender_username,
                    "worker_thread": worker_name,
                    "queue_wait_ms": queue_wait_ms,
                    "processing_ms": processing_ms,
                    "delivery_ms": delivery_ms,
                    "timestamp": dto["created_at"],
                }
            )

        task.result = dto
        event_manager.publish(
            category="chat",
            message=f"@{task.sender_username} → conv#{task.conversation_id} processed by {worker_name} in {delivery_ms} ms.",
            payload={
                "conversation_id": task.conversation_id,
                "worker_thread": worker_name,
                "queue_wait_ms": queue_wait_ms,
                "delivery_ms": delivery_ms,
            },
        )

    def get_stats(self) -> dict[str, Any]:
        with self._stats_lock:
            qsize = self._queue.qsize()
            processed = self._total_processed
            avg_wait = round(self._sum_wait_ms / processed, 3) if processed else 0.0
            avg_proc = round(self._sum_proc_ms / processed, 3) if processed else 0.0
            return {
                "running": self._running,
                "capacity": self._capacity,
                "current_size": qsize,
                "utilization_pct": round((qsize / self._capacity) * 100.0, 1),
                "worker_count": self._worker_count,
                "worker_states": dict(self._worker_states),
                "total_enqueued": self._total_enqueued,
                "total_processed": processed,
                "total_rejected_full": self._total_rejected_full,
                "total_failed": self._total_failed,
                "avg_queue_wait_ms": avg_wait,
                "avg_processing_ms": avg_proc,
                "recent_records": list(self._recent_records),
            }


_settings = get_settings()
message_queue_pipeline = MessageQueuePipeline(
    capacity=_settings.message_queue_capacity,
    worker_count=_settings.worker_pool_size,
)
