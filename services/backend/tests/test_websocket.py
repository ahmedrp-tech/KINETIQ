from fastapi.testclient import TestClient
from app.main import app, is_allowed_websocket_origin

client = TestClient(app)
ALLOWED_HEADERS = {
    "origin": "http://127.0.0.1:3000",
    "host": "127.0.0.1:8000",
}


def test_websocket_handshake_accepts_allowed_origin():
    with client.websocket_connect("/ws/control", headers=ALLOWED_HEADERS) as websocket:
        websocket.send_json({
            "protocol_version": "1.0",
            "type": "client_hello",
            "session_id": "test-session",
            "seq": 1,
            "timestamp_ms": 1.0,
            "payload": {},
        })
        message = websocket.receive_json()
        assert message["type"] == "server_hello"
        assert message["payload"]["robot_commands_enabled"] is False


def test_clock_ping_returns_server_receive_and_send_clocks():
    with client.websocket_connect("/ws/control", headers=ALLOWED_HEADERS) as websocket:
        websocket.send_json({
            "protocol_version": "1.0",
            "type": "clock_ping",
            "session_id": "clock-session",
            "seq": 1,
            "timestamp_ms": 10.0,
            "payload": {"client_send_monotonic_ms": 10.0},
        })
        message = websocket.receive_json()
        assert message["type"] == "clock_pong"
        assert message["payload"]["server_receive_monotonic_ns"] > 0
        assert message["server_monotonic_ns"] > 0


def test_websocket_rejects_out_of_order_sequence():
    with client.websocket_connect("/ws/control", headers=ALLOWED_HEADERS) as websocket:
        base = {
            "protocol_version": "1.0",
            "session_id": "sequence-session",
            "timestamp_ms": 1.0,
            "payload": {},
        }
        websocket.send_json({**base, "type": "client_hello", "seq": 2})
        assert websocket.receive_json()["type"] == "server_hello"
        websocket.send_json({**base, "type": "ping", "seq": 1})
        response = websocket.receive_json()
        assert response["type"] == "error"
        assert response["payload"]["code"] == "out_of_order_sequence"


def test_origin_policy_rejects_untrusted_origin():
    assert not is_allowed_websocket_origin("https://untrusted.example", "127.0.0.1:8000")


def test_origin_policy_rejects_host_prefix_spoof():
    assert not is_allowed_websocket_origin("http://127.0.0.1:3000", "127.0.0.1.evil:8000")
