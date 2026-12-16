from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["protocol_version"] == "1.0"


def test_system_status_disables_robot_commands_in_phase1():
    response = client.get("/api/system/status")
    assert response.status_code == 200
    body = response.json()
    assert body["simulation_loaded"] is False
    assert body["robot_commands_enabled"] is False
