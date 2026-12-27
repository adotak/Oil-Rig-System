import pytest
from starlette.websockets import WebSocketDisconnect

import main


def test_login(client):
    good = client.post("/api/token", data={"username": "viewer", "password": "password123"})
    assert good.json()["role"] == "Viewer"
    assert client.post("/api/token", data={"username": "viewer", "password": "nope"}).status_code == 401
    assert client.post("/api/token", data={"username": "viewer", "password": "x" * 200}).status_code == 401


@pytest.mark.parametrize("path", ["/api/equipment", "/api/history/V-101"])
def test_data_needs_a_login(client, path):
    assert client.get(path).status_code == 401


def test_only_admins_can_shut_down(client, login):
    body = {"equipment_id": "V-101"}
    assert client.post("/api/esd", json=body).status_code == 401
    assert client.post("/api/esd", json=body, headers=login("viewer")).status_code == 403
    assert client.post("/api/esd", json=body, headers=login("admin")).json()["status"] == "esd_triggered"
    assert client.post("/api/esd", json={"equipment_id": "X-9"}, headers=login("admin")).status_code == 404


def test_dispatch_says_when_no_robot_is_free(client, login):
    viewer = login("viewer")
    codes = [client.post("/api/dispatch", json={"sector": "D"}, headers=viewer).status_code for _ in range(4)]
    assert codes[-1] == 409
    assert client.post("/api/dispatch", json={"sector": "Z"}, headers=viewer).status_code == 422


def test_live_feed_needs_a_token(client, login):
    with pytest.raises(WebSocketDisconnect), client.websocket_connect("/ws?token=bad") as ws:
        ws.receive_text()
    token = login("viewer")["Authorization"].split()[1]
    with client.websocket_connect(f"/ws?token={token}"):
        assert len(main.manager.active) == 1


def test_history_and_chat_use_live_data(client, login):
    viewer = login("viewer")
    main.run_tick()
    main.run_tick()
    history = client.get("/api/history/V-101", headers=viewer).json()
    assert len(history) >= 2 and history[-1]["timestamp"].endswith("Z")

    def ask(message):
        return client.post("/api/chat", json={"message": message}, headers=viewer).json()["reply"]

    assert "V-101" in ask("How is V-101 doing?")
    assert "battery" in ask("Where are the robots?")
    assert not ask("Which machine is this?").startswith("Hello")  # "which" contains "hi"
