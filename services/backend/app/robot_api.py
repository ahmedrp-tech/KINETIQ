from __future__ import annotations
import asyncio
import anyio
import logging
import secrets
import threading
import time
from typing import Any, Literal
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from .robot_runtime import SimulationWorker
from .runtime_monitor import frame_age_valid

LOG=logging.getLogger('uvicorn.error.kinetiq.websocket')
router=APIRouter(); _worker=None; _guard=threading.Lock()

def runtime():
    global _worker
    with _guard:
        if _worker is None: _worker=SimulationWorker()
        return _worker

def shutdown_runtime():
    global _worker
    with _guard:
        if _worker: _worker.close(); _worker=None

class Command(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    seq:int=Field(ge=1)
    token:str=Field(max_length=128)
    action:Literal['poll','arm','disarm','reset','estop','target','home','cartesian','cartesian_path','gripper','tracking','gesture_move','gesture_grip','gesture_hold']
    payload:dict[str,Any]=Field(default_factory=dict)

GESTURE_FRAMES={'tracking','gesture_move','gesture_grip'}
FRESH_COMMANDS={'arm','target','home','reset','cartesian','cartesian_path','gripper','tracking','gesture_move','gesture_grip','gesture_hold'}

def validate_payload(cmd, stamp):
    if cmd.action in FRESH_COMMANDS and cmd.payload.get('snapshot_ms')!=stamp:
        return 'Snapshot token mismatch'
    if cmd.action in GESTURE_FRAMES and not frame_age_valid(cmd.payload.get('frame_age_ms')):
        return 'Stale hand frame'
    return None

@router.websocket('/ws/robot/v1')
async def robot_socket(ws:WebSocket):
    from .main import is_allowed_websocket_origin
    if not is_allowed_websocket_origin(ws.headers.get('origin'),ws.headers.get('host','')):
        await ws.close(code=1008); return
    from . import auth
    account_token=ws.cookies.get(auth.COOKIE)
    if not auth.auth.user(account_token):
        await ws.close(code=1008,reason='Sign in required'); return
    await ws.accept(); worker=runtime(); session=secrets.token_urlsafe(24); owned=False
    closed='handler completed'; last=0; began=time.perf_counter()
    async def send(message):
        # A blocked browser must not keep a control session alive indefinitely.
        await asyncio.wait_for(ws.send_json(message),timeout=1.0)
    try:
        if not await asyncio.to_thread(worker.ready.wait,15):
            closed='Model load timed out'; await send({'type':'error','reason':closed}); return
        # Finish acquisition before cancellation can hide its result.
        with anyio.CancelScope(shield=True):
            owned=await anyio.to_thread.run_sync(worker.claim,session)
        if not owned:
            snap=await asyncio.to_thread(worker.get)
            closed=snap.get('reason') if snap.get('mode')=='FAULT' else 'Another session owns control'
            await send({'type':'error','reason':closed}); return
        snap=await asyncio.to_thread(worker.get); stamp=snap['snapshot_ms']
        await send({'type':'hello','token':session,'state':snap})
        while True:
            try: raw=await asyncio.wait_for(ws.receive_json(),timeout=1.0)
            except asyncio.TimeoutError:
                closed='Control socket receive timeout'; return
            if not auth.auth.user(account_token):
                closed='Account session ended'; await send({'type':'error','reason':closed}); return
            try: cmd=Command.model_validate(raw)
            except ValidationError:
                closed='Invalid command'; await send({'type':'error','reason':closed}); return
            if not secrets.compare_digest(cmd.token,session) or cmd.seq<=last:
                closed='Invalid session or sequence'; await send({'type':'error','reason':closed}); return
            last=cmd.seq
            error=validate_payload(cmd,stamp)
            if error: ok,reason=False,error
            else:
                # Internal sequence is server-owned, never trusted from payload.
                ok,reason=await asyncio.to_thread(worker.command,session,cmd.action,{**cmd.payload,'_server_seq':last})
            if not ok and cmd.action in ('reset','arm'): LOG.warning('%s refused: %s',cmd.action,reason)
            snap=await asyncio.to_thread(worker.get); stamp=snap['snapshot_ms']
            await send({'type':'state','seq':last,'ok':ok,'reason':reason,'state':snap})
            if reason=='Session does not own control': closed=reason; return
    except WebSocketDisconnect as exc: closed=f'Peer disconnected ({exc.code})'
    except asyncio.TimeoutError: closed='Control socket send timeout'
    except (ValueError,RuntimeError) as exc: closed=f'Control socket error ({type(exc).__name__})'
    finally:
        # ASGI cancellation (including TestClient teardown) must not interrupt
        # owner release. Safety.release preserves the ESTOP/FAULT latch.
        if owned:
            with anyio.CancelScope(shield=True):
                await anyio.to_thread.run_sync(worker.release,session)
        LOG.info('Control socket ended: %s; commands=%d; duration_ms=%.1f',closed,last,(time.perf_counter()-began)*1000)
        try: await ws.close()
        except (RuntimeError,WebSocketDisconnect): pass
