import numpy as np
import pytest
from app.robot_runtime import Safety, ROOT
from app.motion_planning import plan_joint_path, JointTrajectory


def test_reset_keeps_latch_until_validated_and_preserves_reason():
    s=Safety([-2]*6,[2]*6,[.6]*6); s.claim('a',0)
    s.last_collision_pairs=[['arm','floor']]; s.stop('ESTOP','Unexpected contact')
    assert s.command('a','reset',{'snapshot_ms':10},10)[0]
    assert s.mode=='ESTOP' and s.reset_requested
    assert not s.command('a','arm',{'snapshot_ms':11},11)[0]
    s.finish_reset(False,'Home invalid',[['tool','floor']]); assert s.mode=='ESTOP' and not s.reset_requested
    assert s.last_collision_pairs==[['tool','floor']]
    assert s.command('a','reset',{'snapshot_ms':20},20)[0]
    s.finish_reset(True,''); assert s.mode=='READY' and s.last_stop_reason=='Home invalid'
    assert s.command('a','arm',{'snapshot_ms':21},21)[0]


def test_disconnect_and_estop_cancel_pending_reset():
    s=Safety([-2]*6,[2]*6,[.6]*6); s.claim('a',0); s.stop('ESTOP','Contact')
    assert s.command('a','reset',{'snapshot_ms':10},10)[0]; s.release('a')
    s.finish_reset(True,''); assert s.mode=='ESTOP'
    s.claim('b',20); assert s.command('b','reset',{'snapshot_ms':21},21)[0]
    s.command('b','estop',{},22); s.finish_reset(True,''); assert s.mode=='ESTOP'


def test_home_plan_invalidated_by_new_command_and_hold():
    s=Safety([-2]*6,[2]*6,[.6]*6); s.claim('a',0)
    s.command('a','arm',{'snapshot_ms':0},0)
    assert s.command('a','home',{'snapshot_ms':20,'joints':[.3]*6},20)[0]
    revision=s.motion_revision; assert s.target is None and s.plan_goal==(.3,)*6
    assert s.command('a','target',{'snapshot_ms':40,'joints':[.1]*6},40)[0]
    assert s.plan_goal is None and s.motion_revision>revision
    revision=s.motion_revision; s.hold_motion(True); assert s.motion_revision>revision and s.target is None


def test_direct_path_and_invalid_goal():
    path,msg=plan_joint_path([0,0],[.5,.5],[-1,-1],[1,1],lambda x:True)
    assert path==[[0,0],[.5,.5]]
    assert plan_joint_path([0,0],[2,0],[-1,-1],[1,1],lambda x:True)[0] is None


def test_rrt_routes_around_obstacle():
    def valid(x): return not (abs(x[0])<.2 and abs(x[1])<.55)
    path,msg=plan_joint_path([-.8,0],[.8,0],[-1,-1],[1,1],valid,budget_ms=1000)
    assert path is not None,msg
    assert path[0]==[-.8,0] and path[-1]==[.8,0] and len(path)>2
    for a,b in zip(path,path[1:]):
        assert all(valid(np.asarray(a)+(np.asarray(b)-a)*t) for t in np.linspace(0,1,100))


def test_blocked_path_rejected():
    path,msg=plan_joint_path([-.8,0],[.8,0],[-1,-1],[1,1],lambda x:abs(x[0])>.2,budget_ms=50)
    assert path is None


def test_quintic_velocity_acceleration_and_endpoints():
    tr=JointTrajectory([[0,0],[.5,-.2],[.7,.2]],[.3,.3],[.4,.4]); dt=.001
    t=np.arange(0,tr.duration+dt,dt); x=np.array([tr.sample(i)[0] for i in t]); v=np.diff(x,axis=0)/dt; a=np.diff(v,axis=0)/dt
    assert np.max(np.abs(v))<=.301 and np.max(np.abs(a))<=.401
    assert tr.sample(0)[0]==(0,0) and tr.sample(tr.duration)==((.7,.2),True)


@pytest.mark.skipif(not (ROOT/'vendor/mujoco_menagerie/universal_robots_ur5e/scene.xml').is_file(),reason='Pinned model assets required')
def test_compiled_jacobian_matches_finite_difference():
    import mujoco
    from app.robotics import build_model
    from app.robot_runtime import JOINTS
    m=build_model(ROOT/'vendor/mujoco_menagerie/universal_robots_ur5e'); d=mujoco.MjData(m)
    mujoco.mj_resetDataKeyframe(m,d,0); mujoco.mj_forward(m,d)
    ids=[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,n) for n in JOINTS]
    q=[int(m.jnt_qposadr[i]) for i in ids]; dof=[int(m.jnt_dofadr[i]) for i in ids]
    site=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_SITE,'kinetiq_tcp'); eps=1e-6
    jp=np.zeros((3,m.nv)); jr=np.zeros_like(jp)
    for shift in (0.,.03,-.03):
        mujoco.mj_resetDataKeyframe(m,d,0); d.qpos[q]+=shift; mujoco.mj_forward(m,d)
        mujoco.mj_jacSite(m,d,jp,jr,site); start=d.qpos.copy()
        for k in range(6):
            d.qpos[:]=start; d.qpos[q[k]]+=eps; mujoco.mj_forward(m,d); plus=d.site_xpos[site].copy(); rp=d.site_xmat[site].reshape(3,3).copy()
            d.qpos[:]=start; d.qpos[q[k]]-=eps; mujoco.mj_forward(m,d); minus=d.site_xpos[site].copy(); rm=d.site_xmat[site].reshape(3,3).copy()
            assert np.allclose((plus-minus)/(2*eps),jp[:,dof[k]],atol=1e-5)
            skew=(rp-rm)/(2*eps)@((rp+rm)/2).T
            assert np.allclose([skew[2,1],skew[0,2],skew[1,0]],jr[:,dof[k]],atol=1e-5)


def test_cartesian_path_is_manual_only_and_latest_value():
    from app.motion_planning import cartesian_waypoints
    points=cartesian_waypoints([0,0,.4],[.1,0,.4]); assert len(points)==4
    assert np.allclose(points[-1],[.1,0,.4]); assert all(np.isclose(x[2],.4) for x in points)
    s=Safety([-2]*6,[2]*6,[.6]*6); s.claim('a',0); s.command('a','arm',{'snapshot_ms':0},0)
    assert s.command('a','cartesian_path',{'snapshot_ms':20,'xyz':[.1,0,.4]},20)[0]
    assert s.plan_kind=='cartesian_path' and s.plan_goal==(.1,0,.4)
    s.stop('READY','Disarmed'); assert s.plan_goal is None
    s.command('a','arm',{'snapshot_ms':40,'control_mode':'gesture'},40)
    assert not s.command('a','cartesian_path',{'snapshot_ms':60,'xyz':[.1,0,.4]},60)[0]


@pytest.mark.skipif(not (ROOT/'vendor/mujoco_menagerie/universal_robots_ur5e/scene.xml').is_file(),reason='Pinned model assets required')
def test_live_runtime_reset_after_estop_and_plan_home():
    import time
    from app.robot_runtime import SimulationWorker
    w=SimulationWorker()
    try:
        assert w.ready.wait(15); assert w.get()['mode']=='READY',w.get()
        assert w.claim('test')
        def cmd(a,**p): return w.command('test',a,{'snapshot_ms':w.get()['snapshot_ms'],**p})
        assert cmd('arm')[0]
        target=w.get()['joints']; target[0]+=.04; assert cmd('target',joints=target)[0]
        for _ in range(10): time.sleep(.05); cmd('poll')
        assert cmd('estop')[0]; assert w.get()['mode']=='ESTOP'
        assert cmd('reset')[0]
        for _ in range(20):
            time.sleep(.025); cmd('poll')
            if not w.get()['reset_pending']: break
        state=w.get(); assert state['mode']=='READY' and state['reset_status'].startswith('Complete'),state
        assert np.allclose(state['joints'],state['home'],atol=1e-6)
        assert cmd('arm')[0]; assert cmd('home')[0]
        for _ in range(60):
            time.sleep(.05); cmd('poll'); state=w.get()
            if state['plan_status'].startswith('Final setpoint'): break
        assert state['mode']=='ARMED' and state['plan_status'].startswith('Final setpoint'),state
    finally: w.close()
