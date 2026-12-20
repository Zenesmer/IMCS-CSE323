"""Module 2: Producer-Consumer Bounded Buffer Laboratory."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
import queue
import threading
import time
from typing import Any
import uuid

from backend.app.core.event_manager import event_manager


@dataclass
class WorkerStats:
    name: str
    role: str  # producer | consumer
    state: str = "Idle"
    handled_count: int = 0
    cancel_event: threading.Event = field(default_factory=threading.Event)
    thread_obj: threading.Thread | None = None


class ProducerConsumerLab:
    """
    Interactive Producer-Consumer lab supporting both:
    - queue.Queue(maxsize=N) (standard Python thread-safe bounded buffer)
    - semaphore mode (explicit threading.Semaphore(N) empty_slots + threading.Semaphore(0) filled_slots + Lock)
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._running = False
        self._paused = False
        self._pause_gate = threading.Event()
        self._pause_gate.set()

        self._mode = "queue"  # queue | semaphore
        self._capacity = 6
        self._producer_count = 3
        self._consumer_count = 2
        self._produce_interval_ms = 550
        self._consume_interval_ms = 750

        self._queue: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=self._capacity)
        # Semaphore-mode buffer primitives
        self._sem_buffer: deque[dict[str, Any]] = deque()
        self._sem_mutex = threading.Lock()
        self._sem_empty = threading.Semaphore(self._capacity)
        self._sem_full = threading.Semaphore(0)

        self._producers: list[WorkerStats] = []
        self._consumers: list[WorkerStats] = []

        self._messages_produced = 0
        self._messages_consumed = 0
        self._waiting_producers = 0
        self._waiting_consumers = 0
        self._total_wait_ms = 0.0
        self._wait_samples = 0
        self._started_mono: float | None = None
        self._msg_seq = 0
        self._timeline: deque[dict[str, Any]] = deque(maxlen=60)

    def _log(self, actor: str, event_type: str, detail: str) -> None:
        entry = {
            "id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "actor": actor,
            "event_type": event_type,
            "detail": detail,
        }
        with self._lock:
            self._timeline.append(entry)

    def _init_buffers(self) -> None:
        self._queue = queue.Queue(maxsize=self._capacity)
        self._sem_buffer = deque()
        self._sem_mutex = threading.Lock()
        self._sem_empty = threading.Semaphore(self._capacity)
        self._sem_full = threading.Semaphore(0)

    def start(
        self,
        producer_count: int | None = None,
        consumer_count: int | None = None,
        capacity: int | None = None,
        produce_interval_ms: int | None = None,
        consume_interval_ms: int | None = None,
        mode: str | None = None,
    ) -> dict[str, Any]:
        if self._running:
            self.stop()

        with self._lock:
            if producer_count is not None:
                self._producer_count = max(1, min(producer_count, 10))
            if consumer_count is not None:
                self._consumer_count = max(1, min(consumer_count, 10))
            if capacity is not None:
                self._capacity = max(1, min(capacity, 25))
            if produce_interval_ms is not None:
                self._produce_interval_ms = max(80, min(produce_interval_ms, 3000))
            if consume_interval_ms is not None:
                self._consume_interval_ms = max(80, min(consume_interval_ms, 3000))
            if mode in ("queue", "semaphore"):
                self._mode = mode

            self._init_buffers()
            self._running = True
            self._paused = False
            self._pause_gate.set()
            self._messages_produced = 0
            self._messages_consumed = 0
            self._waiting_producers = 0
            self._waiting_consumers = 0
            self._total_wait_ms = 0.0
            self._wait_samples = 0
            self._msg_seq = 0
            self._started_mono = time.perf_counter()
            self._producers = []
            self._consumers = []

            for i in range(1, self._producer_count + 1):
                self._spawn_producer_locked(i)
            for i in range(1, self._consumer_count + 1):
                self._spawn_consumer_locked(i)

        self._log("Coordinator", "started", f"Started {self._producer_count}P/{self._consumer_count}C (cap={self._capacity}, mode={self._mode})")
        event_manager.publish(
            category="producer-consumer",
            message=f"Producer-Consumer lab started ({self._producer_count} producers, {self._consumer_count} consumers, cap={self._capacity}).",
        )
        return self.get_status()

    def _spawn_producer_locked(self, idx: int) -> None:
        ws = WorkerStats(name=f"Producer-{idx}", role="producer", state="Running")
        t = threading.Thread(target=self._producer_loop, args=(ws,), name=f"IMCS-PC-{ws.name}", daemon=True)
        ws.thread_obj = t
        self._producers.append(ws)
        t.start()

    def _spawn_consumer_locked(self, idx: int) -> None:
        ws = WorkerStats(name=f"Consumer-{idx}", role="consumer", state="Running")
        t = threading.Thread(target=self._consumer_loop, args=(ws,), name=f"IMCS-PC-{ws.name}", daemon=True)
        ws.thread_obj = t
        self._consumers.append(ws)
        t.start()

    def update_config(
        self,
        producer_count: int | None = None,
        consumer_count: int | None = None,
        capacity: int | None = None,
        produce_interval_ms: int | None = None,
        consume_interval_ms: int | None = None,
        mode: str | None = None,
    ) -> dict[str, Any]:
        # Changing capacity or synchronization primitive cleanly restarts buffers; changing intervals/counts adjusts live if running
        if capacity is not None or (mode is not None and mode != self._mode):
            if self._running:
                return self.start(
                    producer_count=producer_count,
                    consumer_count=consumer_count,
                    capacity=capacity,
                    produce_interval_ms=produce_interval_ms,
                    consume_interval_ms=consume_interval_ms,
                    mode=mode,
                )
            with self._lock:
                if capacity is not None:
                    self._capacity = max(1, min(capacity, 25))
                if mode in ("queue", "semaphore"):
                    self._mode = mode
                self._init_buffers()

        with self._lock:
            if produce_interval_ms is not None:
                self._produce_interval_ms = max(80, min(produce_interval_ms, 3000))
            if consume_interval_ms is not None:
                self._consume_interval_ms = max(80, min(consume_interval_ms, 3000))

            if producer_count is not None:
                target_p = max(1, min(producer_count, 10))
                self._producer_count = target_p
                if self._running:
                    while len(self._producers) < target_p:
                        self._spawn_producer_locked(len(self._producers) + 1)
                    while len(self._producers) > target_p:
                        removed = self._producers.pop()
                        removed.cancel_event.set()

            if consumer_count is not None:
                target_c = max(1, min(consumer_count, 10))
                self._consumer_count = target_c
                if self._running:
                    while len(self._consumers) < target_c:
                        self._spawn_consumer_locked(len(self._consumers) + 1)
                    while len(self._consumers) > target_c:
                        removed = self._consumers.pop()
                        removed.cancel_event.set()

        return self.get_status()

    def _producer_loop(self, ws: WorkerStats) -> None:
        while self._running and not ws.cancel_event.is_set():
            if not self._pause_gate.is_set():
                ws.state = "Paused"
                self._pause_gate.wait(timeout=0.2)
                continue

            time.sleep(self._produce_interval_ms / 1000.0)
            if not self._running or ws.cancel_event.is_set():
                break

            with self._lock:
                self._msg_seq += 1
                msg_num = self._msg_seq
            item = {
                "id": f"MSG-{msg_num:04d}",
                "producer": ws.name,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "enqueued_mono": time.perf_counter(),
            }

            wait_started = time.perf_counter()
            is_waiting = False
            placed = False

            while self._running and not ws.cancel_event.is_set() and not placed:
                if not self._pause_gate.is_set():
                    ws.state = "Paused"
                    self._pause_gate.wait(timeout=0.2)
                    continue

                if self._mode == "queue":
                    if self._queue.full() and not is_waiting:
                        is_waiting = True
                        ws.state = "Waiting (Queue Full)"
                        with self._lock:
                            self._waiting_producers += 1
                        self._log(ws.name, "blocked_full", f"Blocked because bounded queue is full ({self._capacity}/{self._capacity})")
                    try:
                        self._queue.put(item, timeout=0.2)
                        placed = True
                    except queue.Full:
                        continue
                else:
                    acquired = self._sem_empty.acquire(timeout=0.2)
                    if not acquired:
                        if not is_waiting:
                            is_waiting = True
                            ws.state = "Waiting (Queue Full)"
                            with self._lock:
                                self._waiting_producers += 1
                            self._log(ws.name, "blocked_full", "Blocked on empty_slots semaphore")
                        continue
                    with self._sem_mutex:
                        self._sem_buffer.append(item)
                    self._sem_full.release()
                    placed = True

            if is_waiting:
                with self._lock:
                    self._waiting_producers = max(0, self._waiting_producers - 1)
                    self._total_wait_ms += (time.perf_counter() - wait_started) * 1000.0
                    self._wait_samples += 1

            if placed:
                ws.state = "Running"
                ws.handled_count += 1
                with self._lock:
                    self._messages_produced += 1
                self._log(ws.name, "produced", f"Enqueued {item['id']}")

        ws.state = "Stopped"

    def _consumer_loop(self, ws: WorkerStats) -> None:
        while self._running and not ws.cancel_event.is_set():
            if not self._pause_gate.is_set():
                ws.state = "Paused"
                self._pause_gate.wait(timeout=0.2)
                continue

            wait_started = time.perf_counter()
            is_waiting = False
            item: dict[str, Any] | None = None

            while self._running and not ws.cancel_event.is_set() and item is None:
                if not self._pause_gate.is_set():
                    ws.state = "Paused"
                    self._pause_gate.wait(timeout=0.2)
                    continue

                if self._mode == "queue":
                    if self._queue.empty() and not is_waiting:
                        is_waiting = True
                        ws.state = "Waiting (Queue Empty)"
                        with self._lock:
                            self._waiting_consumers += 1
                        self._log(ws.name, "blocked_empty", "Waiting because bounded queue is empty")
                    try:
                        item = self._queue.get(timeout=0.2)
                        self._queue.task_done()
                    except queue.Empty:
                        continue
                else:
                    acquired = self._sem_full.acquire(timeout=0.2)
                    if not acquired:
                        if not is_waiting:
                            is_waiting = True
                            ws.state = "Waiting (Queue Empty)"
                            with self._lock:
                                self._waiting_consumers += 1
                            self._log(ws.name, "blocked_empty", "Blocked on filled_slots semaphore")
                        continue
                    with self._sem_mutex:
                        item = self._sem_buffer.popleft() if self._sem_buffer else None
                    self._sem_empty.release()

            if is_waiting:
                with self._lock:
                    self._waiting_consumers = max(0, self._waiting_consumers - 1)
                    self._total_wait_ms += (time.perf_counter() - wait_started) * 1000.0
                    self._wait_samples += 1

            if item is not None:
                ws.state = "Running"
                time.sleep(self._consume_interval_ms / 1000.0)
                ws.handled_count += 1
                with self._lock:
                    self._messages_consumed += 1
                self._log(ws.name, "consumed", f"Delivered {item['id']} from {item['producer']}")

        ws.state = "Stopped"

    def pause(self) -> dict[str, Any]:
        self._paused = True
        self._pause_gate.clear()
        self._log("Coordinator", "paused", "Simulation paused")
        return self.get_status()

    def resume(self) -> dict[str, Any]:
        self._paused = False
        self._pause_gate.set()
        self._log("Coordinator", "resumed", "Simulation resumed")
        return self.get_status()

    def stop(self) -> dict[str, Any]:
        self._running = False
        self._paused = False
        self._pause_gate.set()
        with self._lock:
            workers = list(self._producers) + list(self._consumers)
        for w in workers:
            w.cancel_event.set()
        for w in workers:
            if w.thread_obj and w.thread_obj.is_alive():
                w.thread_obj.join(timeout=1.5)
        with self._lock:
            self._waiting_producers = 0
            self._waiting_consumers = 0
        return self.get_status()

    def reset(self) -> dict[str, Any]:
        self.stop()
        with self._lock:
            self._init_buffers()
            self._producers = []
            self._consumers = []
            self._messages_produced = 0
            self._messages_consumed = 0
            self._waiting_producers = 0
            self._waiting_consumers = 0
            self._total_wait_ms = 0.0
            self._wait_samples = 0
            self._started_mono = None
            self._msg_seq = 0
            self._timeline.clear()
        return self.get_status()

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            if self._mode == "queue":
                with self._queue.mutex:
                    items = [
                        {"id": x["id"], "producer": x["producer"], "created_at": x["created_at"]}
                        for x in list(self._queue.queue)
                    ]
            else:
                with self._sem_mutex:
                    items = [
                        {"id": x["id"], "producer": x["producer"], "created_at": x["created_at"]}
                        for x in list(self._sem_buffer)
                    ]

            elapsed = (time.perf_counter() - self._started_mono) if self._started_mono else 0.0
            throughput = round(self._messages_consumed / elapsed, 2) if elapsed > 0.1 else 0.0
            avg_wait = round(self._total_wait_ms / self._wait_samples, 2) if self._wait_samples else 0.0

            return {
                "running": self._running,
                "paused": self._paused,
                "mode": self._mode,
                "capacity": self._capacity,
                "current_size": len(items),
                "queue_items": items,
                "producer_count": self._producer_count,
                "consumer_count": self._consumer_count,
                "produce_interval_ms": self._produce_interval_ms,
                "consume_interval_ms": self._consume_interval_ms,
                "messages_produced": self._messages_produced,
                "messages_consumed": self._messages_consumed,
                "waiting_producers": self._waiting_producers,
                "waiting_consumers": self._waiting_consumers,
                "avg_wait_ms": avg_wait,
                "throughput_mps": throughput,
                "producers": [
                    {"name": p.name, "state": p.state, "handled_count": p.handled_count}
                    for p in self._producers
                ],
                "consumers": [
                    {"name": c.name, "state": c.state, "handled_count": c.handled_count}
                    for c in self._consumers
                ],
                "timeline": list(self._timeline)[-30:],
            }


producer_consumer_lab = ProducerConsumerLab()
