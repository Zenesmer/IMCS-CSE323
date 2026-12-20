"""Phase 1 smoke tests for FastAPI health, database initialization, event manager, and clean shutdown."""

import threading
import time
from fastapi.testclient import TestClient
from backend.app.main import create_app


def test_health_and_events():
    app = create_app()
    with TestClient(app) as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["pid"] > 0
        assert data["active_threads"] >= 1

        ev_resp = client.get("/api/events/recent")
        assert ev_resp.status_code == 200
        events = ev_resp.json()["events"]
        assert any(e["category"] == "system" for e in events)

    # Allow brief moment for daemon worker join on lifespan exit
    time.sleep(0.1)
    leaked = [t.name for t in threading.enumerate() if t.name.startswith("IMCS-")]
    assert leaked == [], f"Unmanaged IMCS threads left after shutdown: {leaked}"
