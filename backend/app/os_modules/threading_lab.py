"""Module 1: Multithreading and Thread Management Laboratory."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
import threading
import time
from typing import Any
import uuid

from backend.app.core.event_manager import event_manager


@dataclass
class ManagedTaskRecord:
    task_id: str
    thread_name: str
    associated_task: str
    duration_sec: float
    state: str = "Created"  # Created | Runnable | Running | Waiting | Blocked | Completed | Terminated
    current_activity: str = "Initialized and awaiting start signal"
    thread_ident: int | None = None
    native_id: int | None = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    started_mono: float | None = None
    completed_at: str | None = None
    execution_duration_ms: float = 0.0
    progress_pct: float = 0.0
    cancel_event: threading.Event = field(default_factory=threading.Event)
    thread_obj: threading.Thread | None = None


class ThreadingLab:
    """
    Demonstrates OS-level thread creation, cooperative pause/resume/cancellation,
    and application-observed lifecycle states:
    Created -> Runnable -> Running -> Waiting/Blocked -> Runnable -> Completed.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._tasks: dict[str, ManagedTaskRecord] = {}
        self._timeline: deque[dict[str, Any]] = deque(maxlen=80)
        self._resume_gate = threading.Event()
        self._resume_gate.set()  # Unpaused by default
        self._paused = False
        self._seq = 0

    def _record_event(self, task_id: str, thread_name: str, state: str, detail: str) -> None:
        entry = {
            "id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "task_id": task_id,
            "thread_name": thread_name,
            "state": state,
            "detail": detail,
        }
        with self._lock:
            self._timeline.append(entry)
        event_manager.publish(category="threads", message=f"[{thread_name}] {state}: {detail}")

    def create_test_threads(self, count: int = 4, duration_sec: float = 4.0, label: str = "Simulated I/O Worker") -> list[dict[str, Any]]:
        count = max(1, min(count, 12))
        duration_sec = max(0.5, min(duration_sec, 30.0))
        created_items = []
        for _ in range(count):
            with self._lock:
                self._seq += 1
                idx = self._seq
                task_id = f"task-{idx}"
                thread_name = f"IMCS-LabThread-{idx}"
                rec = ManagedTaskRecord(
                    task_id=task_id,
                    thread_name=thread_name,
                    associated_task=f"{label} #{idx}",
                    duration_sec=duration_sec,
                    state="Created",
                    current_activity="Allocated thread descriptor (not yet started)",
                )
                self._tasks[task_id] = rec
            self._record_event(task_id, thread_name, "Created", f"Created {rec.associated_task}")
            created_items.append(self._serialize_task(rec))
        return created_items

    def start_pending_tasks(self) -> int:
        started = 0
        with self._lock:
            to_start = [t for t in self._tasks.values() if t.state == "Created"]

        for rec in to_start:
            rec.state = "Runnable"
            rec.current_activity = "Queued for OS thread scheduler"
            self._record_event(rec.task_id, rec.thread_name, "Runnable", "Thread marked Runnable and starting")
            t = threading.Thread(target=self._run_task, args=(rec,), name=rec.thread_name, daemon=True)
            rec.thread_obj = t
            t.start()
            started += 1
        return started

    def run_concurrency_test(self, count: int = 5, duration_sec: float = 3.0) -> dict[str, Any]:
        self.create_test_threads(count=count, duration_sec=duration_sec, label="Concurrent Client Handler")
        started = self.start_pending_tasks()
        return {"started_threads": started, "status": self.get_status()}

    def _run_task(self, rec: ManagedTaskRecord) -> None:
        rec.thread_ident = threading.get_ident()
        rec.native_id = getattr(threading, "get_native_id", lambda: None)()
        rec.started_mono = time.perf_counter()

        steps = 10
        step_sleep = rec.duration_sec / steps
        completed_steps = 0

        try:
            for step in range(1, steps + 1):
                if rec.cancel_event.is_set():
                    rec.state = "Terminated"
                    rec.current_activity = "Cooperatively cancelled via Event flag"
                    rec.completed_at = datetime.now(timezone.utc).isoformat()
                    rec.execution_duration_ms = round((time.perf_counter() - rec.started_mono) * 1000.0, 2)
                    self._record_event(rec.task_id, rec.thread_name, "Terminated", "Cooperative cancellation acknowledged")
                    return

                if not self._resume_gate.is_set():
                    rec.state = "Waiting"
                    rec.current_activity = "Paused on threading.Event gate"
                    self._record_event(rec.task_id, rec.thread_name, "Waiting", "Waiting for resume signal")
                    while not self._resume_gate.wait(timeout=0.2):
                        if rec.cancel_event.is_set():
                            rec.state = "Terminated"
                            rec.current_activity = "Cancelled while waiting"
                            rec.completed_at = datetime.now(timezone.utc).isoformat()
                            rec.execution_duration_ms = round((time.perf_counter() - rec.started_mono) * 1000.0, 2)
                            self._record_event(rec.task_id, rec.thread_name, "Terminated", "Cancelled during wait")
                            return
                    rec.state = "Runnable"
                    rec.current_activity = "Resumed and returning to CPU"
                    self._record_event(rec.task_id, rec.thread_name, "Runnable", "Resumed from waiting")

                rec.state = "Running"
                rec.current_activity = f"Processing chunk {step}/{steps}"
                if step == 1:
                    self._record_event(rec.task_id, rec.thread_name, "Running", "Executing concurrent task")

                # Simulate I/O wait (releases GIL and sleeps OS thread)
                if step % 4 == 0:
                    rec.state = "Blocked"
                    rec.current_activity = f"Simulating I/O wait ({step}/{steps})"
                time.sleep(step_sleep)
                completed_steps = step
                rec.progress_pct = round((completed_steps / steps) * 100.0, 1)
                rec.execution_duration_ms = round((time.perf_counter() - rec.started_mono) * 1000.0, 2)

            rec.state = "Completed"
            rec.current_activity = "Finished all work cleanly"
            rec.progress_pct = 100.0
            rec.completed_at = datetime.now(timezone.utc).isoformat()
            rec.execution_duration_ms = round((time.perf_counter() - rec.started_mono) * 1000.0, 2)
            self._record_event(rec.task_id, rec.thread_name, "Completed", f"Finished in {rec.execution_duration_ms} ms")
        except Exception as exc:
            rec.state = "Terminated"
            rec.current_activity = f"Error: {exc}"
            rec.completed_at = datetime.now(timezone.utc).isoformat()

    def pause_all(self) -> dict[str, Any]:
        self._paused = True
        self._resume_gate.clear()
        self._record_event("system", "Coordinator", "Waiting", "Pause signal broadcast to lab threads")
        return self.get_status()

    def resume_all(self) -> dict[str, Any]:
        self._paused = False
        self._resume_gate.set()
        self._record_event("system", "Coordinator", "Runnable", "Resume signal broadcast to lab threads")
        return self.get_status()

    def stop_all(self) -> dict[str, Any]:
        self._paused = False
        self._resume_gate.set()
        with self._lock:
            tasks = list(self._tasks.values())
        for rec in tasks:
            if rec.state not in ("Completed", "Terminated"):
                rec.cancel_event.set()
        for rec in tasks:
            if rec.thread_obj and rec.thread_obj.is_alive():
                rec.thread_obj.join(timeout=1.5)
        return self.get_status()

    def reset(self) -> dict[str, Any]:
        self.stop_all()
        with self._lock:
            self._tasks.clear()
            self._timeline.clear()
            self._seq = 0
        return self.get_status()

    @staticmethod
    def _serialize_task(rec: ManagedTaskRecord) -> dict[str, Any]:
        elapsed = rec.execution_duration_ms
        if rec.started_mono is not None and rec.state in ("Running", "Waiting", "Blocked", "Runnable"):
            elapsed = round((time.perf_counter() - rec.started_mono) * 1000.0, 2)
        return {
            "task_id": rec.task_id,
            "thread_name": rec.thread_name,
            "thread_ident": rec.thread_ident,
            "native_id": rec.native_id,
            "state": rec.state,
            "associated_task": rec.associated_task,
            "created_at": rec.created_at,
            "completed_at": rec.completed_at,
            "current_activity": rec.current_activity,
            "execution_duration_ms": elapsed,
            "progress_pct": rec.progress_pct,
        }

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            tasks = [self._serialize_task(t) for t in self._tasks.values()]
            timeline = list(self._timeline)
        state_counts: dict[str, int] = {}
        for t in tasks:
            state_counts[t["state"]] = state_counts.get(t["state"], 0) + 1
        return {
            "paused": self._paused,
            "total_tasks": len(tasks),
            "state_counts": state_counts,
            "tasks": tasks,
            "timeline": timeline[-40:],
            "note": (
                "States shown are application-observed lifecycle states instrumented around Python's "
                "OS-backed threading primitives. Due to the GIL, Python threads execute I/O concurrently "
                "while CPU-bound Python bytecode requires multiprocessing for multi-core parallelism."
            ),
        }


threading_lab = ThreadingLab()
