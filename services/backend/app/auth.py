"""Single-operator local authentication. Never expose this HTTP service remotely."""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
import threading
import time
from contextlib import closing
from pathlib import Path
from fastapi import APIRouter, HTTPException, Request, Response

COOKIE = "kinetiq_session"
SESSION_SECONDS = 12 * 60 * 60
ITERATIONS = 600_000
router = APIRouter(prefix="/api/auth")


class LocalAuth:
    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.RLock()
        self.session_lock = threading.RLock()
        self.session: tuple[bytes, str, float] | None = None
        self.failed = 0
        self.retry_at = 0.0

    def _db(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(self.path, timeout=5)
        con.execute("CREATE TABLE IF NOT EXISTS operator (id INTEGER PRIMARY KEY CHECK(id=1), username TEXT NOT NULL, salt BLOB NOT NULL, password_hash BLOB NOT NULL)")
        return con

    def configured(self):
        with self.lock, closing(self._db()) as con:
            return con.execute("SELECT 1 FROM operator WHERE id=1").fetchone() is not None

    @staticmethod
    def derive(password: str, salt: bytes):
        return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)

    @staticmethod
    def digest(token: str):
        return hashlib.sha256(token.encode()).digest()

    def _issue(self, username):
        token = secrets.token_urlsafe(32)
        with self.session_lock:
            self.session = (self.digest(token), username, time.monotonic() + SESSION_SECONDS)
        self.failed = 0
        self.retry_at = 0.0
        return token

    def register(self, username, password):
        with self.lock, closing(self._db()) as con:
            if con.execute("SELECT 1 FROM operator WHERE id=1").fetchone():
                raise HTTPException(409, "An operator already exists. Sign in instead.")
            salt = secrets.token_bytes(16)
            with con:
                con.execute("INSERT INTO operator VALUES (1,?,?,?)", (username, salt, self.derive(password, salt)))
            return self._issue(username)

    def login(self, username, password):
        with self.lock, closing(self._db()) as con:
            if time.monotonic() < self.retry_at:
                raise HTTPException(429, "Too many attempts. Wait before trying again.")
            row = con.execute("SELECT username,salt,password_hash FROM operator WHERE id=1").fetchone()
            candidate = self.derive(password, row[1] if row else b"\0" * 16)
            if not row or not hmac.compare_digest(candidate, row[2]) or username.casefold() != row[0].casefold():
                self.failed += 1
                if self.failed >= 3:
                    self.retry_at = time.monotonic() + min(60, 2 ** min(self.failed - 2, 6))
                raise HTTPException(401, "Incorrect username or password.")
            return self._issue(row[0]), row[0]

    def user(self, token):
        # No database or password work in the live control path.
        if not token or len(token) > 128:
            return None
        with self.session_lock:
            current = self.session
            if current and time.monotonic() < current[2] and hmac.compare_digest(self.digest(token), current[0]):
                return current[1]
        return None

    def revoke(self, token):
        with self.session_lock:
            if self.user(token):
                self.session = None


from .robot_runtime import ROOT
auth = LocalAuth(ROOT / "data" / "operator.sqlite3")


def local(request: Request, write=False):
    from .main import ALLOWED_ORIGINS
    host = request.headers.get("host", "").partition(":")[0].lower()
    origin = request.headers.get("origin")
    if host not in ("localhost", "127.0.0.1") or (origin is not None and origin not in ALLOWED_ORIGINS) or (write and origin not in ALLOWED_ORIGINS):
        raise HTTPException(403, "Local KINETIQ origin required")


def require_session(request):
    username = auth.user(request.cookies.get(COOKIE))
    if not username:
        raise HTTPException(401, "Sign in required")
    return username


def credentials(body: dict):
    username, password = body.get("username"), body.get("password")
    if set(body) != {"username", "password"} or not isinstance(username, str) or not isinstance(password, str):
        raise HTTPException(400, "Enter a username and password.")
    username = username.strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{3,40}", username) or not 8 <= len(password) <= 128:
        raise HTTPException(400, "Username: 3–40 letters, numbers, dots, dashes or underscores. Password: 8–128 characters.")
    return username, password


def session_response(response, token, username):
    # Loopback HTTP only. HttpOnly keeps the bearer token out of browser JS.
    response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, httponly=True, samesite="strict", path="/")
    response.headers["Cache-Control"] = "no-store"
    return {"configured": True, "user": {"username": username}}


@router.get("/status")
def status(request: Request, response: Response):
    local(request)
    response.headers["Cache-Control"] = "no-store"
    user = auth.user(request.cookies.get(COOKIE))
    return {"configured": auth.configured(), "user": {"username": user} if user else None}


@router.post("/register")
def register(request: Request, response: Response, body: dict):
    local(request, True)
    username, password = credentials(body)
    return session_response(response, auth.register(username, password), username)


@router.post("/login")
def login(request: Request, response: Response, body: dict):
    local(request, True)
    token, username = auth.login(*credentials(body))
    return session_response(response, token, username)


@router.post("/logout")
def logout(request: Request, response: Response):
    local(request, True)
    auth.revoke(request.cookies.get(COOKIE))
    response.delete_cookie(COOKIE, path="/", httponly=True, samesite="strict")
    response.headers["Cache-Control"] = "no-store"
    return {"ok": True}
