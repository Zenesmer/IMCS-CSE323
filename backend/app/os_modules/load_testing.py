"""Module 6: Real Concurrent-Client Performance Analytics & Load Testing."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
import os
import threading
import time
from typing import Any
import uuid
import psutil
import websockets

from backend.app.config import get_settings
from backend.app.core.event_manager import event_manager
from backend.app.core.security import create_access_token, hash_password
from backend.app.database.database import SessionLocal
from backend.app.database.repositories import (
    ConversationRepository,
    PerformanceRunRepository,
    UserRepository,
)
from backend.app.services.chat_service import ChatService
from backend.app.services.message_queue import message_queue_pipeline


class LoadTester:
    """
    Executes real concurrent client load tests against IMCS and measures actual:
    - Queue waiting time (ms)
    - Server processing time (ms)
    - End-to-end delivery latency (ms) [min / avg / max]
    - Throughput (messages/sec)
    - Success vs failed counts
    - psutil system CPU % and process RSS memory (MB) over time
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._running = False
        self._last_progress: dict[str, Any] = {"running": False, "completed": 0, "total": 0}

    def _ensure_load_users(self, count: int) -> tuple[list[tuple[int, str, str]], int]:
        """Create/reuse synthetic load-test user accounts in SQLite and return (id, username, jwt) + broadcast_id."""
        with SessionLocal() as db:
            broadcast = ConversationRepository.get_or_create_global_broadcast(db)
            broadcast_id = broadcast.id
            pw_hash = hash_password("loadtest-pass-2026")
            accounts: list[tuple[int, str, str]] = []
            for idx in range(1, count + 1):
                uname = f"loadbot_{idx}"
                user = UserRepository.get_by_username(db, uname)
                if not user:
                    user = UserRepository.create(
                        db=db,
                        username=uname,
                        email=f"{uname}@loadtest.imcs",
                        display_name=f"Load Bot {idx}",
                        password_hash=pw_hash,
                    )
                ConversationRepository.ensure_member(db, broadcast_id, user.id)
                token = create_access_token(user.id, user.username)
                accounts.append((user.id, user.username, token))
            return accounts, broadcast_id

    def run_load_test(
        self,
        client_count: int = 10,
        messages_per_client: int = 5,
        run_name: str | None = None,
        ws_base_url: str | None = None,
        transport: str = "websocket",  # websocket | direct_pipeline (fallback for headless unit tests)
    ) -> dict[str, Any]:
        client_count = max(1, min(client_count, 100))
        messages_per_client = max(1, min(messages_per_client, 20))
        total_expected = client_count * messages_per_client

        with self._lock:
            if self._running:
                raise RuntimeError("A load test is already in progress.")
            self._running = True
            self._last_progress = {"running": True, "completed": 0, "total": total_expected}

        settings = get_settings()
        label = run_name.strip() if run_name else f"{client_count} Clients × {messages_per_client} Msgs"
        target_ws_base = ws_base_url or f"ws://{settings.host}:{settings.port}"
        proc = psutil.Process(os.getpid())
        psutil.cpu_percent(interval=None)

        try:
            accounts, broadcast_id = self._ensure_load_users(client_count)
            latencies: list[float] = []
            processing_times: list[float] = []
            queue_wait_times: list[float] = []
            success_count = 0
            failed_count = 0
            metrics_lock = threading.Lock()
            timeseries: list[dict[str, Any]] = []
            sample_stop = threading.Event()
            t_start = time.perf_counter()

            def sampler() -> None:
                while not sample_stop.is_set():
                    elapsed = round(time.perf_counter() - t_start, 2)
                    cpu = round(psutil.cpu_percent(interval=None), 1)
                    mem_mb = round(proc.memory_info().rss / (1024 * 1024), 2)
                    qsize = message_queue_pipeline.get_stats()["current_size"]
                    with metrics_lock:
                        done = success_count + failed_count
                    timeseries.append(
                        {
                            "t_sec": elapsed,
                            "cpu_pct": cpu,
                            "memory_mb": mem_mb,
                            "queue_size": qsize,
                            "completed": done,
                        }
                    )
                    sample_stop.wait(timeout=0.2)

            sampler_thread = threading.Thread(target=sampler, name="IMCS-LoadSampler", daemon=True)
            sampler_thread.start()

            async def run_ws_clients() -> None:
                nonlocal success_count, failed_count

                async def one_client(uid: int, uname: str, tok: str) -> None:
                    nonlocal success_count, failed_count
                    url = f"{target_ws_base}/ws/chat?token={tok}"
                    try:
                        async with websockets.connect(url, open_timeout=8, close_timeout=2) as ws:
                            # Wait for connection_ack
                            while True:
                                raw = await asyncio.wait_for(ws.recv(), timeout=5.0)
                                frame = json.loads(raw)
                                if frame.get("type") == "connection_ack":
                                    break

                            for m_idx in range(messages_per_client):
                                send_t0 = time.perf_counter()
                                await ws.send(
                                    json.dumps(
                                        {
                                            "type": "chat_message",
                                            "conversation_id": broadcast_id,
                                            "content": f"[LoadTest] @{uname} msg #{m_idx+1} ({uuid.uuid4().hex[:6]})",
                                        }
                                    )
                                )
                                while True:
                                    raw = await asyncio.wait_for(ws.recv(), timeout=10.0)
                                    frame = json.loads(raw)
                                    if frame.get("type") == "message_ack":
                                        e2e_ms = (time.perf_counter() - send_t0) * 1000.0
                                        srv_ms = float(frame.get("delivery_ms", e2e_ms))
                                        with metrics_lock:
                                            success_count += 1
                                            latencies.append(e2e_ms)
                                            processing_times.append(srv_ms)
                                            self._last_progress["completed"] = success_count + failed_count
                                        break
                                    elif frame.get("type") == "error":
                                        with metrics_lock:
                                            failed_count += 1
                                            self._last_progress["completed"] = success_count + failed_count
                                        break
                    except Exception:
                        with metrics_lock:
                            failed_count += messages_per_client
                            self._last_progress["completed"] = success_count + failed_count

                await asyncio.gather(*(one_client(u, n, t) for u, n, t in accounts))

            def run_direct_pipeline_clients() -> None:
                nonlocal success_count, failed_count
                barrier = threading.Barrier(client_count)

                def client_thread(uid: int, uname: str) -> None:
                    nonlocal success_count, failed_count
                    barrier.wait(timeout=10.0)
                    for m_idx in range(messages_per_client):
                        send_t0 = time.perf_counter()
                        try:
                            with SessionLocal() as db:
                                user_obj = UserRepository.get_by_id(db, uid)
                                res = ChatService.send_message(
                                    db,
                                    user_obj,  # type: ignore[arg-type]
                                    broadcast_id,
                                    f"[LoadTest-Pipeline] @{uname} msg #{m_idx+1}",
                                )
                            e2e_ms = (time.perf_counter() - send_t0) * 1000.0
                            with metrics_lock:
                                success_count += 1
                                latencies.append(e2e_ms)
                                processing_times.append(float(res.get("processing_ms", 0.0)))
                                queue_wait_times.append(float(res.get("queue_wait_ms", 0.0)))
                                self._last_progress["completed"] = success_count + failed_count
                        except Exception:
                            with metrics_lock:
                                failed_count += 1
                                self._last_progress["completed"] = success_count + failed_count

                workers = [
                    threading.Thread(target=client_thread, args=(u, n), name=f"IMCS-LoadClient-{u}", daemon=True)
                    for u, n, _ in accounts
                ]
                for w in workers:
                    w.start()
                for w in workers:
                    w.join(timeout=30.0)

            if transport == "websocket":
                asyncio.run(run_ws_clients())
            else:
                run_direct_pipeline_clients()

            total_elapsed_s = max(time.perf_counter() - t_start, 0.001)
            sample_stop.set()
            sampler_thread.join(timeout=2.0)

            # Pull queue_wait_ms from recent pipeline records if WS mode didn't carry per-ack queue_wait_ms
            if not queue_wait_times:
                recent = message_queue_pipeline.get_stats().get("recent_records", [])
                queue_wait_times = [float(r["queue_wait_ms"]) for r in recent[-max(1, success_count):]]
                if not processing_times:
                    processing_times = [float(r["processing_ms"]) for r in recent[-max(1, success_count):]]

            avg_lat = round(sum(latencies) / len(latencies), 3) if latencies else 0.0
            min_lat = round(min(latencies), 3) if latencies else 0.0
            max_lat = round(max(latencies), 3) if latencies else 0.0
            avg_proc = round(sum(processing_times) / len(processing_times), 3) if processing_times else 0.0
            avg_qwait = round(sum(queue_wait_times) / len(queue_wait_times), 3) if queue_wait_times else 0.0
            throughput = round(success_count / total_elapsed_s, 2)
            peak_cpu = max((p["cpu_pct"] for p in timeseries), default=round(psutil.cpu_percent(interval=None), 1))
            peak_mem = max((p["memory_mb"] for p in timeseries), default=round(proc.memory_info().rss / (1024 * 1024), 2))

            with SessionLocal() as db:
                saved = PerformanceRunRepository.create(
                    db=db,
                    run_name=label,
                    client_count=client_count,
                    messages_per_client=messages_per_client,
                    avg_processing_ms=avg_proc,
                    avg_latency_ms=avg_lat,
                    min_latency_ms=min_lat,
                    max_latency_ms=max_lat,
                    throughput_mps=throughput,
                    total_success=success_count,
                    total_failed=failed_count,
                    avg_queue_wait_ms=avg_qwait,
                    peak_cpu_pct=peak_cpu,
                    peak_memory_mb=peak_mem,
                    timeseries_json=json.dumps(timeseries),
                )
                dto = self.serialize_run(saved)

            event_manager.publish(
                category="analytics",
                message=f"Load test '{label}' finished: {success_count}/{total_expected} OK, {throughput} msg/s, avg={avg_lat} ms.",
            )
            return dto
        finally:
            with self._lock:
                self._running = False
                self._last_progress["running"] = False

    @staticmethod
    def serialize_run(run) -> dict[str, Any]:
        try:
            ts = json.loads(run.timeseries_json or "[]")
        except Exception:
            ts = []
        return {
            "id": run.id,
            "run_name": run.run_name,
            "client_count": run.client_count,
            "messages_per_client": run.messages_per_client,
            "avg_processing_ms": run.avg_processing_ms,
            "avg_latency_ms": run.avg_latency_ms,
            "min_latency_ms": run.min_latency_ms,
            "max_latency_ms": run.max_latency_ms,
            "throughput_mps": run.throughput_mps,
            "total_success": run.total_success,
            "total_failed": run.total_failed,
            "avg_queue_wait_ms": run.avg_queue_wait_ms,
            "peak_cpu_pct": run.peak_cpu_pct,
            "peak_memory_mb": run.peak_memory_mb,
            "timeseries": ts,
            "created_at": run.created_at.isoformat(),
        }

    def get_progress(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._last_progress)


load_tester = LoadTester()
