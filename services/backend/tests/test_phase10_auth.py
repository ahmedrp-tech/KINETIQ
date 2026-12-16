import sqlite3
from fastapi.testclient import TestClient
from app.main import app
from app import auth
from starlette.websockets import WebSocketDisconnect
import pytest

HEADERS = {"origin": "http://127.0.0.1:3000"}
ACCOUNT = {"username": "Ahmed", "password": "robot-test-pass"}

def test_registration_password_hash_cookie_and_logout():
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:
        assert c.get("/api/auth/status").json() == {"configured": False, "user": None}
        assert c.post("/api/auth/register", json=ACCOUNT).status_code == 403
        assert c.post("/api/auth/register", headers=HEADERS, json={"username": "abc", "password": "short"}).status_code == 400
        r = c.post("/api/auth/register", headers=HEADERS, json=ACCOUNT)
        assert r.status_code == 200 and "httponly" in r.headers["set-cookie"].lower()
        assert "samesite=strict" in r.headers["set-cookie"].lower()
        assert r.json()["user"] == {"username": "Ahmed"}
        with sqlite3.connect(auth.auth.path) as db:
            salt, password_hash = db.execute("SELECT salt,password_hash FROM operator").fetchone()
            assert len(salt) ==16 and len(password_hash) ==32
            assert password_hash != ACCOUNT["password"].encode()
        assert c.get("/api/auth/status").json()["user"]["username"] == "Ahmed"
        assert c.post("/api/auth/register", headers=HEADERS, json=ACCOUNT).status_code == 409
        cookie = c.cookies.get(auth.COOKIE)
        assert c.post("/api/auth/logout", headers=HEADERS).status_code == 200
        assert auth.auth.user(cookie) is None
        assert c.get("/api/auth/status").json()["user"] is None
        assert c.get("/api/experiments").status_code == 401
        assert c.post("/api/auth/login", headers=HEADERS, json={**ACCOUNT, "password":"wrongpass"}).status_code == 401
        assert c.post("/api/auth/login", headers=HEADERS, json=ACCOUNT).status_code == 200
        assert c.cookies.get(auth.COOKIE) != cookie

def test_origin_and_session_replacement():
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:
        assert c.post("/api/auth/register", headers={"origin":"https://evil.test"}, json=ACCOUNT).status_code == 403
        assert c.post("/api/auth/register", headers=HEADERS, json=ACCOUNT).status_code == 200
        old = c.cookies.get(auth.COOKIE)
        assert c.post("/api/auth/login", headers=HEADERS, json=ACCOUNT).status_code == 200
        assert auth.auth.user(old) is None
        assert c.post("/api/auth/logout", headers={"origin":"https://evil.test"}).status_code == 403
        assert c.get("/api/auth/status").json()["user"]
        assert c.get("/api/auth/status", headers={"host":"example.test"}).status_code == 403

def test_expiry_and_failed_attempt_throttle(monkeypatch):
    import time
    a = auth.auth
    token = a.register(**ACCOUNT)
    assert a.user(token)
    for _ in range(3):
        with pytest.raises(Exception) as e:
            a.login("Ahmed", "wrongpass")
        assert e.value.status_code == 401
    with pytest.raises(Exception) as e:
        a.login(**ACCOUNT)
    assert e.value.status_code == 429
    monkeypatch.setattr(time, "monotonic", lambda: a.session[2]+1)
    assert a.user(token) is None

def test_unauthenticated_socket_denied():
    with pytest.raises(WebSocketDisconnect):
        with TestClient(app).websocket_connect("/ws/robot/v1", headers={**HEADERS,"host":"127.0.0.1:8000"}):
            pass

def test_revocation_releases_armed_socket(monkeypatch):
    import threading
    import time
    from app import robot_api
    from app.robot_runtime import Safety
    class Fake:
        def __init__(self):
            self.ready=threading.Event(); self.ready.set()
            self.safety=Safety([-2]*6,[2]*6,[.6]*6)
        def get(self): return {"snapshot_ms":time.perf_counter()*1000,"mode":self.safety.mode,"reason":self.safety.reason}
        def claim(self,s): return self.safety.claim(s,time.perf_counter()*1000)
        def release(self,s): self.safety.release(s)
        def command(self,s,a,p): return self.safety.command(s,a,p,time.perf_counter()*1000)
    worker=Fake()
    monkeypatch.setattr(robot_api,"runtime",lambda:worker)
    with TestClient(app,base_url="http://127.0.0.1:8000") as c:
        assert c.post("/api/auth/register",headers=HEADERS,json=ACCOUNT).status_code==200
        token=c.cookies.get(auth.COOKIE)
        with c.websocket_connect("/ws/robot/v1",headers={**HEADERS,"host":"127.0.0.1:8000","cookie":f"{auth.COOKIE}={token}"}) as ws:
            hello=ws.receive_json()
            ws.send_json({"seq":1,"token":hello["token"],"action":"arm","payload":{"snapshot_ms":hello["state"]["snapshot_ms"]}})
            response=ws.receive_json()
            assert response["state"]["mode"]=="ARMED"
            assert c.post("/api/auth/logout",headers=HEADERS).status_code==200
            ws.send_json({"seq":2,"token":hello["token"],"action":"poll","payload":{}})
            assert ws.receive_json()["reason"]=="Account session ended"
        assert worker.safety.owner is None and worker.safety.mode=="READY"
