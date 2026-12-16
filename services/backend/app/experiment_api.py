"""Local-only experiment API. Recording never issues motion commands."""
import csv
import gzip
import io
import json
import threading
from typing import Literal
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field, ConfigDict
from .experiments import ExperimentStore, MAX_FRAMES
from .robot_runtime import ROOT
from . import robot_api

router=APIRouter(prefix='/api/experiments'); _store=None; _guard=threading.Lock()

def store():
    global _store
    with _guard:
        if _store is None: _store=ExperimentStore(ROOT/'data')
        return _store

def shutdown_experiments():
    global _store
    with _guard:
        if _store: _store.close(); _store=None

def local(request,write=False):
    from .main import ALLOWED_ORIGINS
    host=request.headers.get('host','').partition(':')[0].lower()
    origin=request.headers.get('origin')
    if host not in ('localhost','127.0.0.1') or (origin is not None and origin not in ALLOWED_ORIGINS) or (write and origin not in ALLOWED_ORIGINS):
        raise HTTPException(403,'Local KINETIQ origin required')
    from .auth import require_session
    require_session(request)

class Start(BaseModel):
    model_config=ConfigDict(extra='forbid')
    token:str=Field(min_length=1,max_length=128)
    scenario:Literal['pick_place','precision','free']

class Stop(BaseModel):
    model_config=ConfigDict(extra='forbid')
    token:str=Field(min_length=1,max_length=128)

@router.get('')
def listing(request:Request):
    local(request); s=store(); snapshot=robot_api.runtime().get(); return {**s.list(snapshot.get('task_layout')),'active':s.status()}

@router.post('/start')
def start(request:Request,body:Start):
    local(request,True)
    try: return {'id':store().start(robot_api.runtime(),body.token,body.scenario)}
    except ValueError as exc: raise HTTPException(409,str(exc)) from exc

@router.post('/stop')
def stop(request:Request,body:Stop):
    local(request,True)
    try: return {'id':store().stop(body.token)}
    except ValueError as exc: raise HTTPException(409,str(exc)) from exc


def recording(ident):
    try: return store().recording(ident)
    except FileNotFoundError as exc: raise HTTPException(404,'Finalized recording not available') from exc

@router.get('/{ident}/frames')
def frames(request:Request,ident:str):
    local(request); row,path=recording(ident)
    with gzip.open(path,'rt',encoding='utf-8') as stream:
        data=[json.loads(line) for i,line in enumerate(stream) if i<MAX_FRAMES]
    return {'experiment':row,'frames':data}

@router.get('/{ident}/export/jsonl')
def jsonl(request:Request,ident:str):
    local(request); _,path=recording(ident)
    return FileResponse(path,media_type='application/gzip',filename=f'kinetiq-{ident}.jsonl.gz')

@router.get('/{ident}/export/csv')
def export_csv(request:Request,ident:str):
    local(request); _,path=recording(ident)
    def generate():
        buffer=io.StringIO(); writer=csv.writer(buffer)
        def row(values):
            buffer.seek(0); buffer.truncate(); writer.writerow(values); return buffer.getvalue()
        yield row(['elapsed_s','sim_time_s','mode','tcp_x_m','tcp_y_m','tcp_z_m','object_x_m','object_y_m','object_z_m','left_contact','right_contact','floor_contact','support_contact','pickup_contact','object_speed_m_s','jaw_left_m','jaw_right_m',*[f'joint_{i}_rad' for i in range(1,7)]])
        with gzip.open(path,'rt',encoding='utf-8') as stream:
            for line in stream:
                f=json.loads(line); o=f.get('object_observation',{})
                yield row([f.get('elapsed_s'),f.get('sim_time'),f.get('mode'),*f.get('tcp',[None]*3),*o.get('position',[None]*3),o.get('left_contact'),o.get('right_contact'),o.get('floor_contact'),o.get('support_contact'),o.get('pickup_contact'),o.get('linear_speed'),*f.get('jaw_positions',[None]*2),*f.get('joints',[None]*6)])
    return StreamingResponse(generate(),media_type='text/csv',headers={'Content-Disposition':f'attachment; filename="kinetiq-{ident}.csv"'})
