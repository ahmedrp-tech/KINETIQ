"""Phase 3B simulation-only tool model and bounded position IK."""
from pathlib import Path
import xml.etree.ElementTree as ET
import time
import numpy as np
from .task_layout import near_home_layout, task_layout, PICKUP_HEIGHT

JAW_TRAVEL = .032
EXTRA = {'tool_palm': [.045,.035,.018], 'left_pad':[.008,.022,.035], 'right_pad':[.008,.022,.035], 'task_cube':[.02,.02,.02], 'task_platform':[.055,.055,.012], 'task_pickup':[.013,.013,PICKUP_HEIGHT/2]}

def build_model(directory: Path, original=None):
    import mujoco
    # Derive the pickup station from the actual pinned home attachment pose.
    if original is None: original=mujoco.MjModel.from_xml_path(str(directory/'scene.xml'))
    home=mujoco.MjData(original)
    key=mujoco.mj_name2id(original,mujoco.mjtObj.mjOBJ_KEY,'home')
    if key>=0: mujoco.mj_resetDataKeyframe(original,home,key)
    elif original.nkey: mujoco.mj_resetDataKeyframe(original,home,0)
    else: mujoco.mj_resetData(original,home)
    mujoco.mj_forward(original,home)
    site=name_id(original,mujoco.mjtObj.mjOBJ_SITE,'attachment_site')
    rotation=home.site_xmat[site].reshape(3,3)
    tcp=home.site_xpos[site]+.085*rotation[:,2]
    layout,platform_pos,platform_half=near_home_layout(tcp,rotation)
    # Expand the pinned include without altering any vendor file.
    scene=ET.parse(directory/'scene.xml').getroot()
    arm=ET.parse(directory/'ur5e.xml').getroot()
    inc=scene.find('include'); scene.remove(inc)
    for element in list(arm):
        if element.tag in ('worldbody','asset'):
            destination=scene.find(element.tag)
            if destination is None: scene.append(element)
            else:
                for child in reversed(list(element)): destination.insert(0,child)
        else: scene.insert(0,element)
    scene.find('compiler').set('meshdir',str((directory/'assets').resolve()))
    wrist=scene.find(".//body[@name='wrist_3_link']")
    attachment=wrist.find("site[@name='attachment_site']")
    tool=ET.SubElement(wrist,'body',name='kinetiq_tool',pos=attachment.get('pos'),quat=attachment.get('quat'),childclass='main')
    ET.SubElement(tool,'geom',name='tool_palm',type='box',size='.045 .035 .018',pos='0 0 .022',mass='.09',friction='1 .01 .001')
    ET.SubElement(tool,'site',name='kinetiq_tcp',pos='0 0 .085',size='.004')
    for name,sign in [('left',1),('right',-1)]:
        jaw=ET.SubElement(tool,'body',name=name+'_jaw',pos=f'{sign*.043} 0 .085')
        ET.SubElement(jaw,'joint',name=name+'_slide',type='slide',axis=f'{-sign} 0 0',range='0 .032',limited='true',damping='2',armature='.005')
        ET.SubElement(jaw,'geom',name=name+'_pad',type='box',size='.008 .022 .035',mass='.025',friction='1.5 .015 .001',condim='4')
        ET.SubElement(scene.find('actuator'),'position',name=name+'_drive',joint=name+'_slide',kp='180',kv='8',ctrlrange='0 .032',forcerange='-12 12',ctrllimited='true',forcelimited='true')
    # Append a collision-enabled, static shelf to worldbody. No vendor asset edits.
    ET.SubElement(scene.find('worldbody'),'geom',name='task_platform',type='box',
                  pos=' '.join(map(str,platform_pos)), size=' '.join(map(str,platform_half)),
                  friction='1.2 .01 .001',condim='4',contype='1',conaffinity='1',rgba='.25 .32 .40 1')
    # Narrow pedestal is smaller than the cube, giving both jaw tips clearance.
    sx,sy,_=layout['cube_start']
    ET.SubElement(scene.find('worldbody'),'geom',name='task_pickup',type='box',
                  pos=f"{sx} {sy} {layout['surface_z'] + PICKUP_HEIGHT/2}",
                  size=f".013 .013 {PICKUP_HEIGHT/2}",
                  friction='1.2 .01 .001',condim='4',contype='1',conaffinity='1',rgba='.34 .44 .55 1')
    cube_pos=' '.join(str(v) for v in layout['cube_start'])
    obj=ET.SubElement(scene.find('worldbody'),'body',name='task_object',pos=cube_pos)
    ET.SubElement(obj,'freejoint',name='task_free')
    ET.SubElement(obj,'geom',name='task_cube',type='box',size='.02 .02 .02',mass='.035',friction='1.2 .01 .001',condim='4')
    for key in scene.findall('keyframe/key'):
        key.set('qpos',key.get('qpos')+' 0 0 '+cube_pos+' 1 0 0 0')
        key.set('ctrl',key.get('ctrl')+' 0 0')
    model=mujoco.MjModel.from_xml_string(ET.tostring(scene,encoding='unicode')); model.opt.timestep=.004
    return model

def compiled_task_layout(model):
    import mujoco
    cube=name_id(model,mujoco.mjtObj.mjOBJ_BODY,'task_object')
    shelf=name_id(model,mujoco.mjtObj.mjOBJ_GEOM,'task_platform')
    start=model.body_pos[cube]
    goal=2*model.geom_pos[shelf,:2]-start[:2]
    return task_layout(start.tolist(),goal.tolist())

def name_id(model, kind, name):
    import mujoco
    i=mujoco.mj_name2id(model,kind,name)
    if i<0: raise ValueError('Missing '+name)
    return i

def collision_names(model,data):
    import mujoco
    allowed={frozenset(('floor','task_cube')),frozenset(('task_platform','task_cube')),frozenset(('task_pickup','task_cube')),frozenset(('left_pad','task_cube')),frozenset(('right_pad','task_cube'))}
    result=[]
    for c in data.contact[:data.ncon]:
        if c.dist>0: continue
        names=[mujoco.mj_id2name(model,mujoco.mjtObj.mjOBJ_GEOM,int(i)) or f'geom_{i}' for i in (c.geom1,c.geom2)]
        if frozenset(names) not in allowed: result.append(names)
    return result

def _solve_ik(model, live, q, dof, site, goal, low, high, quat=None, budget_ms=None):
    """Damped least squares on a scratch MjData, bounded iterations and sampled path check.

    Orientation residual is the shortest world-frame rotation vector (radians),
    weighted against translation (meters). No mutation of live physics state.
    The soft wall-clock budget is checked between MuJoCo calls, not a hard deadline.
    """
    import mujoco
    started=time.perf_counter()
    def expired():
        return budget_ms is not None and (time.perf_counter()-started)*1000>=budget_ms
    target=np.asarray(goal,dtype=float)
    if target.shape!=(3,) or not np.isfinite(target).all() or np.linalg.norm(target)>1.1 or target[2]<.04:
        return None,'Target outside workspace',None
    rotation=None
    if quat is not None:
        quat=np.asarray(quat,dtype=float)
        if quat.shape!=(4,) or not np.isfinite(quat).all() or abs(np.linalg.norm(quat)-1)>.005:
            return None,'Invalid orientation quaternion',None
        rotation=np.empty(9); mujoco.mju_quat2Mat(rotation,quat/np.linalg.norm(quat)); rotation=rotation.reshape(3,3)
    scratch=mujoco.MjData(model); scratch.qpos[:]=live.qpos
    start=scratch.qpos[q].copy(); jac=np.zeros((3,model.nv)); jr=np.zeros_like(jac)
    error_deg=None
    for _ in range(64):
        if expired(): return None,'IK time budget exceeded; holding',error_deg
        mujoco.mj_forward(model,scratch); error=target-scratch.site_xpos[site]
        angular=None
        if rotation is not None:
            # R_goal * R_current^T is the active correction in world coordinates.
            correction=np.ascontiguousarray((rotation@scratch.site_xmat[site].reshape(3,3).T).ravel())
            dq=np.empty(4); mujoco.mju_mat2Quat(dq,correction)
            if dq[0]<0: dq=-dq
            angular=np.empty(3); mujoco.mju_quat2Vel(angular,dq,1.)
            error_deg=float(np.degrees(np.linalg.norm(angular)))
        if np.linalg.norm(error)<.003 and (angular is None or error_deg<2.):
            solution=scratch.qpos[q].copy()
            for t in np.linspace(0,1,max(17,int(np.ceil(np.max(np.abs(solution-start))/.025))+1)):
                if expired(): return None,'IK path check time budget exceeded; holding',error_deg
                scratch.qpos[q]=start+t*(solution-start); mujoco.mj_forward(model,scratch)
                if collision_names(model,scratch): return None,'Sampled path collision',error_deg
            return solution.tolist(),'Pose IK target accepted' if rotation is not None else 'IK target accepted',error_deg
        mujoco.mj_jacSite(model,scratch,jac,jr,site)
        j=jac[:,dof]
        if angular is not None:
            weight=.12 # meters per radian, position remains important near singularities
            j=np.vstack((j,weight*jr[:,dof])); error=np.concatenate((error,weight*angular))
        singular=np.linalg.svd(j,compute_uv=False)[-1]
        damping=.015+.045*max(0.,1.-singular/.05) if angular is not None else .035+.035*max(0.,1.-singular/.05)
        try:
            inverse=j.T@np.linalg.solve(j@j.T+damping**2*np.eye(j.shape[0]),np.eye(j.shape[0]))
            delta=inverse@error
            if angular is None:
                # Small null-space bias away from the joint bounds.
                span=np.maximum(np.asarray(high)-np.asarray(low),1e-6)
                center=(np.asarray(high)+np.asarray(low))/2
                bias=np.clip((center-scratch.qpos[q])/span,-.5,.5)*.025
                delta+=(np.eye(len(q))-inverse@j)@bias
        except np.linalg.LinAlgError:
            return None,'IK numerical failure; holding',error_deg
        if not np.isfinite(delta).all(): return None,'IK non-finite solution; holding',error_deg
        scratch.qpos[q]=np.clip(scratch.qpos[q]+np.clip(delta,-.12,.12),low,high)
    return None,'IK did not converge; choose a nearby target',error_deg


def solve_position(model, live, q, dof, site, goal, low, high, budget_ms=None):
    solution,reason,_=_solve_ik(model,live,q,dof,site,goal,low,high,budget_ms=budget_ms)
    return solution,reason


def solve_pose(model,live,q,dof,site,goal,quat,low,high,budget_ms=None):
    """Optional 6D pose solver; same collision/limit checks as position-only IK."""
    return _solve_ik(model,live,q,dof,site,goal,low,high,quat=quat,budget_ms=budget_ms)
