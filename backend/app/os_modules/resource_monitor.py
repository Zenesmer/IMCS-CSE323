"""Module 5: Real Process, Thread, and System Resource Monitoring via psutil."""

from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
import os
import threading
import time
from typing import Any
import psutil

from backend.app.core.websocket_manager import websocket_manager
from backend.app.services.message_queue import message_queue_pipeline


class ResourceMonitor:
    """
    Collects genuine OS & process metrics via psutil, clearly separating:
    1. Whole-system metrics (CPU, total/available RAM, network I/O)
    2. Backend process metrics (PID, process CPU %, RSS/VMS RAM, OS thread count)
    3. IMCS application metrics (WebSocket sessions, bounded queue utilization)
    """

    def __init__(self, history_size: int = 60) -> None:
        self._lock = threading.Lock()
        self._process = psutil.Process(os.getpid())
        self._started_mono = time.monotonic()
        self._started_utc = datetime.now(timezone.utc)
        self._history: deque[dict[str, Any]] = deque(maxlen=history_size)
        self._stop_event = threading.Event()
        self._sampler_thread: threading.Thread | None = None

        # Prime psutil CPU counters
        psutil.cpu_percent(interval=None)
        self._process.cpu_percent(interval=None)

    def start(self) -> None:
        with self._lock:
            if self._sampler_thread and self._sampler_thread.is_alive():
                return
            self._stop_event.clear()
            self._sampler_thread = threading.Thread(
                target=self._sample_loop,
                name="IMCS-SysMonitor",
                daemon=True,
            )
            self._sampler_thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._sampler_thread and self._sampler_thread.is_alive():
            self._sampler_thread.join(timeout=2.0)

    def _sample_loop(self) -> None:
        while not self._stop_event.is_set():
            snap = self.collect_snapshot(record_history=True)
            _ = snap
            self._stop_event.wait(timeout=1.5)

    @staticmethod
    def _infer_thread_assignment(name: str) -> tuple[str, str]:
        if name == "MainThread":
            return ("FastAPI / Uvicorn Event Loop", "Running")
        if name.startswith("IMCS-MsgWorker-"):
            return ("Message Queue Consumer Worker", "Active")
        if name.startswith("IMCS-LabThread-"):
            return ("Module 1 Threading Lab Task", "Active")
        if name.startswith("IMCS-PC-"):
            return ("Module 2 Producer-Consumer Worker", "Active")
        if name.startswith("IMCS-Deadlock-") or name.startswith("IMCS-Order-") or name.startswith("IMCS-Timeout-"):
            return ("Module 4 Deadlock Lab Thread", "Active")
        if name == "IMCS-SysMonitor":
            return ("Module 5 psutil Sampler", "Running")
        if name.startswith("IMCS-LoadTest"):
            return ("Module 6 Load Test Runner", "Running")
        if "AnyIO" in name or "ThreadPoolExecutor" in name:
            return ("FastAPI Sync-Route Worker Pool", "Active")
        return ("Runtime / Library Thread", "Alive")

    def get_active_threads(self) -> list[dict[str, Any]]:
        pipeline_states = message_queue_pipeline.get_stats().get("worker_states", {})
        threads_info = []
        for t in threading.enumerate():
            assignment, default_status = self._infer_thread_assignment(t.name)
            status = pipeline_states.get(t.name, default_status)
            threads_info.append(
                {
                    "name": t.name,
                    "ident": t.ident,
                    "native_id": getattr(t, "native_id", None),
                    "daemon": t.daemon,
                    "alive": t.is_alive(),
                    "status": status,
                    "assignment": assignment,
                }
            )
        threads_info.sort(key=lambda x: x["name"])
        return threads_info

    def collect_snapshot(self, record_history: bool = False) -> dict[str, Any]:
        vm = psutil.virtual_memory()
        sys_cpu = round(psutil.cpu_percent(interval=None), 1)
        proc_cpu_raw = round(self._process.cpu_percent(interval=None), 1)
        mem_info = self._process.memory_info()
        net = psutil.net_io_counters()
        pipeline = message_queue_pipeline.get_stats()
        uptime = round(time.monotonic() - self._started_mono, 2)

        snapshot = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "uptime_seconds": uptime,
            "started_at": self._started_utc.isoformat(),
            "system": {
                "cpu_utilization_pct": sys_cpu,
                "cpu_cores_logical": psutil.cpu_count(logical=True) or 1,
                "cpu_cores_physical": psutil.cpu_count(logical=False) or 1,
                "memory_utilization_pct": round(vm.percent, 1),
                "memory_total_mb": round(vm.total / (1024 * 1024), 1),
                "memory_available_mb": round(vm.available / (1024 * 1024), 1),
                "memory_used_mb": round(vm.used / (1024 * 1024), 1),
                "net_sent_mb": round(net.bytes_sent / (1024 * 1024), 2) if net else 0.0,
                "net_recv_mb": round(net.bytes_recv / (1024 * 1024), 2) if net else 0.0,
            },
            "process": {
                "pid": self._process.pid,
                "cpu_pct": proc_cpu_raw,
                "memory_rss_mb": round(mem_info.rss / (1024 * 1024), 2),
                "memory_vms_mb": round(mem_info.vms / (1024 * 1024), 2),
                "os_thread_count": self._process.num_threads(),
            },
            "application": {
                "connected_users": len(websocket_manager.get_online_user_ids()),
                "active_ws_sessions": len(websocket_manager.get_online_sessions()),
                "python_thread_count": threading.active_count(),
                "pipeline_queue_size": pipeline["current_size"],
                "pipeline_queue_capacity": pipeline["capacity"],
                "pipeline_utilization_pct": pipeline["utilization_pct"],
                "total_messages_processed": pipeline["total_processed"],
            },
        }

        if record_history:
            with self._lock:
                self._history.append(
                    {
                        "time": datetime.now(timezone.utc).strftime("%H:%M:%S"),
                        "system_cpu_pct": sys_cpu,
                        "process_cpu_pct": proc_cpu_raw,
                        "system_memory_pct": round(vm.percent, 1),
                        "process_rss_mb": snapshot["process"]["memory_rss_mb"],
                        "threads": snapshot["application"]["python_thread_count"],
                    }
                )
        return snapshot

    def get_full_metrics(self) -> dict[str, Any]:
        snap = self.collect_snapshot(record_history=False)
        with self._lock:
            history = list(self._history)
        return {
            **snap,
            "threads": self.get_active_threads(),
            "history": history,
        }


resource_monitor = ResourceMonitor()
