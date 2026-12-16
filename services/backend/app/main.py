from __future__ import annotations

import os
import time
from typing import Any, Literal

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, ValidationError

PROTOCOL_VERSION = "1.0"
ALLOWED_ORIGINS = {
    item.strip()
    for item in os.getenv(
        "KINETIQ_ALLOWED_ORIGINS",
        "http://127.0.0.1:3000,http://localhost:3000",
    ).split(",")
    if item.strip()
}

from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        yield
    finally:
        shutdown_experiments()
        shutdown_runtime()

app = FastAPI(title="KINETIQ Local API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(ALLOWED_ORIGINS),
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class ClientEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    protocol_version: Literal["1.0"]
    type: Literal["client_hello", "clock_ping", "ping"]
    session_id: str = Field(min_length=1, max_length=128)
    seq: int = Field(ge=0)
    timestamp_ms: float = Field(ge=0)
    payload: dict[str, Any] = Field(default_factory=dict)


def is_allowed_websocket_origin(origin: str | None, host: str) -> bool:
    host_name = host.partition(":")[0].strip().lower()
    return origin in ALLOWED_ORIGINS and host_name in {"127.0.0.1", "localhost"}


def server_envelope(
    message_type: str,
    session_id: str,
    seq: int,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "protocol_version": PROTOCOL_VERSION,
        "type": message_type,
        "session_id": session_id,
        "seq": seq,
        "server_unix_ns": time.time_ns(),
        "server_monotonic_ns": time.perf_counter_ns(),
        "payload": payload or {},
    }


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "kinetiq-backend",
        "protocol_version": PROTOCOL_VERSION,
    }


@app.get("/api/system/status")
async def system_status() -> dict[str, Any]:
    return {
        "status": "foundation-ready",
        "simulation_loaded": False,
        "robot_commands_enabled": False,
        "protocol_version": PROTOCOL_VERSION,
        "allowed_origins": sorted(ALLOWED_ORIGINS),
    }


@app.websocket("/ws/control")
async def control_socket(websocket: WebSocket) -> None:
    # CORS middleware does not protect WebSocket handshakes.
    origin = websocket.headers.get("origin")
    host = websocket.headers.get("host", "")
    if not is_allowed_websocket_origin(origin, host):
        await websocket.close(code=1008, reason="Origin or Host not allowed")
        return

    await websocket.accept()
    last_seq = -1
    session_id = "uninitialized"

    try:
        while True:
            raw = await websocket.receive_json()
            server_receive_monotonic_ns = time.perf_counter_ns()
            try:
                message = ClientEnvelope.model_validate(raw)
            except ValidationError as exc:
                await websocket.send_json(
                    server_envelope("error", session_id, max(last_seq + 1, 0), {
                        "code": "invalid_message",
                        "detail": exc.errors(include_url=False),
                    })
                )
                continue

            if message.seq <= last_seq:
                await websocket.send_json(
                    server_envelope("error", message.session_id, last_seq, {
                        "code": "out_of_order_sequence",
                    })
                )
                continue

            last_seq = message.seq
            session_id = message.session_id

            if message.type == "client_hello":
                await websocket.send_json(
                    server_envelope("server_hello", session_id, last_seq, {
                        "server_status": "ready",
                        "robot_commands_enabled": False,
                    })
                )
            elif message.type == "clock_ping":
                await websocket.send_json(
                    server_envelope("clock_pong", session_id, last_seq, {
                        "client_send_monotonic_ms": message.payload.get(
                            "client_send_monotonic_ms"
                        ),
                        "server_receive_monotonic_ns": server_receive_monotonic_ns,
                    })
                )
            elif message.type == "ping":
                await websocket.send_json(
                    server_envelope("pong", session_id, last_seq, {
                        "echo": message.payload,
                    })
                )
    except WebSocketDisconnect:
        return

# Phase 2: a separate versioned robot channel preserves the read-only Phase 1 contract.
from .robot_api import router as robot_router, shutdown_runtime
app.include_router(robot_router)


from .experiment_api import router as experiment_router, shutdown_experiments
app.include_router(experiment_router)

from .auth import router as auth_router
app.include_router(auth_router)
