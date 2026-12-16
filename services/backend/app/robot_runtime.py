"""Simulation-only runtime. MuJoCo model/data are owned by one dedicated thread."""
from __future__ import annotations
import hashlib
import logging
from concurrent.futures import ThreadPoolExecutor
import json
import math
import threading
import time
from pathlib import Path
from typing import Any
from .runtime_monitor import RuntimeMonitor, frame_age_valid

ROOT = Path(__file__).resolve().parents[3]
JOINTS = ('shoulder_pan_joint','shoulder_lift_joint','elbow_joint','wrist_1_joint','wrist_2_joint','wrist_3_joint')
DT = .004
MAX_AGE_MS = 350
LEASE_MS = 750
TRACKING_HOLD_MS = 250
TRACKING_LEASE_MS = 700
RUNTIME_STALL_MS = 150
LOG = logging.getLogger("uvicorn.error.kinetiq.runtime")

class Safety:
    """Called under the runtime lock. All state-changing commands share this gate."""
    def __init__(self, low, high, velocity):
        self.low, self.high, self.velocity = tuple(low), tuple(high), tuple(velocity)
        self.mode = 'READY'
        self.owner = None
        self.last_seen = 0.0
        self.last_target = -1e9
        self.target = None
        self.reason = 'Explicit arm required'
        self.reset_requested = False
        self.hard_fault = False
        self.revision = 0
        self.cartesian = None
        self.grip = None
        self.ik_status = "Idle"
        self.control_mode = "manual"
        self.last_tracking = None
        self.hold_requested = False
        self.grip_hold_requested = False
        self.tracking_suspended = False
        self.orientation = None
        self.last_stop_reason = None
        self.last_collision_pairs = []
        self.reset_status = "Idle"
        self.motion_revision = 0
        self.plan_goal = None
        self.plan_kind = "plan"
        self.plan_status = "Idle"
        self.monitor = RuntimeMonitor()
        self.cartesian_seq = None
        self.cartesian_at = None

    def cancel_motion(self):
        self.motion_revision += 1
        self.cartesian_seq = self.cartesian_at = None
        self.plan_goal = None
        self.plan_kind = "plan"
        self.plan_status = "Idle"

    def stop(self, mode, reason):
        self.cancel_motion()
        self.monitor.event("stop",reason,mode=mode,contacts=[list(p) for p in self.last_collision_pairs] if mode=="ESTOP" else [])
        if self.reset_requested: self.reset_status = "Cancelled: "+reason
        self.reset_requested = False
        self.mode = mode
        if mode == 'FAULT': self.hard_fault = True
        self.target = None
        self.cartesian = None
        self.grip = None
        self.reason = reason
        if reason != "Disarmed" or self.last_stop_reason is None: self.last_stop_reason = reason
        if mode in ("ESTOP", "FAULT"): LOG.warning("%s: %s; contacts=%s",mode,reason,self.last_collision_pairs)
        self.revision += 1
        self.last_tracking = None
        self.control_mode = "manual"
        self.hold_requested = False
        self.grip_hold_requested = False
        self.tracking_suspended = False
        self.orientation = None

    def claim(self, session, now):
        if self.owner is not None: return False
        self.owner = session
        self.monitor.event("claim","Control session claimed")
        self.last_seen = now
        return True

    def release(self, session, reason="Connection closed; manual arm required"):
        if session == self.owner:
            self.owner = None
            self.monitor.event("release",reason)
            if self.reset_requested:
                self.reset_requested=False; self.reset_status='Cancelled: connection closed'
            if self.mode=='ARMED': self.stop('READY',reason)
            elif self.mode=='READY':
                # A later transport close must not erase the earlier stop diagnosis.
                self.cancel_motion(); self.revision += 1; self.reason=reason

    def hold_motion(self, tracking_lost=False):
        self.cancel_motion()
        if tracking_lost: self.monitor.event("hold","Tracking unavailable; motion held")
        self.target = None
        self.cartesian = None
        self.orientation = None
        self.hold_requested = True
        if tracking_lost:
            self.grip = None
            self.grip_hold_requested = True
            self.tracking_suspended = True

    def expire(self, now):
        if self.owner is not None and now-self.last_seen > LEASE_MS:
            self.release(self.owner,'Connection watchdog; manual arm required')
            LOG.info('Connection lease expired; mode=%s',self.mode)

        if self.mode == "ARMED" and self.control_mode == "gesture":
            age = float('inf') if self.last_tracking is None else now-self.last_tracking
            if age > TRACKING_LEASE_MS:
                self.stop("READY", "Hand tracking expired; manual arm required")
            elif age > TRACKING_HOLD_MS and not self.tracking_suspended:
                self.hold_motion(tracking_lost=True)

    def check_runtime_gap(self, lateness_ms):
        if self.mode == "ARMED" and lateness_ms > RUNTIME_STALL_MS:
            self.stop("READY", "Physics scheduling stalled; manual arm required")
            return True
        return False

    def command(self, session, action, payload, now):
        self.expire(now)
        # E-stop is out-of-band: no rate limit, no freshness dependency, no target queue.
        if action == 'estop':
            if self.owner != session: return False, 'Session does not own control'
            if self.hard_fault: return True, self.reason # never downgrade a hard fault
            if self.mode == 'ESTOP' and not self.reset_requested: return True, self.reason
            self.stop('ESTOP','Software emergency stop latched')
            self.reset_requested = False
            return True, self.reason
        if self.owner != session: return False, 'Session does not own control'
        # Any authenticated owner traffic keeps the lease alive, including a drag.
        self.last_seen = now
        if action == 'poll':
            return True, 'Snapshot'
        if action == 'disarm':
            if self.mode not in ('ESTOP','FAULT'): self.stop('READY','Disarmed')
            return True, self.reason
        if action not in ('arm','reset','target','home','cartesian','cartesian_path','gripper','tracking','gesture_move','gesture_grip','gesture_hold'): return False, 'Unknown command'
        # Server-issued snapshot time is an upper bound on permitted command freshness.
        stamp = payload.get('snapshot_ms')
        if type(stamp) not in (int,float) or not math.isfinite(stamp) or not 0 <= now-stamp <= MAX_AGE_MS:
            return False, 'Stale or invalid snapshot'
        if action == 'reset':
            if self.hard_fault or self.mode not in ('ESTOP','READY'): return False, 'Disarm before reset; faults require service restart'
            if self.reset_requested: return True, 'Reset already pending'
            self.cancel_motion()
            self.target = self.cartesian = self.orientation = self.grip = None
            self.reset_requested = True
            self.reset_status = 'Pending home validation'
            LOG.info('Reset requested by control owner')
            return True, 'Reset queued; awaiting physics confirmation'
        if action == 'arm':
            if self.hard_fault or self.mode != 'READY' or self.reset_requested: return False, 'Not ready; reset or restart required'
            mode = payload.get('control_mode', 'manual')
            if mode not in ('manual','gesture'): return False,'Invalid control mode'
            self.control_mode = mode
            self.tracking_suspended = False
            self.last_tracking = now if mode == 'gesture' else None
            self.mode = 'ARMED'; self.reason = 'Armed'; self.last_seen = now
            return True, self.reason
        if self.mode != 'ARMED' or self.reset_requested: return False, 'Not armed'
        if self.control_mode == 'gesture':
            if action not in ('tracking','gesture_move','gesture_grip','gesture_hold'): return False,'Gesture mode owns motion'
            if action in ('tracking','gesture_move','gesture_grip') and 'frame_age_ms' in payload and not frame_age_valid(payload['frame_age_ms']):
                return False,'Stale hand frame'
            if action == 'tracking':
                self.last_tracking = now
                self.tracking_suspended = False
                return True,'Tracking accepted'
            if action == 'gesture_hold':
                self.hold_motion(tracking_lost=payload.get('tracking_lost') is True)
                return True,'Motion held'
            if self.tracking_suspended: return False,'Tracking hold; fresh tracking required'
            if action == 'gesture_grip': action='gripper'
            elif action == 'gesture_move': action='cartesian'
        elif action in ('tracking','gesture_move','gesture_grip','gesture_hold'): return False,'Gesture mode not armed'
        if now-self.last_target < 10: return False, 'Target rate limited'
        if action == 'gripper':
            value=payload.get('closure')
            if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=1: return False,'Invalid closure'
            if self.control_mode == 'gesture': self.hold_motion()
            elif self.plan_goal is not None or self.plan_status.startswith(('Planning','Executing','Direct path','RRT-Connect','Cartesian waypoints')): self.hold_motion()
            self.grip=float(value); self.grip_hold_requested=False; self.last_target=now
            return True,'Gripper accepted'
        if action in ('cartesian','cartesian_path'):
            xyz=payload.get('xyz')
            if not isinstance(xyz,list) or len(xyz)!=3 or any(type(v) not in (int,float) or not math.isfinite(v) or abs(v)>1.1 for v in xyz): return False,'Invalid Cartesian target'
            quat=payload.get('quat')
            if quat is not None:
                if self.control_mode!='gesture' or not isinstance(quat,list) or len(quat)!=4 or any(type(v) not in (int,float) or not math.isfinite(v) or abs(v)>1.001 for v in quat): return False,'Invalid orientation quaternion'
                norm=math.hypot(*quat)
                if abs(norm-1)>.005: return False,'Orientation quaternion must be unit length'
                quat=tuple(v/norm for v in quat)
            if action=='cartesian_path' and (math.hypot(*xyz)>1.1 or xyz[2]<.04): return False,'Target outside workspace'
            self.cancel_motion()
            if action=='cartesian_path':
                self.target=self.cartesian=self.orientation=None
                self.hold_requested=True
                self.grip=None; self.grip_hold_requested=True
                self.plan_goal=tuple(xyz); self.plan_kind='cartesian_path'
                self.plan_status='Planning Cartesian path'; self.last_target=now
                return True,'Cartesian path planning queued'
            self.orientation=quat
            self.cartesian=tuple(xyz); self.target=None; self.last_target=now; self.ik_status='Queued'
            self.cartesian_seq=payload.get('_server_seq'); self.cartesian_at=now
            if self.control_mode=='gesture': self.monitor.count('gesture_ik_accepted')
            return True,'IK queued'
        values = payload.get('joints')
        if not isinstance(values,list) or len(values)!=6 or any(type(x) not in (int,float) or not math.isfinite(x) for x in values):
            return False, 'Six finite joint values required'
        if any(not a <= x <= b for x,a,b in zip(values,self.low,self.high)): return False, 'Joint or actuator position limit'
        self.cancel_motion()
        self.cartesian = None
        self.orientation = None
        if action == 'home':
            self.target = None
            self.hold_requested = True
            self.grip=None; self.grip_hold_requested=True
            self.plan_goal = tuple(values)
            self.plan_status = 'Planning home'
            self.last_target = now
            return True, 'Home planning queued'
        self.target = tuple(values)  # latest-value mailbox; no backlog
        self.last_target = now
        return True, 'Target accepted'

    def finish_reset(self, valid, reason, pairs=()):
        if not self.reset_requested: return
        self.reset_requested = False
        if not valid:
            self.reset_status = 'Rejected: '+reason
            self.last_collision_pairs = list(pairs) or self.last_collision_pairs
            self.stop('ESTOP',reason)
        else:
            self.reset_status = 'Complete; explicit arm required'
            self.hold_requested = self.grip_hold_requested = False
            self.mode = 'READY'
            self.reason = self.reset_status
            self.ik_status = 'Idle'
            self.revision += 1
        self.monitor.event('reset',self.reset_status)
        LOG.info('Reset result: %s', self.reset_status)

    def advance(self, current, dt):
        if self.mode != 'ARMED' or self.target is None: return tuple(current)
        return tuple(max(lo,min(hi,x+max(-v*.5*dt,min(v*.5*dt,y-x)))) for x,y,v,lo,hi in zip(current,self.target,self.velocity,self.low,self.high))

class SimulationWorker:
    def __init__(self):
        self.lock = threading.RLock()
        self.stop_event = threading.Event()
        self.ready = threading.Event()
        self.safety: Safety | None = None
        self.snapshot: dict[str,Any] = {'mode':'LOADING','reason':'Loading pinned UR5e'}
        self.published_at_ms = time.perf_counter()*1000
        self.home = []
        self.thread = threading.Thread(target=self._run,name='kinetiq-physics',daemon=True)
        self.thread.start()

    def close(self):
        self.stop_event.set(); self.thread.join(3)
        if self.thread.is_alive(): LOG.error("Physics worker did not terminate within shutdown budget")

    def get(self):
        with self.lock:
            now=time.perf_counter()*1000
            return {**self.snapshot, **({'mode':self.safety.mode,'reason':self.safety.reason,'armed':self.safety.mode=='ARMED','control_mode':self.safety.control_mode,'tracking_suspended':self.safety.tracking_suspended,'grip_target':self.safety.grip,'last_stop_reason':self.safety.last_stop_reason,'last_collision_pairs':self.safety.last_collision_pairs,'reset_pending':self.safety.reset_requested,'reset_status':self.safety.reset_status,'plan_status':self.safety.plan_status,'runtime':self.safety.monitor.summary(now),'motion_trace':self.snapshot.get('motion_trace') if self.safety.mode=='ARMED' and not self.safety.tracking_suspended and (self.snapshot.get('motion_trace') or {}).get('revision')==self.safety.revision else None} if self.safety else {}), 'snapshot_ms':now, 'state_age_ms':max(0.0,now-self.published_at_ms)}

    def claim(self, session):
        with self.lock:
            if self.safety:
                now=time.perf_counter()*1000; self.safety.expire(now)
                return self.safety.claim(session,now)
            return False

    def release(self, session):
        with self.lock:
            if self.safety: self.safety.release(session)

    def command(self, session, action, payload):
        with self.lock:
            if not self.safety: return False,'Simulation unavailable'
            if action == 'home': payload = {**payload,'joints':self.home}
            now=time.perf_counter()*1000
            if action in ('arm','target','home','cartesian','cartesian_path','gripper','tracking','gesture_move','gesture_grip') and now-self.published_at_ms>RUNTIME_STALL_MS:
                self.safety.check_runtime_gap(now-self.published_at_ms)
                ok,reason=False,'Physics snapshot stale; manual arm required'
            else:
                ok,reason=self.safety.command(session,action,payload,now)
            if not ok:
                self.safety.monitor.count('rejected')
                if action in ('arm','reset') or reason not in ('Target rate limited','Stale or invalid snapshot','Stale hand frame'):
                    self.safety.monitor.event('rejection',reason,action=action)
            return ok,reason

    def _run(self):
        try:
            with ThreadPoolExecutor(max_workers=1,thread_name_prefix="kinetiq-motion") as executor:
                self._physics(executor)
        except Exception as exc:
            LOG.exception("Simulation worker failed")
            with self.lock:
                if self.safety: self.safety.stop('FAULT','Simulation fault')
                self.snapshot = {'mode':'FAULT','reason':str(exc)}
                self.published_at_ms=time.perf_counter()*1000
            self.ready.set()

    def _physics(self, executor):
        import mujoco
        import numpy as np
        vendor=ROOT/'vendor'; directory=vendor/'mujoco_menagerie'/'universal_robots_ur5e'
        pin=json.loads((vendor/'menagerie.lock.json').read_text(encoding='utf-8-sig'))
        import subprocess
        sha=subprocess.check_output(['git','-C',str(directory.parent),'rev-parse','HEAD'],text=True).strip()
        if sha!=pin['commit']: raise RuntimeError('Menagerie commit mismatch')
        for name,digest in pin['model_files_sha256'].items():
            if hashlib.sha256((directory/name).read_bytes()).hexdigest()!=digest: raise RuntimeError('Model hash mismatch: '+name)
        from .motion_planning import plan_joint_path, JointTrajectory, cartesian_waypoints
        from .robotics import build_model, solve_position, solve_pose, collision_names, name_id, EXTRA, JAW_TRAVEL, compiled_task_layout
        original=mujoco.MjModel.from_xml_path(str(directory/'scene.xml'))
        model=build_model(directory,original)
        data=mujoco.MjData(model)
        ids=[mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_JOINT,n) for n in JOINTS]
        if min(ids)<0 or len(set(ids))!=6 or model.nu!=8: raise RuntimeError('Unexpected UR5e topology')
        q=[int(model.jnt_qposadr[i]) for i in ids]; dof=[int(model.jnt_dofadr[i]) for i in ids]
        bodies=[int(model.jnt_bodyid[i]) for i in ids]
        acts=[next(a for a in range(model.nu) if int(model.actuator_trnid[a,0])==i) for i in ids]
        if not all(model.jnt_limited[i] for i in ids) or not all(model.actuator_ctrllimited[a] and model.actuator_forcelimited[a] for a in acts): raise RuntimeError('Required compiled limits absent')
        low=[max(float(model.jnt_range[i,0]),float(model.actuator_ctrlrange[a,0])) for i,a in zip(ids,acts)]
        high=[min(float(model.jnt_range[i,1]),float(model.actuator_ctrlrange[a,1])) for i,a in zip(ids,acts)]
        policy=json.loads((ROOT/'services/backend/models/ur5e/phase2_policy.json').read_text())
        velocity=policy['max_joint_velocity_rad_s']
        if len(velocity)!=6 or any(not math.isfinite(v) or v<=0 for v in velocity): raise RuntimeError('Invalid velocity policy')
        def reset(destination):
            key=mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_KEY,'home')
            if key>=0: mujoco.mj_resetDataKeyframe(model,destination,key)
            elif model.nkey: mujoco.mj_resetDataKeyframe(model,destination,0)
            else: mujoco.mj_resetData(model,destination)
            mujoco.mj_forward(model,destination)
            return tuple(float(destination.qpos[i]) for i in q)
        current=reset(data); self.home=list(current)
        if any(not l<=v<=h for l,v,h in zip(low,current,high)): raise RuntimeError('Home outside limits')
        data.ctrl[acts]=current
        jaw_acts=[name_id(model,mujoco.mjtObj.mjOBJ_ACTUATOR,n+'_drive') for n in ('left','right')]
        jaw_q=[int(model.jnt_qposadr[name_id(model,mujoco.mjtObj.mjOBJ_JOINT,n+'_slide')]) for n in ('left','right')]
        site=name_id(model,mujoco.mjtObj.mjOBJ_SITE,'kinetiq_tcp')
        extras={n:name_id(model,mujoco.mjtObj.mjOBJ_GEOM,n) for n in EXTRA}
        safety=Safety(low,high,velocity)
        from .experiments import object_observation
        object_body=name_id(model,mujoco.mjtObj.mjOBJ_BODY,'task_object')
        object_geom=extras['task_cube']
        pad_ids=(extras['left_pad'],extras['right_pad'])
        floor_geom=name_id(model,mujoco.mjtObj.mjOBJ_GEOM,'floor')
        support_geom=extras['task_platform']
        pickup_geom=extras['task_pickup']
        layout=compiled_task_layout(model)
        object_joint=name_id(model,mujoco.mjtObj.mjOBJ_JOINT,'task_free')
        object_dof=int(model.jnt_dofadr[object_joint])
        visual_ids=[i for i in range(model.ngeom) if model.geom_type[i] == mujoco.mjtGeom.mjGEOM_MESH and model.geom_group[i] == 2 and model.geom_bodyid[i] != 0]
        original_ids=[i for i in range(original.ngeom) if original.geom_type[i]==mujoco.mjtGeom.mjGEOM_MESH and original.geom_group[i]==2 and original.geom_bodyid[i]!=0]
        if len(original_ids)!=len(visual_ids): raise RuntimeError('Visual topology mismatch')
        ik_solve_ms=None
        orientation_error_deg=None
        future=None; future_seq=None; future_accepted=None; pending_motion=None; rendered_trace=None; trajectory=None; trajectory_revision=-1; trajectory_time=0.; trajectory_scene=None
        scene_indices=[i for i in range(model.nq) if i not in q]
        # Motion jobs see immutable qpos copies and own MjData; no live data access.
        def motion_job(kind, initial, goal, orientation, revision, mode, submitted):
            scratch=mujoco.MjData(model); scratch.qpos[:]=initial
            started=time.perf_counter_ns(); err=None
            if kind=='plan':
                def valid(candidate):
                    scratch.qpos[q]=candidate; mujoco.mj_forward(model,scratch)
                    return not collision_names(model,scratch)
                solution,reason=plan_joint_path(initial[q],goal,low,high,valid)
            elif kind=='cartesian_path':
                mujoco.mj_forward(model,scratch)
                path=[initial[q].tolist()]; solution=None; reason='Cartesian path failed'
                deadline=time.perf_counter()+.35
                for waypoint in cartesian_waypoints(scratch.site_xpos[site].copy(),goal):
                    remaining=(deadline-time.perf_counter())*1000
                    if remaining<=0: reason='Cartesian path budget exceeded'; break
                    result,msg=solve_position(model,scratch,q,dof,site,waypoint,low,high,budget_ms=remaining)
                    if result is None: reason=msg; break
                    scratch.qpos[q]=result; path.append(result)
                else: solution=path; reason='Cartesian waypoints validated'
            elif orientation is None:
                solution,reason=solve_position(model,scratch,q,dof,site,goal,low,high,budget_ms=25 if mode=='gesture' else 150)
            else:
                solution,reason,err=solve_pose(model,scratch,q,dof,site,goal,orientation,low,high,budget_ms=25)
            return kind,revision,initial,solution,reason,err,(time.perf_counter_ns()-started)/1e6,submitted
        def publish():
            # mj_step may leave position-dependent fields at the preceding integration state.
            mujoco.mj_forward(model,data)
            poses=[]
            for old_id,i in zip(original_ids,visual_ids):
                quat=np.empty(4); mujoco.mju_mat2Quat(quat,data.geom_xmat[i])
                poses.append({"id":old_id,"pos":data.geom_xpos[i].tolist(),"quat":quat.tolist()})
            extra=[]
            for name,i in extras.items():
                quat=np.empty(4); mujoco.mju_mat2Quat(quat,data.geom_xmat[i])
                extra.append({'name':name,'pos':data.geom_xpos[i].tolist(),'quat':quat.tolist(),'half':model.geom_size[i,:3].tolist()})
            tcp_quat=np.empty(4); mujoco.mju_mat2Quat(tcp_quat,data.site_xmat[site])
            self.snapshot={'extra_poses':extra,'tcp':data.site_xpos[site].tolist(),'tcp_quat':tcp_quat.tolist(),'orientation_error_deg':orientation_error_deg,'jaw_positions':[float(data.qpos[i]) for i in jaw_q],'ik_status':safety.ik_status,**({'ik_solve_ms':ik_solve_ms} if ik_solve_ms is not None else {}),'collision_pairs':collision_names(model,data),'visual_poses':poses,'mode':safety.mode,'reason':safety.reason,'joints':[float(data.qpos[i]) for i in q], 'velocities':[float(data.qvel[i]) for i in dof], 'target':list(safety.target if safety.target is not None else current),'setpoint':list(current),'home':self.home,'low':low,'high':high,'velocity_limits':velocity,'points':[[0.,0.,0.]]+[[float(v) for v in data.xpos[b]] for b in bodies], 'wrist_axes':[[float(v) for v in row] for row in data.xmat[bodies[-1]].reshape(3,3).T], 'sim_time':float(data.time),'contacts':int(data.ncon),'model':'UR5e','commit':sha,'physics_hz_target':250,'timestep_ms':4,'steps':steps,'overruns':overruns,'skipped':skipped,'armed':safety.mode=='ARMED'}
            self.snapshot['object_observation']=object_observation(model,data,object_body,object_geom,pad_ids,floor_geom,object_dof,support_geom,pickup_geom)
            self.snapshot['task_layout']=layout
            self.snapshot['motion_trace']=rendered_trace if safety.mode=='ARMED' and not safety.tracking_suspended else None
            self.published_at_ms=time.perf_counter()*1000
        steps=overruns=skipped=0
        with self.lock:
            self.safety=safety
            pairs=collision_names(model,data)
            if pairs:
                safety.last_collision_pairs=pairs; safety.stop('ESTOP','Initial home contact; reset required')
            publish()
        self.ready.set(); deadline=time.perf_counter_ns(); period=4_000_000; last_publish=0
        while not self.stop_event.is_set():
            while True:
                remaining=deadline-time.perf_counter_ns()
                if remaining<=0: break
                if remaining>300_000: time.sleep((remaining-300_000)/1e9)
                if self.stop_event.is_set(): return
            with self.lock:
                safety.expire(time.perf_counter()*1000)
                lateness_ms=max(0.,(time.perf_counter_ns()-deadline)/1e6)
                safety.check_runtime_gap(lateness_ms)
                if safety.mode!='ARMED' or safety.tracking_suspended:
                    pending_motion=None; rendered_trace=None
                if safety.reset_requested:
                    # Validate a fresh home in isolation before clearing the latch.
                    candidate=mujoco.MjData(model); home=reset(candidate)
                    pairs=collision_names(model,candidate)
                    valid=np.isfinite(candidate.qpos).all() and all(l<=x<=h for x,l,h in zip(home,low,high)) and not pairs
                    if valid:
                        current=reset(data); data.ctrl[acts]=current; data.ctrl[jaw_acts]=data.qpos[jaw_q]
                        orientation_error_deg=None; ik_solve_ms=None
                    safety.finish_reset(valid,'Home pose failed reset validation',pairs)
                    last_publish=0
                if trajectory is not None and trajectory_revision!=safety.motion_revision: trajectory=None
                if future is not None and future.done():
                    try:
                        kind,revision,initial,solution,reason,err,elapsed,submitted=future.result()
                    except Exception:
                        LOG.exception('Motion job failed')
                        safety.stop('FAULT','Motion worker failed; restart required')
                        kind,revision,initial,solution,reason,err,elapsed,submitted='ik',-1,data.qpos.copy(),None,'Motion worker failed',None,0,time.perf_counter()
                    future=None
                    safety.monitor.observe('ik_ms',elapsed) if kind=='ik' else safety.monitor.count('plan_jobs')
                    if revision!=safety.motion_revision: safety.monitor.count('superseded_jobs')
                    if safety.mode=='ARMED' and not safety.tracking_suspended and revision==safety.motion_revision:
                        # A plan is valid only for the captured scene/start. Never execute an old result.
                        drift=float(np.max(np.abs(data.qpos[q]-initial[q])))
                        scene_drift=float(np.max(np.abs(data.qpos[scene_indices]-initial[scene_indices])))
                        if drift>(.012 if kind!='ik' else .04) or scene_drift>.012 or time.perf_counter()-submitted>(.15 if kind=='ik' and safety.control_mode=='gesture' else .6) or (future_seq is not None and future_accepted is not None and time.perf_counter()*1000-future_accepted>150):
                            solution=None; reason='Start or scene changed; holding, retry target'
                        if kind!='ik':
                            safety.plan_status=reason
                            if solution is not None:
                                trajectory=JointTrajectory(solution,np.asarray(velocity)*.4,[.4]*6)
                                trajectory_revision=revision; trajectory_time=0.; trajectory_scene=data.qpos[scene_indices].copy()
                                safety.plan_status='Executing validated joint path'
                        else:
                            safety.ik_status=reason; ik_solve_ms=elapsed; orientation_error_deg=err
                            if solution is not None:
                                safety.target=tuple(solution)
                                if future_seq is not None and future_accepted is not None:
                                    pending_motion=(future_seq,future_accepted,data.qpos[q].copy(),np.asarray(solution)-data.qpos[q],safety.motion_revision)
                            else:
                                safety.monitor.count('ik_rejected'); safety.target=None; current=tuple(float(data.qpos[i]) for i in q)
                if safety.mode=='ARMED':
                    if safety.hold_requested:
                        current=tuple(float(data.qpos[i]) for i in q); safety.hold_requested=False
                    if safety.grip_hold_requested:
                        data.ctrl[jaw_acts]=data.qpos[jaw_q]; safety.grip_hold_requested=False
                    if future is None and (safety.cartesian is not None or safety.plan_goal is not None):
                        kind=safety.plan_kind if safety.plan_goal is not None else 'ik'
                        goal=safety.plan_goal if kind!='ik' else safety.cartesian
                        orientation=safety.orientation
                        safety.plan_goal=None; safety.cartesian=None; safety.orientation=None
                        future_seq=safety.cartesian_seq if kind=='ik' and safety.control_mode=='gesture' else None
                        future_accepted=safety.cartesian_at
                        if future_accepted is not None: safety.monitor.observe('queue_ms',time.perf_counter()*1000-future_accepted)
                        future=executor.submit(motion_job,kind,data.qpos.copy(),goal,orientation,safety.motion_revision,safety.control_mode,time.perf_counter())
                    if safety.grip is not None: data.ctrl[jaw_acts]=safety.grip*JAW_TRAVEL
                    if trajectory is not None:
                        if np.max(np.abs(data.qpos[q]-current))>.10 or np.max(np.abs(data.qpos[scene_indices]-trajectory_scene))>.02:
                            trajectory=None; safety.plan_status='Tracking or scene deviation; planned path stopped'; safety.target=None; current=tuple(float(data.qpos[i]) for i in q)
                        else:
                            trajectory_time+=DT; current,done=trajectory.sample(trajectory_time)
                            if done:
                                safety.target=tuple(current); trajectory=None; safety.plan_status='Final setpoint reached; verify actual joints'
                    else: current=safety.advance(current,DT)
                    data.ctrl[acts]=current
                    step_start=time.perf_counter_ns(); mujoco.mj_step(model,data); steps+=1
                    safety.monitor.step(time.perf_counter()*1000,(time.perf_counter_ns()-step_start)/1e6,lateness_ms)
                    actual=data.qpos[q]; speed=data.qvel[dof]
                    if pending_motion is not None:
                        trace_seq,accepted_at,start_q,direction,trace_revision=pending_motion
                        if trace_revision!=safety.motion_revision or time.perf_counter()*1000-accepted_at>500:
                            pending_motion=None
                        elif np.linalg.norm(direction)>1e-4 and np.dot(actual-start_q,direction)/np.linalg.norm(direction)>.0002:
                            safety.monitor.count('motion_observed')
                            rendered_trace={'seq':trace_seq,'accept_to_motion_ms':time.perf_counter()*1000-accepted_at,'revision':safety.revision}
                            pending_motion=None
                    pairs=collision_names(model,data)
                    if pairs:
                        safety.last_collision_pairs=pairs
                        safety.stop('ESTOP','Unexpected contact; reset required')
                    if not np.isfinite(actual).all() or not np.isfinite(speed).all() or any(x<l-.001 or x>h+.001 for x,l,h in zip(actual,low,high)) or any(abs(x)>v*1.05 for x,v in zip(speed,velocity)):
                        safety.stop('FAULT','Measured joint position/velocity exceeded policy; simulation paused')
                else:
                    # Software pause: no physics step while disarmed or latched.
                    current=tuple(float(data.qpos[i]) for i in q); data.qvel[:]=0; data.ctrl[acts]=current; data.ctrl[jaw_acts]=data.qpos[jaw_q]
                now=time.perf_counter_ns()
                if now-last_publish>=20_000_000 or safety.mode!=self.snapshot.get('mode'):
                    publish(); last_publish=now
            deadline+=period; now=time.perf_counter_ns()
            if now>deadline:
                overruns+=1
                behind=(now-deadline)//period+1
                if behind>2: skipped+=behind-2; deadline+=(behind-2)*period
