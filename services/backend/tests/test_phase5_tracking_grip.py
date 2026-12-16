import math
import pytest
from app.robot_runtime import Safety, TRACKING_HOLD_MS, TRACKING_LEASE_MS, ROOT


def ready():
    s=Safety([-2]*6,[2]*6,[.6]*6)
    assert s.claim('a',0)
    assert s.command('a','arm',{'snapshot_ms':0,'control_mode':'gesture'},0)[0]
    return s


def command(s,a,t,**p):
    return s.command('a',a,{'snapshot_ms':t,**p},t)


def test_close_then_open_updates_backend_actuator_target():
    s=ready()
    assert command(s,'gesture_grip',20,closure=1)[0] and s.grip==1
    assert command(s,'gesture_grip',40,closure=0)[0] and s.grip==0
    assert s.hold_requested and s.cartesian is None


def test_rate_limited_grip_does_not_clear_accepted_motion():
    s=ready()
    assert command(s,'gesture_move',20,xyz=[.3,.1,.4])[0]
    assert not command(s,'gesture_grip',21,closure=0)[0]
    assert s.cartesian==(.3,.1,.4) and not s.hold_requested
    assert command(s,'gesture_grip',40,closure=0)[0] and s.grip==0


def test_tracking_loss_hold_pauses_arm_and_gripper_and_recovery_is_explicit_fresh():
    s=ready()
    assert command(s,'gesture_grip',20,closure=1)[0]
    assert command(s,'gesture_move',40,xyz=[.3,.1,.4])[0]
    assert command(s,'gesture_hold',50,tracking_lost=True)[0]
    assert s.mode=='ARMED' and s.tracking_suspended
    assert s.grip is None and s.grip_hold_requested and s.cartesian is None and s.target is None
    assert not command(s,'gesture_grip',60,closure=0)[0]
    assert command(s,'tracking',70)[0]
    assert not s.tracking_suspended and s.grip is None and s.target is None
    assert command(s,'gesture_grip',90,closure=0)[0] and s.grip==0


def test_backend_holds_before_disarm_and_polls_do_not_renew_tracking():
    s=ready()
    assert command(s,'gesture_move',20,xyz=[.3,.1,.4])[0]
    assert command(s,'poll',TRACKING_HOLD_MS+1)[0]
    assert s.mode=='ARMED' and s.tracking_suspended and s.cartesian is None
    assert command(s,'poll',TRACKING_LEASE_MS+1)[0]
    assert s.mode=='READY' and 'tracking expired' in s.last_stop_reason.lower()
    assert not command(s,'tracking',TRACKING_LEASE_MS+2)[0]
    assert not command(s,'gesture_grip',TRACKING_LEASE_MS+3,closure=0)[0]


def test_optional_quaternion_validated_and_cleared_by_hold():
    s=ready()
    for bad in ([0,0,0,0],[1,2,0,0],[math.nan,0,0,1],[True,0,0,0],[1,0,0]):
        assert not command(s,'gesture_move',20,xyz=[.3,.1,.4],quat=bad)[0]
    assert command(s,'gesture_move',20,xyz=[.3,.1,.4],quat=[1,0,0,0])[0]
    assert s.orientation==(1,0,0,0)
    assert command(s,'gesture_hold',30,tracking_lost=True)[0]
    assert s.orientation is None
    assert command(s,'estop',40)[0]
    assert s.mode=='ESTOP' and s.grip is None and s.orientation is None
    assert not command(s,'tracking',50)[0]


@pytest.mark.skipif(not (ROOT/'vendor/mujoco_menagerie/universal_robots_ur5e/scene.xml').is_file(),reason='Pinned model assets required')
def test_pose_solver_nominal_rotation_on_pinned_model():
    import mujoco
    import numpy as np
    from app.robotics import build_model, solve_pose, collision_names
    from app.robot_runtime import JOINTS
    m=build_model(ROOT/'vendor/mujoco_menagerie/universal_robots_ur5e'); d=mujoco.MjData(m)
    mujoco.mj_resetDataKeyframe(m,d,0); mujoco.mj_forward(m,d)
    ids=[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,n) for n in JOINTS]
    q=[int(m.jnt_qposadr[i]) for i in ids]; dof=[int(m.jnt_dofadr[i]) for i in ids]
    site=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_SITE,'kinetiq_tcp')
    # Generate a nearby reachable 6D pose using the authoritative FK, not arbitrary Euler angles.
    start=d.qpos.copy(); d.qpos[q[-1]]+=.05; mujoco.mj_forward(m,d)
    assert not collision_names(m,d)
    goal=d.site_xpos[site].copy(); quat=np.empty(4); mujoco.mju_mat2Quat(quat,d.site_xmat[site])
    d.qpos[:]=start; mujoco.mj_forward(m,d)
    sol,reason,err=solve_pose(m,d,q,dof,site,goal,quat,m.jnt_range[ids,0],m.jnt_range[ids,1])
    assert sol is not None,reason
    assert np.array_equal(start,d.qpos) and err<2
    d.qpos[q]=sol; mujoco.mj_forward(m,d)
    assert np.linalg.norm(d.site_xpos[site]-goal)<.003
    actual=np.empty(4); mujoco.mju_mat2Quat(actual,d.site_xmat[site]); assert 2*np.arccos(min(1,abs(float(actual@quat))))<np.deg2rad(2)


@pytest.mark.skipif(not (ROOT/'vendor/mujoco_menagerie/universal_robots_ur5e/scene.xml').is_file(),reason='Pinned model assets required')
def test_physical_jaws_close_then_reopen_in_empty_space():
    import mujoco
    from app.robotics import build_model, name_id, JAW_TRAVEL
    m=build_model(ROOT/'vendor/mujoco_menagerie/universal_robots_ur5e'); d=mujoco.MjData(m)
    home=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_KEY,'home')
    mujoco.mj_resetDataKeyframe(m,d,max(0,home)); mujoco.mj_forward(m,d)
    acts=[name_id(m,mujoco.mjtObj.mjOBJ_ACTUATOR,n+'_drive') for n in ('left','right')]
    joints=[int(m.jnt_qposadr[name_id(m,mujoco.mjtObj.mjOBJ_JOINT,n+'_slide')]) for n in ('left','right')]
    # Empty-space nominal test: object remains on the floor, no teleporting or grasp weld.
    d.ctrl[acts]=JAW_TRAVEL
    for _ in range(500): mujoco.mj_step(m,d)
    assert all(d.qpos[j]>.025 for j in joints),d.qpos[joints]
    d.ctrl[acts]=0
    for _ in range(500): mujoco.mj_step(m,d)
    assert all(abs(d.qpos[j])<.003 for j in joints),d.qpos[joints]
