"""Monitoring and health endpoints."""

from datetime import datetime, timezone
import os
import threading
import time
from fastapi import APIRouter
import psutil

from backend.app.config import get_settings
from backend.app.core.event_manager import event_manager
from backend.app.core.websocket_manager import websocket_manager
from backend.app.os_modules.resource_monitor import resource_monitor
from backend.app.services.message_queue import message_queue_pipeline

router = APIRouter(tags=["Monitoring"])


@router.get("/api/health")
def health_check() -> dict:
    settings = get_settings()
    snap = resource_monitor.collect_snapshot(record_history=False)
    return {
        "status": "ok",
        "app_name": settings.app_name,
        "version": settings.app_version,
        "pid": snap["process"]["pid"],
        "uptime_seconds": snap["uptime_seconds"],
        "started_at": snap["started_at"],
        "active_threads": snap["application"]["python_thread_count"],
        "connected_users": snap["application"]["connected_users"],
        "pending_messages": snap["application"]["pipeline_queue_size"],
        "queue_utilization_pct": snap["application"]["pipeline_utilization_pct"],
        "system_cpu_pct": snap["system"]["cpu_utilization_pct"],
        "system_memory_pct": snap["system"]["memory_utilization_pct"],
    }


@router.get("/api/monitoring/metrics")
def get_system_metrics() -> dict:
    """Return full whole-system, backend-process, IMCS-application metrics, active threads, and rolling history."""
    return resource_monitor.get_full_metrics()


@router.get("/api/events/recent")
def recent_events(limit: int = 40) -> dict:
    return {"events": event_manager.get_recent_events(limit=min(max(limit, 1), 150))}
