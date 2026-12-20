"""Tests for Module 5 (psutil monitoring) and Module 6 (real concurrent load testing & CSV export)."""

import socket
import threading
import time
import pytest
import uvicorn
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from backend.app.database import database as db_mod
from backend.app.database.database import create_imcs_engine, init_db
from backend.app.main import create_app
from backend.app.os_modules.resource_monitor import ResourceMonitor


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_resource_monitor_separates_system_process_and_app_metrics():
    mon = ResourceMonitor(history_size=10)
    mon.start()
    time.sleep(0.3)
    metrics = mon.get_full_metrics()
    mon.stop()

    assert metrics["process"]["pid"] > 0
    assert metrics["process"]["memory_rss_mb"] > 0
    assert metrics["system"]["memory_total_mb"] > metrics["process"]["memory_rss_mb"]
    assert metrics["system"]["cpu_cores_logical"] >= 1
    assert len(metrics["threads"]) >= 1
    assert any(t["name"] == "MainThread" for t in metrics["threads"])


def test_real_websocket_load_test_and_csv_export(tmp_path, monkeypatch):
    db_file = tmp_path / "load_test.db"
    test_engine = create_imcs_engine(f"sqlite:///{db_file.as_posix()}")
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    init_db(test_engine)

    import backend.app.services.message_queue as mq_mod
    import backend.app.api.chat as chat_api_mod
    import backend.app.os_modules.load_testing as lt_mod
    import backend.app.main as main_mod

    monkeypatch.setattr(db_mod, "engine", test_engine)
    monkeypatch.setattr(db_mod, "SessionLocal", TestSession)
    monkeypatch.setattr(mq_mod, "SessionLocal", TestSession)
    monkeypatch.setattr(chat_api_mod, "SessionLocal", TestSession)
    monkeypatch.setattr(lt_mod, "SessionLocal", TestSession)
    monkeypatch.setattr(main_mod, "SessionLocal", TestSession)
    monkeypatch.setattr(main_mod, "init_db", lambda: init_db(test_engine))

    def _override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app = create_app()
    app.dependency_overrides[db_mod.get_db] = _override_get_db

    port = _find_free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    srv_thread = threading.Thread(target=server.run, daemon=True)
    srv_thread.start()

    # Wait for server socket
    deadline = time.time() + 10.0
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    assert server.started

    try:
        import httpx

        base = f"http://127.0.0.1:{port}"
        resp = httpx.post(
            f"{base}/api/analytics/load-test",
            json={"client_count": 5, "messages_per_client": 3, "run_name": "Pytest 5x3", "transport": "websocket"},
            timeout=20.0,
        )
        assert resp.status_code == 200, resp.text
        run = resp.json()["run"]
        assert run["client_count"] == 5
        assert run["total_success"] == 15
        assert run["total_failed"] == 0
        assert run["throughput_mps"] > 0
        assert run["avg_latency_ms"] > 0
        assert run["peak_memory_mb"] > 0

        csv_resp = httpx.get(f"{base}/api/analytics/runs/export/csv", timeout=10.0)
        assert csv_resp.status_code == 200
        assert "Pytest 5x3" in csv_resp.text
    finally:
        server.should_exit = True
        srv_thread.join(timeout=5.0)
        test_engine.dispose()
