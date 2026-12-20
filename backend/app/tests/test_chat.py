"""Automated tests for authentication, authorization, private/group chat, and 5+ concurrent WebSocket clients."""

import threading
import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from backend.app.database import database as db_mod
from backend.app.database.database import create_imcs_engine, init_db
from backend.app.main import create_app


@pytest.fixture()
def test_client(tmp_path, monkeypatch):
    db_file = tmp_path / "chat_test.db"
    test_engine = create_imcs_engine(f"sqlite:///{db_file.as_posix()}")
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    init_db(test_engine)

    import backend.app.services.message_queue as mq_mod
    import backend.app.api.chat as chat_api_mod
    import backend.app.main as main_mod

    monkeypatch.setattr(db_mod, "engine", test_engine)
    monkeypatch.setattr(db_mod, "SessionLocal", TestSession)
    monkeypatch.setattr(mq_mod, "SessionLocal", TestSession)
    monkeypatch.setattr(chat_api_mod, "SessionLocal", TestSession)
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

    with TestClient(app) as client:
        yield client

    test_engine.dispose()


def _register_user(client: TestClient, username: str) -> dict:
    resp = client.post(
        "/api/auth/register",
        json={
            "username": username,
            "email": f"{username}@imcs.local",
            "display_name": username.title(),
            "password": "password123",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_auth_private_isolation_and_group_chat(test_client: TestClient):
    alice = _register_user(test_client, "alice")
    bob = _register_user(test_client, "bob")
    charlie = _register_user(test_client, "charlie")

    alice_hdr = {"Authorization": f"Bearer {alice['access_token']}"}
    bob_hdr = {"Authorization": f"Bearer {bob['access_token']}"}
    charlie_hdr = {"Authorization": f"Bearer {charlie['access_token']}"}

    # Alice opens private chat with Bob
    priv_resp = test_client.post(
        "/api/conversations/private",
        json={"target_user_id": bob["user"]["id"]},
        headers=alice_hdr,
    )
    assert priv_resp.status_code == 200
    priv_id = priv_resp.json()["conversation"]["id"]

    # Alice sends private message
    send_resp = test_client.post(
        f"/api/conversations/{priv_id}/messages",
        json={"content": "Secret hello Bob"},
        headers=alice_hdr,
    )
    assert send_resp.status_code == 200
    msg_data = send_resp.json()["message"]
    assert msg_data["worker_thread"].startswith("IMCS-MsgWorker-")
    assert msg_data["delivery_ms"] >= 0

    # Bob can read it, Charlie MUST get 403 Forbidden
    bob_hist = test_client.get(f"/api/conversations/{priv_id}/messages", headers=bob_hdr)
    assert bob_hist.status_code == 200
    assert any(m["content"] == "Secret hello Bob" for m in bob_hist.json()["messages"])

    charlie_hist = test_client.get(f"/api/conversations/{priv_id}/messages", headers=charlie_hdr)
    assert charlie_hist.status_code == 403

    # Group creation & joining
    grp_resp = test_client.post(
        "/api/conversations/group",
        json={"name": "OS Design Lab", "member_ids": [bob["user"]["id"]]},
        headers=alice_hdr,
    )
    assert grp_resp.status_code == 201
    grp_id = grp_resp.json()["conversation"]["id"]

    join_resp = test_client.post(f"/api/conversations/{grp_id}/join", headers=charlie_hdr)
    assert join_resp.status_code == 200

    grp_msg = test_client.post(
        f"/api/conversations/{grp_id}/messages",
        json={"content": "Welcome to OS Lab"},
        headers=charlie_hdr,
    )
    assert grp_msg.status_code == 200


def test_five_concurrent_websocket_clients(test_client: TestClient):
    users = [_register_user(test_client, f"client_{i}_{uuid.uuid4().hex[:4]}") for i in range(5)]
    first_hdr = {"Authorization": f"Bearer {users[0]['access_token']}"}
    convs = test_client.get("/api/conversations", headers=first_hdr).json()["conversations"]
    broadcast_id = next(c["id"] for c in convs if c["conv_type"] == "broadcast")

    sockets = [test_client.websocket_connect(f"/ws/chat?token={u['access_token']}") for u in users]
    try:
        for ws in sockets:
            ws.__enter__()
            ack = ws.receive_json()
            # Drain initial presence_update frames until connection_ack
            while ack["type"] != "connection_ack":
                ack = ws.receive_json()

        # Each of the 5 clients sends a real-time WebSocket message and waits for ack
        for idx, ws in enumerate(sockets):
            ws.send_json(
                {
                    "type": "chat_message",
                    "conversation_id": broadcast_id,
                    "content": f"Concurrent hello from client {idx}",
                }
            )
            frame = ws.receive_json()
            while frame["type"] != "message_ack":
                frame = ws.receive_json()

        # Verify history persisted all 5 messages
        hist = test_client.get(f"/api/conversations/{broadcast_id}/messages", headers=first_hdr).json()["messages"]
        contents = {m["content"] for m in hist}
        for idx in range(5):
            assert f"Concurrent hello from client {idx}" in contents
    finally:
        for ws in sockets:
            try:
                ws.__exit__(None, None, None)
            except Exception:
                pass
