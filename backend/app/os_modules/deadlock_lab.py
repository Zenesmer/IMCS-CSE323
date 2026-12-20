"""Module 4: Isolated Deadlock Detection, Prevention, and Safe Recovery Laboratory."""

from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
import threading
import time
from typing import Any
import uuid

from backend.app.config import get_settings
from backend.app.core.event_manager import event_manager


class DeadlockLab:
    """
    Isolated educational deadlock simulator using real threading.Lock objects
    completely separated from production chat/database locks.

    Supports:
    - Controlled circular wait deadlock (Thread A: R1 -> R2, Thread B: R2 -> R1)
    - Resource Allocation Graph (RAG) cycle detection
    - Prevention Strategy A: Global Resource Ordering
    - Prevention Strategy B: Timed Acquisition + Release/Backoff
    - Recovery Strategy C: Cooperative cancellation & emergency reset
    """

    RESOURCES = [
        {"id": "R1", "name": "Lab DB Lock"},
        {"id": "R2", "name": "Lab History Lock"},
        {"id": "R3", "name": "Lab File Lock"},
        {"id": "R4", "name": "Lab Queue Lock"},
    ]

    def __init__(self) -> None:
        self._state_lock = threading.Lock()
        self._locks: dict[str, threading.Lock] = {r["id"]: threading.Lock() for r in self.RESOURCES}
        self._holders: dict[str, str | None] = {r["id"]: None for r in self.RESOURCES}
        self._waiting_for: dict[str, str | None] = {"Thread-A": None, "Thread-B": None}
        self._thread_states: dict[str, str] = {"Thread-A": "Idle", "Thread-B": "Idle"}
        self._stop_event = threading.Event()
        self._workers: list[threading.Thread] = []
        self._running = False
        self._strategy = "none"
        self._timeline: deque[dict[str, Any]] = deque(maxlen=50)
        self._started_mono: float | None = None
        self._last_outcome: str = "Ready to run an experiment."

    def _log(self, actor: str, message: str, level: str = "info") -> None:
        entry = {
            "id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "actor": actor,
            "message": message,
        }
        with self._state_lock:
            self._timeline.append(entry)
        event_manager.publish(category="deadlock", level=level, message=f"[{actor}] {message}")

    def _detect_cycle_locked(self) -> list[str]:
        """
        Detect cycle in bipartite Resource Allocation Graph:
        Thread -> waiting_for Resource -> held_by Thread.
        Returns node sequence if a circular wait exists, else [].
        """
        for start_thread in self._waiting_for:
            visited_threads: list[str] = []
            curr_thread: str | None = start_thread
            while curr_thread is not None:
                if curr_thread in visited_threads:
                    idx = visited_threads.index(curr_thread)
                    cycle_threads = visited_threads[idx:]
                    cycle_nodes: list[str] = []
                    for t in cycle_threads:
                        res = self._waiting_for.get(t)
                        cycle_nodes.append(t)
                        if res:
                            cycle_nodes.append(res)
                    cycle_nodes.append(cycle_threads[0])
                    return cycle_nodes
                visited_threads.append(curr_thread)
                wanted_res = self._waiting_for.get(curr_thread)
                if not wanted_res:
                    break
                curr_thread = self._holders.get(wanted_res)
        return []

    def _release_all_lab_locks_by(self, thread_name: str) -> None:
        for res_id, lock_obj in self._locks.items():
            with self._state_lock:
                is_owner = self._holders.get(res_id) == thread_name
                if is_owner:
                    self._holders[res_id] = None
            if is_owner:
                try:
                    lock_obj.release()
                except RuntimeError:
                    pass

    def start_scenario(self, strategy: str = "deadlock", res1: str = "R1", res2: str = "R2") -> dict[str, Any]:
        if strategy not in ("deadlock", "ordering", "timeout"):
            strategy = "deadlock"
        if res1 not in self._locks:
            res1 = "R1"
        if res2 not in self._locks or res2 == res1:
            res2 = "R2" if res1 != "R2" else "R1"

        self.recover_and_reset()

        settings = get_settings()
        max_wait = float(settings.deadlock_max_wait_seconds)

        with self._state_lock:
            self._stop_event.clear()
            self._running = True
            self._strategy = strategy
            self._started_mono = time.perf_counter()
            self._thread_states = {"Thread-A": "Running", "Thread-B": "Running"}
            self._waiting_for = {"Thread-A": None, "Thread-B": None}
            self._last_outcome = f"Running '{strategy}' scenario with {res1} & {res2}..."

        barrier = threading.Barrier(2)

        def run_deadlock_thread(tname: str, first_res: str, second_res: str) -> None:
            try:
                self._locks[first_res].acquire()
                with self._state_lock:
                    self._holders[first_res] = tname
                    self._thread_states[tname] = f"Holding {first_res}"
                self._log(tname, f"Acquired {first_res}")

                try:
                    barrier.wait(timeout=3.0)
                except threading.BrokenBarrierError:
                    return

                with self._state_lock:
                    self._waiting_for[tname] = second_res
                    self._thread_states[tname] = f"Blocked waiting for {second_res}"
                self._log(tname, f"Requesting {second_res} while holding {first_res}", level="warning")

                wait_start = time.perf_counter()
                while not self._stop_event.is_set():
                    if time.perf_counter() - wait_start > max_wait:
                        self._log(tname, "Safety watchdog timeout reached; cancelling cleanly.", level="warning")
                        break
                    if self._locks[second_res].acquire(timeout=0.2):
                        with self._state_lock:
                            self._waiting_for[tname] = None
                            self._holders[second_res] = tname
                            self._thread_states[tname] = "Completed"
                        self._log(tname, f"Acquired {second_res} and completed critical section")
                        self._locks[second_res].release()
                        with self._state_lock:
                            self._holders[second_res] = None
                        return

                with self._state_lock:
                    self._waiting_for[tname] = None
                    self._thread_states[tname] = "Recovered"
            finally:
                self._release_all_lab_locks_by(tname)
                with self._state_lock:
                    if all(s in ("Completed", "Recovered") for s in self._thread_states.values()):
                        self._running = False
                        self._last_outcome = "Recovered cleanly; all held lab locks released."

        def run_ordering_thread(tname: str, req_a: str, req_b: str) -> None:
            ordered = sorted([req_a, req_b])
            try:
                for idx, r in enumerate(ordered):
                    if self._stop_event.is_set():
                        return
                    with self._state_lock:
                        self._waiting_for[tname] = r
                    self._locks[r].acquire()
                    with self._state_lock:
                        self._waiting_for[tname] = None
                        self._holders[r] = tname
                        self._thread_states[tname] = f"Holding {r}"
                    self._log(tname, f"Acquired {r} (global order step {idx+1})")
                    time.sleep(0.15)
                with self._state_lock:
                    self._thread_states[tname] = "Completed"
                self._log(tname, "Completed both ordered resources with zero circular wait")
            finally:
                self._release_all_lab_locks_by(tname)
                with self._state_lock:
                    if all(s == "Completed" for s in self._thread_states.values()):
                        self._running = False
                        self._last_outcome = "Prevention (Resource Ordering): Both threads completed without deadlock."

        def run_timeout_thread(tname: str, first_res: str, second_res: str, backoff: float) -> None:
            attempts = 0
            try:
                while not self._stop_event.is_set() and attempts < 8:
                    attempts += 1
                    self._locks[first_res].acquire()
                    with self._state_lock:
                        self._holders[first_res] = tname
                        self._thread_states[tname] = f"Holding {first_res} (attempt {attempts})"
                    self._log(tname, f"Acquired {first_res} (attempt {attempts})")
                    time.sleep(0.08)

                    with self._state_lock:
                        self._waiting_for[tname] = second_res
                    got_second = self._locks[second_res].acquire(timeout=0.25)
                    if got_second:
                        with self._state_lock:
                            self._waiting_for[tname] = None
                            self._holders[second_res] = tname
                            self._thread_states[tname] = "Completed"
                        self._log(tname, f"Acquired {second_res}; work finished safely!")
                        time.sleep(0.1)
                        self._locks[second_res].release()
                        with self._state_lock:
                            self._holders[second_res] = None
                        self._locks[first_res].release()
                        with self._state_lock:
                            self._holders[first_res] = None
                        return

                    # Failed to acquire second -> release first (break Hold & Wait) and back off
                    with self._state_lock:
                        self._waiting_for[tname] = None
                        self._holders[first_res] = None
                        self._thread_states[tname] = "Backing off"
                    self._locks[first_res].release()
                    self._log(tname, f"Timed out on {second_res}; released {first_res} and backing off {backoff}s")
                    time.sleep(backoff)
            finally:
                self._release_all_lab_locks_by(tname)
                with self._state_lock:
                    if self._thread_states.get(tname) != "Completed":
                        self._thread_states[tname] = "Recovered"
                    if all(s in ("Completed", "Recovered") for s in self._thread_states.values()):
                        self._running = False
                        self._last_outcome = "Prevention (Timed Acquisition + Backoff): Deadlock avoided via lock release."

        if strategy == "deadlock":
            t1 = threading.Thread(target=run_deadlock_thread, args=("Thread-A", res1, res2), name="IMCS-Deadlock-A", daemon=True)
            t2 = threading.Thread(target=run_deadlock_thread, args=("Thread-B", res2, res1), name="IMCS-Deadlock-B", daemon=True)
        elif strategy == "ordering":
            t1 = threading.Thread(target=run_ordering_thread, args=("Thread-A", res1, res2), name="IMCS-Order-A", daemon=True)
            t2 = threading.Thread(target=run_ordering_thread, args=("Thread-B", res2, res1), name="IMCS-Order-B", daemon=True)
        else:
            t1 = threading.Thread(target=run_timeout_thread, args=("Thread-A", res1, res2, 0.12), name="IMCS-Timeout-A", daemon=True)
            t2 = threading.Thread(target=run_timeout_thread, args=("Thread-B", res2, res1, 0.28), name="IMCS-Timeout-B", daemon=True)

        self._workers = [t1, t2]
        t1.start()
        t2.start()

        # Wait briefly so initial lock acquisition & cycle become immediately visible
        time.sleep(0.2)
        return self.get_status()

    def recover_and_reset(self) -> dict[str, Any]:
        self._stop_event.set()
        for w in self._workers:
            if w.is_alive():
                w.join(timeout=1.5)
        self._workers.clear()

        # Ensure all isolated lab locks are completely released
        for res_id, lock_obj in self._locks.items():
            if lock_obj.locked():
                try:
                    lock_obj.release()
                except RuntimeError:
                    pass
            with self._state_lock:
                self._holders[res_id] = None

        with self._state_lock:
            self._running = False
            self._waiting_for = {"Thread-A": None, "Thread-B": None}
            if self._strategy == "deadlock":
                self._thread_states = {"Thread-A": "Recovered", "Thread-B": "Recovered"}
                self._last_outcome = "Cooperative recovery succeeded: threads stopped and all locks released."
            else:
                self._thread_states = {"Thread-A": "Idle", "Thread-B": "Idle"}
                self._last_outcome = "Deadlock laboratory reset."
        return self.get_status()

    def get_status(self) -> dict[str, Any]:
        with self._state_lock:
            cycle = self._detect_cycle_locked()
            deadlock_detected = len(cycle) > 0
            if deadlock_detected:
                self._last_outcome = f"DEADLOCK DETECTED: Circular wait cycle {' → '.join(cycle)}"

            allocation_edges = [
                {"from": res_id, "to": holder, "label": "held by"}
                for res_id, holder in self._holders.items()
                if holder is not None
            ]
            request_edges = [
                {"from": tname, "to": res_id, "label": "waiting for"}
                for tname, res_id in self._waiting_for.items()
                if res_id is not None
            ]

            coffman = [
                {
                    "condition": "1. Mutual Exclusion",
                    "active": True,
                    "detail": "Lab locks allow only one owner thread at a time.",
                },
                {
                    "condition": "2. Hold and Wait",
                    "active": self._strategy != "timeout" and any(
                        self._waiting_for.get(t) and t in self._holders.values()
                        for t in self._waiting_for
                    ),
                    "detail": "Broken by Timeout+Backoff strategy when thread releases held lock.",
                },
                {
                    "condition": "3. No Preemption",
                    "active": self._strategy != "timeout",
                    "detail": "Locks are only released voluntarily or via cooperative recovery.",
                },
                {
                    "condition": "4. Circular Wait",
                    "active": deadlock_detected,
                    "detail": "Broken by Global Resource Ordering (R1 before R2).",
                },
            ]

            return {
                "running": self._running,
                "strategy": self._strategy,
                "deadlock_detected": deadlock_detected,
                "cycle": cycle,
                "outcome": self._last_outcome,
                "resources": [
                    {**r, "held_by": self._holders[r["id"]]} for r in self.RESOURCES
                ],
                "threads": [
                    {
                        "name": tname,
                        "state": self._thread_states[tname],
                        "waiting_for": self._waiting_for[tname],
                        "holding": [r for r, h in self._holders.items() if h == tname],
                    }
                    for tname in ("Thread-A", "Thread-B")
                ],
                "allocation_edges": allocation_edges,
                "request_edges": request_edges,
                "coffman_conditions": coffman,
                "timeline": list(self._timeline)[-25:],
            }


deadlock_lab = DeadlockLab()
