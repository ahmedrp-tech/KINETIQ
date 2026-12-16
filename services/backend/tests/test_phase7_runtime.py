import math
import threading
import time
import numpy as np
import pytest
from fastapi.testclient import TestClient
from app.robot_runtime import Safety,SimulationWorker,ROOT,LEASE_MS,TRACKING_HOLD_MS,TRACKING_LEASE_MS,RUNTIME_STALL_MS
from app.runtime_monitor import RuntimeMonitor,frame_age_valid
from app.kinematic_reference import quaternion_matrix,rotation,transform


def setup(mode='gesture'):
    s=Safety([-2]*6,[2]*6,[.6]*6); assert s.claim('a',0)
    assert s.command('a','arm',{'snapshot_ms':0,'control_mode':mode},0)[0]; return s


def cmd(s,action,now,**p): return s.command('a',action,{'snapshot_ms':now,**p},now)


def test_monitor_bounded_and_percentiles():
    m=RuntimeMonitor(4)
    for i in range(100): m.observe('ik_ms',i); m.event('test','event')
    a=m.summary(1000); assert a['ik_ms']=={'n':4,'p50':97.,'p95':99.,'p99':99.,'max':99.}
    assert len(a['events'])==64 and a['counts']['test']==100
    m.observe('ik_ms',math.nan); assert len(m.samples['ik_ms'])==4


@pytest.mark.parametrize('age',[None,True,-1,121,float('inf'),float('nan'),'5',10**1000])
def test_frame_age_validation(age):
    assert not frame_age_valid(age)


def test_stale_hand_frame_does_not_extend_tracking():
    s=setup(); assert not cmd(s,'tracking',100,frame_age_ms=130)[0]; assert s.last_tracking==0
    assert cmd(s,'poll',TRACKING_HOLD_MS+1)[0]; assert s.tracking_suspended
    assert not cmd(s,'gesture_move',TRACKING_HOLD_MS+2,xyz=[.3,.1,.4],frame_age_ms=150)[0]
    assert cmd(s,'tracking',TRACKING_HOLD_MS+3,frame_age_ms=15)[0]
    assert not s.tracking_suspended and s.target is None


def test_stall_disarms_and_clears_queued_motion():
    s=setup(); assert cmd(s,'gesture_move',20,xyz=[.3,.1,.4])[0]
    rev=s.motion_revision
    assert s.check_runtime_gap(RUNTIME_STALL_MS+1)
    assert s.mode=='READY' and s.cartesian is None and s.motion_revision>rev
    assert not cmd(s,'gesture_move',30,xyz=[.3,.1,.4])[0]
    assert 'scheduling stalled' in s.last_stop_reason


def test_stale_physics_snapshot_cannot_arm():
    w=SimulationWorker.__new__(SimulationWorker); w.lock=threading.RLock(); w.safety=setup('manual'); w.home=[0]*6
    w.published_at_ms=time.perf_counter()*1000-RUNTIME_STALL_MS-1
    assert not w.command('a','target',{'joints':[.1]*6})[0]
    assert w.safety.mode=='READY'; assert not w.command('a','arm',{})[0]


def test_foreign_estop_cannot_change_state_and_hard_fault_not_downgraded():
    s=setup('manual'); assert not s.command('b','estop',{},10)[0]; assert s.mode=='ARMED'
    s.stop('FAULT','Original physics failure'); assert cmd(s,'estop',20)[0]
    assert s.mode=='FAULT' and s.last_stop_reason=='Original physics failure'; assert not cmd(s,'reset',21)[0]


def test_estop_reason_survives_repeat_and_disconnect():
    s=setup(); s.last_collision_pairs=[['tool','floor']]; s.stop('ESTOP','Unexpected contact')
    assert cmd(s,'estop',10)[0]; s.release('a')
    assert s.last_stop_reason=='Unexpected contact' and s.mode=='ESTOP'
    assert s.monitor.events[-2]['contacts']==[['tool','floor']]


def test_tracking_stop_reason_survives_later_connection_close():
    s=setup(); s.expire(TRACKING_LEASE_MS+1); reason=s.last_stop_reason
    assert s.mode=='READY' and 'tracking expired' in reason.lower()
    s.release('a'); assert s.last_stop_reason==reason


def test_virtual_clock_30_minute_soak_with_faults():
    s=setup(); last=0
    for now in range(20,1_800_001,20):
        if now%100_000==0:
            assert cmd(s,'estop',now)[0]; assert not cmd(s,'arm',now+1)[0]
            assert cmd(s,'reset',now+2)[0]; s.finish_reset(True,''); assert s.mode=='READY'
            assert cmd(s,'arm',now+3,control_mode='gesture')[0]
        else:
            assert cmd(s,'tracking',now,frame_age_ms=30)[0]
            assert cmd(s,'gesture_move',now,xyz=[.3,.1,.4],frame_age_ms=30)[0]
        last=now
    assert s.mode=='ARMED' and len(s.monitor.events)<=64
    s.expire(last+LEASE_MS+4); assert s.owner is None and s.mode=='READY'


def test_reference_transform_primitives():
    q=[math.cos(math.pi/4),0,0,math.sin(math.pi/4)]
    r=rotation([0,0,1],math.pi/2); assert np.allclose(r,quaternion_matrix(q))
    t=transform([1,2,3],r); assert np.allclose(t@[1,0,0,1],[1,3,3,1])


@pytest.mark.skipif(not (ROOT/'vendor/mujoco_menagerie/universal_robots_ur5e/scene.xml').is_file(),reason='Pinned model assets required')
def test_reference_fk_against_pinned_model():
    import mujoco
    from app.robotics import build_model,name_id
    from app.robot_runtime import JOINTS
    from app.kinematic_reference import fk_site
    model=build_model(ROOT/'vendor/mujoco_menagerie/universal_robots_ur5e'); data=mujoco.MjData(model)
    site=name_id(model,mujoco.mjtObj.mjOBJ_SITE,'kinetiq_tcp')
    ids=[name_id(model,mujoco.mjtObj.mjOBJ_JOINT,n) for n in JOINTS]
    q=[int(model.jnt_qposadr[j]) for j in ids]; rng=np.random.default_rng(7)
    for _ in range(40):
        data.qpos[q]=rng.uniform(model.jnt_range[ids,0],model.jnt_range[ids,1]); mujoco.mj_forward(model,data)
        t=fk_site(model,data.qpos,site)
        assert np.allclose(t[:3,3],data.site_xpos[site],atol=1e-8)
        assert np.allclose(t[:3,:3],data.site_xmat[site].reshape(3,3),atol=1e-8)


def test_robot_socket_sequence_freshness_and_priority_stop(monkeypatch):
    from app import robot_api
    from app.main import app
    class Fake:
        def __init__(self): self.ready=threading.Event(); self.ready.set(); self.safety=Safety([-2]*6,[2]*6,[.6]*6)
        def get(self): return {'snapshot_ms':time.perf_counter()*1000,'mode':self.safety.mode,'reason':self.safety.reason}
        def claim(self,s):return self.safety.claim(s,time.perf_counter()*1000)
        def release(self,s):self.safety.release(s)
        def command(self,s,a,p):return self.safety.command(s,a,p,time.perf_counter()*1000)
    f=Fake();monkeypatch.setattr(robot_api,'runtime',lambda:f)
    headers={'origin':'http://127.0.0.1:3000','host':'127.0.0.1:8000'}
    from app import auth
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect):
        with TestClient(app).websocket_connect('/ws/robot/v1',headers=headers):
            pass
    token=auth.auth.register('operator','test-password')
    headers['cookie']=f'{auth.COOKIE}={token}'
    with TestClient(app).websocket_connect('/ws/robot/v1',headers=headers) as ws:
        hello=ws.receive_json(); token=hello['token']; stamp=hello['state']['snapshot_ms']
        def send(seq,action,payload):ws.send_json({'seq':seq,'token':token,'action':action,'payload':payload})
        send(1,'arm',{'snapshot_ms':stamp,'control_mode':'gesture'}); r=ws.receive_json(); assert r['ok']; stamp=r['state']['snapshot_ms']
        send(2,'tracking',{'snapshot_ms':stamp,'frame_age_ms':999}); r=ws.receive_json(); assert not r['ok'] and r['reason']=='Stale hand frame'
        stamp=r['state']['snapshot_ms']; send(3,'tracking',{'snapshot_ms':stamp,'frame_age_ms':10}); send(4,'estop',{})
        assert ws.receive_json()['seq']==3; r=ws.receive_json(); assert r['seq']==4 and r['state']['mode']=='ESTOP'
    assert f.safety.mode=='ESTOP' and f.safety.owner is None


def test_cancelled_socket_releases_owner_without_unlatching_estop(monkeypatch):
    """ASGI cancellation must not skip release, even without a disconnect event."""
    import anyio
    from app import robot_api

    s = Safety([-2]*6,[2]*6,[.6]*6)
    class Fake:
        def __init__(self): self.ready=threading.Event(); self.ready.set()
        def claim(self,session): return s.claim(session,time.perf_counter()*1000)
        def release(self,session): s.release(session)
        def get(self): return {'snapshot_ms':time.perf_counter()*1000,'mode':s.mode,'reason':s.reason}
    worker=Fake(); monkeypatch.setattr(robot_api,'runtime',lambda:worker)
    from app import auth
    account_token=auth.auth.register('operator','test-password')
    class Socket:
        cookies={auth.COOKIE:account_token}
        headers={'origin':'http://127.0.0.1:3000','host':'127.0.0.1:8000'}
        async def accept(self): pass
        async def close(self,**kwargs): pass
        async def send_json(self,message):
            assert message['type']=='hello'
            s.stop('ESTOP','Original collision')
        async def receive_json(self):
            scope.cancel()
            await anyio.sleep(0)
            raise AssertionError('Expected cancellation')
    async def scenario():
        nonlocal scope
        with anyio.CancelScope() as scope:
            await robot_api.robot_socket(Socket())
    scope=None
    anyio.run(scenario)
    assert s.owner is None and s.mode=='ESTOP'
    assert s.last_stop_reason=='Original collision'
    now=time.perf_counter()*1000
    assert s.claim('next',now)
    assert not s.command('next','arm',{'snapshot_ms':now},now)[0]
    assert s.command('next','reset',{'snapshot_ms':now},now)[0]
    s.finish_reset(True,'')
    assert s.mode=='READY' and s.owner=='next'


def test_cancelled_claim_releases_session(monkeypatch):
    """A cancellation arriving while the worker claims ownership must not leak it."""
    import anyio
    from app import robot_api

    s=Safety([-2]*6,[2]*6,[.6]*6)
    class Fake:
        def __init__(self): self.ready=threading.Event(); self.ready.set()
        def claim(self,session):
            result=s.claim(session,time.perf_counter()*1000)
            # Cancel from the ASGI loop after the synchronous claim took effect.
            anyio.from_thread.run_sync(scope.cancel)
            return result
        def release(self,session): s.release(session)
        def get(self): return {'snapshot_ms':time.perf_counter()*1000,'mode':s.mode,'reason':s.reason}
    worker=Fake(); monkeypatch.setattr(robot_api,'runtime',lambda:worker)
    from app import auth
    account_token=auth.auth.register('operator','test-password')
    class Socket:
        cookies={auth.COOKIE:account_token}
        headers={'origin':'http://127.0.0.1:3000','host':'127.0.0.1:8000'}
        async def accept(self): pass
        async def close(self,**kwargs): pass
        async def send_json(self,message): await anyio.sleep(0)
        async def receive_json(self): await anyio.sleep_forever()
    async def scenario():
        nonlocal scope
        with anyio.CancelScope() as scope:
            await robot_api.robot_socket(Socket())
    scope=None
    anyio.run(scenario)
    assert s.owner is None and s.mode=='READY'
