"""Module 3: Mutual Exclusion and Synchronization Laboratory."""

from __future__ import annotations

from datetime import datetime, timezone
import threading
import time
from typing import Any

from backend.app.core.event_manager import event_manager


class SynchronizationLab:
    """
    Demonstrates:
    A. Reproducible race condition on an unprotected shared counter.
    B. Mutual exclusion using threading.Lock or threading.RLock.
    C. Bounded concurrent resource access using threading.Semaphore(k).
    D. Producer/consumer state signaling using threading.Condition.
    """

    def __init__(self) -> None:
        self._history_lock = threading.Lock()
        self._last_counter_runs: list[dict[str, Any]] = []
        self._last_semaphore_run: dict[str, Any] | None = None
        self._last_condition_run: dict[str, Any] | None = None

    def run_counter_experiment(
        self,
        threads: int = 6,
        operations_per_thread: int = 120,
        mode: str = "unsynchronized",  # unsynchronized | lock | rlock
    ) -> dict[str, Any]:
        threads = max(2, min(threads, 16))
        operations_per_thread = max(10, min(operations_per_thread, 1000))
        if mode not in ("unsynchronized", "lock", "rlock"):
            mode = "unsynchronized"

        expected = threads * operations_per_thread
        shared_counter = 0
        barrier = threading.Barrier(threads)
        mutex = threading.RLock() if mode == "rlock" else threading.Lock()
        use_sync = mode in ("lock", "rlock")

        def worker_unsync() -> None:
            nonlocal shared_counter
            barrier.wait(timeout=5.0)
            for _ in range(operations_per_thread):
                # Deliberate read-yield-write critical section to make OS context-switch race reproducible
                snapshot = shared_counter
                time.sleep(0.0001)
                shared_counter = snapshot + 1

        def worker_sync() -> None:
            nonlocal shared_counter
            barrier.wait(timeout=5.0)
            for _ in range(operations_per_thread):
                with mutex:
                    if mode == "rlock":
                        # Demonstrate reentrant acquisition by the same owner thread
                        with mutex:
                            snapshot = shared_counter
                            time.sleep(0.0001)
                            shared_counter = snapshot + 1
                    else:
                        snapshot = shared_counter
                        time.sleep(0.0001)
                        shared_counter = snapshot + 1

        target_fn = worker_sync if use_sync else worker_unsync
        workers = [
            threading.Thread(target=target_fn, name=f"IMCS-SyncWorker-{i+1}", daemon=True)
            for i in range(threads)
        ]

        start_mono = time.perf_counter()
        for w in workers:
            w.start()
        for w in workers:
            w.join(timeout=15.0)
        duration_ms = round((time.perf_counter() - start_mono) * 1000.0, 2)

        consistent = shared_counter == expected
        lost_updates = expected - shared_counter
        record = {
            "experiment": "Mutual Exclusion" if use_sync else "Race Condition",
            "mode": mode,
            "synchronization_enabled": use_sync,
            "threads": threads,
            "operations_per_thread": operations_per_thread,
            "expected_result": expected,
            "actual_result": shared_counter,
            "lost_updates": lost_updates,
            "consistent": consistent,
            "duration_ms": duration_ms,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        with self._history_lock:
            self._last_counter_runs.append(record)
            self._last_counter_runs = self._last_counter_runs[-10:]

        event_manager.publish(
            category="synchronization",
            level="info" if consistent else "warning",
            message=f"Counter test ({mode}): expected={expected}, actual={shared_counter}, consistent={consistent}.",
        )
        return record

    def run_semaphore_experiment(
        self,
        threads: int = 8,
        max_concurrent: int = 3,
        hold_ms: int = 180,
    ) -> dict[str, Any]:
        threads = max(2, min(threads, 20))
        max_concurrent = max(1, min(max_concurrent, threads))
        hold_ms = max(30, min(hold_ms, 1000))

        sem = threading.Semaphore(max_concurrent)
        meter_lock = threading.Lock()
        active_holders = 0
        peak_holders = 0
        limit_violated = False
        access_log: list[dict[str, Any]] = []
        barrier = threading.Barrier(threads)

        def db_user(idx: int) -> None:
            nonlocal active_holders, peak_holders, limit_violated
            tname = f"DB-Client-{idx}"
            barrier.wait(timeout=5.0)
            wait_start = time.perf_counter()
            with sem:
                wait_ms = round((time.perf_counter() - wait_start) * 1000.0, 2)
                with meter_lock:
                    active_holders += 1
                    if active_holders > peak_holders:
                        peak_holders = active_holders
                    if active_holders > max_concurrent:
                        limit_violated = True
                    concurrent_now = active_holders

                time.sleep(hold_ms / 1000.0)

                with meter_lock:
                    active_holders -= 1
                    access_log.append(
                        {
                            "thread": tname,
                            "concurrent_inside": concurrent_now,
                            "wait_ms": wait_ms,
                            "hold_ms": hold_ms,
                        }
                    )

        workers = [
            threading.Thread(target=db_user, args=(i + 1,), name=f"IMCS-SemClient-{i+1}", daemon=True)
            for i in range(threads)
        ]

        start_mono = time.perf_counter()
        for w in workers:
            w.start()
        for w in workers:
            w.join(timeout=15.0)
        duration_ms = round((time.perf_counter() - start_mono) * 1000.0, 2)

        result = {
            "experiment": "Semaphore Resource Pool",
            "total_threads": threads,
            "semaphore_limit": max_concurrent,
            "peak_concurrent_holders": peak_holders,
            "limit_respected": (not limit_violated) and peak_holders <= max_concurrent,
            "duration_ms": duration_ms,
            "access_log": access_log,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        with self._history_lock:
            self._last_semaphore_run = result

        event_manager.publish(
            category="synchronization",
            message=f"Semaphore({max_concurrent}) test with {threads} threads: peak={peak_holders}, respected={result['limit_respected']}.",
        )
        return result

    def run_condition_experiment(self, waiters: int = 3) -> dict[str, Any]:
        waiters = max(1, min(waiters, 8))
        cond = threading.Condition()
        ready = False
        waiting_count = 0
        events: list[dict[str, Any]] = []
        ev_lock = threading.Lock()

        def waiter_fn(idx: int) -> None:
            nonlocal waiting_count
            name = f"Waiter-{idx}"
            with cond:
                waiting_count += 1
                with ev_lock:
                    events.append({"thread": name, "action": "Waiting on Condition.wait()", "ts": time.perf_counter()})
                cond.notify_all()
                while not ready:
                    cond.wait(timeout=3.0)
                with ev_lock:
                    events.append({"thread": name, "action": "Woken via notify_all()", "ts": time.perf_counter()})

        threads = [
            threading.Thread(target=waiter_fn, args=(i + 1,), name=f"IMCS-CondWaiter-{i+1}", daemon=True)
            for i in range(waiters)
        ]
        t0 = time.perf_counter()
        for t in threads:
            t.start()

        with cond:
            cond.wait_for(lambda: waiting_count == waiters, timeout=5.0)
            time.sleep(0.08)
            ready = True
            events.append({"thread": "Notifier", "action": "Set predicate ready=True & called notify_all()", "ts": time.perf_counter()})
            cond.notify_all()

        for t in threads:
            t.join(timeout=5.0)

        normalized = [
            {"thread": e["thread"], "action": e["action"], "offset_ms": round((e["ts"] - t0) * 1000.0, 2)}
            for e in events
        ]
        result = {
            "experiment": "Condition Variable Signaling",
            "waiters": waiters,
            "all_woken": sum(1 for e in normalized if "Woken" in e["action"]) == waiters,
            "events": normalized,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        with self._history_lock:
            self._last_condition_run = result
        return result

    def reset(self) -> dict[str, Any]:
        with self._history_lock:
            self._last_counter_runs.clear()
            self._last_semaphore_run = None
            self._last_condition_run = None
        return self.get_status()

    def get_status(self) -> dict[str, Any]:
        with self._history_lock:
            return {
                "counter_runs": list(self._last_counter_runs),
                "semaphore_run": self._last_semaphore_run,
                "condition_run": self._last_condition_run,
            }


synchronization_lab = SynchronizationLab()
