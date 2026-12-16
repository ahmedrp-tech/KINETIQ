import gzip
import json
import threading
import time
from types import SimpleNamespace
import pytest
from app.experiments import Trial, ExperimentStore, object_observation
from app.task_layout import CUBE_START, GOAL_XY, MIN_TRANSFER, LAYOUT_ID, task_layout, near_home_layout, PICKUP_HEIGHT


def snap(t=0.,p=CUBE_START,both=False,floor=True,mode='ARMED',speed=0.):
    return {'sim_time':t,'mode':mode,'reason':'test','state_age_ms':1.,'object_observation':{'position':list(p),'left_contact':both,'right_contact':both,'floor_contact':False,'support_contact':floor,'linear_speed':speed,'angular_speed':0.,'mass_kg':.035,'friction':[1.2,.01,.001]},'tcp':[CUBE_START[0],CUBE_START[1],CUBE_START[2]+.075],'joints':[0]*6}


def successful_trial():
    trial=Trial('pick_place',snap(mode='READY'))
    for i in range(1,5): trial.update(snap(i*.05,both=True))
    for i in range(5,9): trial.update(snap(i*.05,(CUBE_START[0]+.03*(i-4),CUBE_START[1],CUBE_START[2]+.08),True,False))
    for i in range(9,19): trial.update(snap(i*.05,(*GOAL_XY,CUBE_START[2]-.002-PICKUP_HEIGHT),False,True))
    return trial


def test_contact_lift_transfer_and_settled_release():
    t=successful_trial(); assert t.summary()['success']
    assert [x['kind'] for x in t.events]==['grasp','lift','transfer','placed']


def test_no_fake_success_from_destination_or_contactless_lift():
    trial=Trial('pick_place',snap(mode='READY'))
    for i in range(1,30): trial.update(snap(i*.05,(*GOAL_XY,CUBE_START[2]+.08 if i<10 else CUBE_START[2]-.002-PICKUP_HEIGHT)))
    assert not trial.summary()['success'] and not trial.grasped


def test_single_contact_and_teleport_do_not_grasp():
    t=Trial('pick_place',snap(mode='READY'))
    for i in range(1,10):
        s=snap(i*.05,(*GOAL_XY,CUBE_START[2]+.08),True,False); s['object_observation']['right_contact']=False; t.update(s)
    assert not t.grasped


def test_gap_cannot_count_as_contact_dwell():
    t=Trial('pick_place',snap(mode='READY')); t.update(snap(.05,both=True)); t.update(snap(.5,both=True)); assert not t.grasped


def test_reset_and_fault_invalidate_even_after_lift():
    t=successful_trial(); assert t.update(snap(0,mode='READY'))=='Simulation reset'; assert not t.summary()['success']
    t=Trial('pick_place',snap(mode='READY')); assert t.update(snap(.1,mode='ESTOP')).startswith('ESTOP'); assert t.invalid


def test_precision_requires_tighter_destination():
    t=Trial('precision',snap(mode='READY'))
    for i in range(1,5): t.update(snap(i*.05,both=True))
    for i in range(5,9): t.update(snap(i*.05,(GOAL_XY[0],GOAL_XY[1]+.03,CUBE_START[2]+.08),True,False))
    for i in range(9,25): t.update(snap(i*.05,(GOAL_XY[0],GOAL_XY[1]+.03,CUBE_START[2]-.002-PICKUP_HEIGHT)))
    assert t.transferred and not t.success


class Fake:
    def __init__(self): self.lock=threading.RLock();self.safety=SimpleNamespace(owner='owner');self.state=snap(mode='READY')
    def get(self): return self.state.copy()


def wait_for_recording(store):
    deadline=time.monotonic()+4
    while store.status() and time.monotonic()<deadline: time.sleep(.02)
    assert store.status() is None


def test_recording_persistence_ownership_and_replay(tmp_path):
    store=ExperimentStore(tmp_path); worker=Fake()
    with pytest.raises(ValueError): store.start(worker,'wrong','free')
    ident=store.start(worker,'owner','free')
    with pytest.raises(ValueError): store.start(worker,'owner','free')
    with pytest.raises(ValueError): store.stop('wrong')
    time.sleep(.08); store.stop('owner'); wait_for_recording(store)
    row,path=store.recording(ident); assert row['frames']>=1 and row['status']=='complete'
    with gzip.open(path,'rt') as stream: frames=[json.loads(l) for l in stream]
    assert len(frames)==row['frames'] and 'token' not in frames[0]
    store.close(); restored=ExperimentStore(tmp_path); assert restored.list()['experiments'][0]['id']==ident
    with pytest.raises(FileNotFoundError): restored.recording('../secret')


def test_disconnect_interrupted_and_attempt_included(tmp_path):
    s=ExperimentStore(tmp_path); w=Fake(); ident=s.start(w,'owner','pick_place'); w.safety.owner=None; wait_for_recording(s)
    row,_=s.recording(ident); assert row['status']=='interrupted'; assert s.list()['nominal']['attempts']==1


def test_nominal_requires_fresh_reset(tmp_path):
    s=ExperimentStore(tmp_path); w=Fake();w.state=snap(.5,mode='READY')
    with pytest.raises(ValueError,match='Reset'): s.start(w,'owner','pick_place')
    w.state=snap(mode='ARMED')
    with pytest.raises(ValueError,match='READY'):s.start(w,'owner','free')


def test_compiled_contact_observation_uses_geom_ids():
    import numpy as np
    m=SimpleNamespace(body_mass=[0,.035],geom_friction=np.array([[1.,.1,.1]]*4));
    d=SimpleNamespace(ncon=3,contact=[SimpleNamespace(geom1=1,geom2=2,dist=-.01),SimpleNamespace(geom1=3,geom2=1,dist=0),SimpleNamespace(geom1=0,geom2=1,dist=.001)],xpos=np.array([[0,0,0],[.4,.15,.1]]),qvel=np.zeros(6))
    o=object_observation(m,d,1,1,(2,3),0,0)
    assert o['left_contact'] and o['right_contact'] and not o['floor_contact']


def test_api_origin_and_exports(tmp_path,monkeypatch):
    from fastapi.testclient import TestClient
    from app import experiment_api
    from app.main import app
    s=ExperimentStore(tmp_path); w=Fake(); monkeypatch.setattr(experiment_api,'store',lambda:s);monkeypatch.setattr(experiment_api.robot_api,'runtime',lambda:w)
    headers={'Origin':'http://127.0.0.1:3000'}
    with TestClient(app,base_url='http://127.0.0.1:8000') as c:
        assert c.post('/api/experiments/start',json={'token':'owner','scenario':'free'}).status_code==403
        assert c.post('/api/experiments/start',headers=headers,json={'token':'owner','scenario':'free'}).status_code==401
        assert c.post('/api/auth/register',headers=headers,json={'username':'operator','password':'test-password'}).status_code==200
        assert c.post('/api/experiments/start',headers=headers,json={'token':'bad','scenario':'free'}).status_code==409
        r=c.post('/api/experiments/start',headers=headers,json={'token':'owner','scenario':'free'}); assert r.status_code==200; ident=r.json()['id']
        assert c.post('/api/experiments/stop',headers=headers,json={'token':'owner'}).status_code==200; wait_for_recording(s)
        assert c.get(f'/api/experiments/{ident}/frames').json()['frames']
        assert 'object_x_m' in c.get(f'/api/experiments/{ident}/export/csv').text
        assert c.get(f'/api/experiments/{ident}/export/jsonl').content[:2]==b'\x1f\x8b'
        assert c.get('/api/experiments',headers={'Origin':'https://evil.invalid'}).status_code==403


def test_live_model_recording_without_motion_commands(tmp_path):
    from app.robot_runtime import ROOT,SimulationWorker
    if not (ROOT/'vendor/mujoco_menagerie/universal_robots_ur5e/scene.xml').exists(): pytest.skip('Pinned model assets required')
    pytest.importorskip('mujoco')
    worker=SimulationWorker(); store=ExperimentStore(tmp_path)
    try:
        assert worker.ready.wait(15); initial=worker.get(); assert initial['mode']=='READY',initial
        assert initial['object_observation']['mass_kg']==pytest.approx(.035)
        assert worker.claim('phase8-test')
        ident=store.start(worker,'phase8-test','free')
        deadline=time.monotonic()+1
        while time.monotonic()<deadline:
            assert worker.command('phase8-test','poll',{})[0]
            time.sleep(.05)
        assert worker.get()['mode']=='READY'
        store.stop('phase8-test'); wait_for_recording(store)
        row,path=store.recording(ident); assert row['frames']>=5
        with gzip.open(path,'rt') as stream:
            first=json.loads(next(stream)); assert first['visual_poses'] and first['object_observation']['position']==pytest.approx(initial['task_layout']['cube_start'])
    finally: store.close(); worker.release('phase8-test'); worker.close()


def test_easy_transfer_still_requires_real_displacement():
    import math
    assert math.dist(CUBE_START[:2], GOAL_XY)==pytest.approx(.09)
    trial=Trial('pick_place',snap(mode='READY'))
    for i in range(1,5): trial.update(snap(i*.05,both=True))
    for i in range(5,15): trial.update(snap(i*.05,(CUBE_START[0]+MIN_TRANSFER-.01,CUBE_START[1],CUBE_START[2]+.08),True,False))
    assert trial.grasped and trial.lifted and not trial.transferred
    assert trial.summary()['layout_id']==LAYOUT_ID


def test_previous_layout_is_not_pooled(tmp_path):
    store=ExperimentStore(tmp_path); w=Fake()
    with store.connect() as db:
        db.execute("INSERT INTO phase8_experiments(id,scenario,started,status,reason,summary) VALUES(?,?,?,?,?,?)",('legacy','pick_place',0,'complete','legacy',json.dumps({'ever_armed':True,'success':True,'goal_xy':[.4,-.15]})))
    w.state=snap(p=(.4,.15,.022),mode='READY')
    with pytest.raises(ValueError,match='Reset'): store.start(w,'owner','pick_place')
    w.state=snap(mode='READY'); store.start(w,'owner','pick_place'); w.safety.owner=None; wait_for_recording(store)
    result=store.list(); assert result['nominal']['attempts']==1 and result['nominal']['successes']==0
    assert result['previous_nominal']['successes']==1 and result['layout']['goal_xy']==GOAL_XY
    store.close()

def test_near_home_geometry_is_a_real_elevated_station():
    import numpy as np
    import math
    # Downward and oblique approach: the support is determined by the actual tool axes.
    for rotation in (np.diag([1.,-1.,-1.]),np.array([[1,0,0],[0,-.70710678,.70710678],[0,-.70710678,-.70710678]])):
        tcp=np.array([.5,-.12,.45])
        layout,center,half=near_home_layout(tcp,rotation)
        cube=layout['cube_start']; goal=layout['goal_xy']
        assert .06 <= math.dist(tcp,cube) <= .14
        assert math.dist(cube[:2],goal)==pytest.approx(.09)
        assert center[2]+half[2]==pytest.approx(cube[2]-.022-PICKUP_HEIGHT)
        assert all(abs(cube[i]-center[i])+.02<half[i] for i in (0,1))
        assert all(abs(goal[i]-center[i])+.02<half[i] for i in (0,1))


def test_floor_drop_does_not_complete_raised_task():
    t=Trial('pick_place',snap(mode='READY'))
    for i in range(1,5): t.update(snap(i*.05,both=True))
    for i in range(5,9): t.update(snap(i*.05,(CUBE_START[0]+.09,CUBE_START[1],CUBE_START[2]+.08),True,False))
    for i in range(9,25):
        s=snap(i*.05,(*GOAL_XY,.02),False,False)
        s['object_observation']['floor_contact']=True
        t.update(s)
    assert t.transferred and not t.success


def test_live_raised_station_near_home():
    import math
    from app.robot_runtime import ROOT
    directory=ROOT/'vendor/mujoco_menagerie/universal_robots_ur5e'
    if not (directory/'scene.xml').exists(): pytest.skip('Pinned model assets required')
    mujoco=pytest.importorskip('mujoco')
    from app.robotics import build_model,compiled_task_layout,collision_names,name_id,solve_position
    from app.robot_runtime import JOINTS
    import numpy as np
    m=build_model(directory); d=mujoco.MjData(m)
    key=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_KEY,'home')
    mujoco.mj_resetDataKeyframe(m,d,max(key,0)); mujoco.mj_forward(m,d)
    layout=compiled_task_layout(m)
    site=name_id(m,mujoco.mjtObj.mjOBJ_SITE,'kinetiq_tcp')
    assert math.dist(d.site_xpos[site],layout['cube_start'])<=.14
    assert not collision_names(m,d)
    # Validate a nearby collision-free approach using the same bounded IK as gesture mode.
    ids=[name_id(m,mujoco.mjtObj.mjOBJ_JOINT,n) for n in JOINTS]
    q=[int(m.jnt_qposadr[i]) for i in ids]; dof=[int(m.jnt_dofadr[i]) for i in ids]
    goal=np.asarray(layout['cube_start'])-.025*d.site_xmat[site].reshape(3,3)[:,2]
    sol,reason=solve_position(m,d,q,dof,site,goal,m.jnt_range[ids,0],m.jnt_range[ids,1])
    assert sol is not None,reason
    cube=name_id(m,mujoco.mjtObj.mjOBJ_GEOM,'task_cube')
    shelf=name_id(m,mujoco.mjtObj.mjOBJ_GEOM,'task_pickup')
    for _ in range(75): mujoco.mj_step(m,d)
    mujoco.mj_forward(m,d)
    assert any(set((c.geom1,c.geom2))=={cube,shelf} for c in d.contact[:d.ncon])
    assert not collision_names(m,d)

def test_derived_layout_recording_uses_actual_spawn(tmp_path):
    import numpy as np
    layout,_,_=near_home_layout([.6,-.1,.5],np.diag([1.,-1.,-1.]))
    w=Fake(); w.state=snap(p=layout['cube_start'],mode='READY')
    w.state['task_layout']=layout
    store=ExperimentStore(tmp_path)
    ident=store.start(w,'owner','pick_place')
    w.safety.owner=None; wait_for_recording(store)
    row,_=store.recording(ident)
    assert row['summary']['goal_xy']==pytest.approx(layout['goal_xy'])
    assert row['summary']['surface_z']==pytest.approx(layout['surface_z'])
    assert store.list(layout)['layout']==layout
    store.close()
