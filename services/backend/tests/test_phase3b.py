import pytest
from app.robot_runtime import Safety, ROOT

def test_new_commands_require_arm_and_freshness():
    s=Safety([-2]*6,[2]*6,[.6]*6); assert s.claim('a',1000)
    def cmd(a,t=1010,**p): return s.command('a',a,{'snapshot_ms':t,**p},t)
    assert not cmd('cartesian',xyz=[.3,.1,.4])[0]
    assert cmd('arm')[0]
    assert not cmd('gripper',closure=2)[0]
    assert cmd('cartesian',1020,xyz=[.3,.1,.4])[0]
    assert cmd('gripper',1040,closure=1)[0]
    assert cmd('estop',1050)[0] and s.cartesian is None and s.grip is None
    assert not cmd('gripper',1060,closure=0)[0]

@pytest.mark.skipif(not (ROOT/'vendor/menagerie.lock.json').exists(),reason='Pinned model required')
def test_model_and_ik():
    import mujoco
    import numpy as np
    from app.robotics import build_model, solve_position, collision_names
    from app.robot_runtime import JOINTS
    m=build_model(ROOT/'vendor/mujoco_menagerie/universal_robots_ur5e'); d=mujoco.MjData(m)
    mujoco.mj_resetDataKeyframe(m,d,0); mujoco.mj_forward(m,d)
    assert m.nu==8 and m.nq==15 and m.opt.timestep==.004
    ids=[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,n) for n in JOINTS]
    q=[int(m.jnt_qposadr[i]) for i in ids]; dof=[int(m.jnt_dofadr[i]) for i in ids]
    site=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_SITE,'kinetiq_tcp')
    assert not collision_names(m,d)
    start=d.qpos.copy(); goal=d.site_xpos[site].copy(); goal[0]+=.005
    sol,reason=solve_position(m,d,q,dof,site,goal,m.jnt_range[ids,0],m.jnt_range[ids,1]); assert sol is not None,reason
    assert np.array_equal(start,d.qpos)
    assert solve_position(m,d,q,dof,site,[9,9,9],m.jnt_range[ids,0],m.jnt_range[ids,1])[0] is None
    d.qpos[q]=sol; mujoco.mj_forward(m,d); assert np.linalg.norm(d.site_xpos[site]-goal)<.003
