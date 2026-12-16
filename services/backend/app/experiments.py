"""Phase 8A: read-only physics observations, conservative trial scoring and disk recording.
No physics or command mutation. SQLite and gzip I/O are outside the runtime lock.
"""
from __future__ import annotations
import gzip
from contextlib import contextmanager
import json
import math
import sqlite3
import threading
import time
import uuid
from pathlib import Path

from .task_layout import CUBE_START, GOAL_XY, MIN_TRANSFER, NOMINAL_TOLERANCE, PRECISION_TOLERANCE, LAYOUT_ID, task_layout

SCENARIOS = {'pick_place': GOAL_XY, 'precision': GOAL_XY, 'free': None}
PERIOD = .05
MAX_SECONDS = 120
MAX_FRAMES = 2401
FIELDS = ('mode','reason','sim_time','joints','velocities','target','tcp','tcp_quat','jaw_positions','grip_target','object_observation','visual_poses','extra_poses','commit','collision_pairs','last_stop_reason','last_collision_pairs','ik_status','plan_status','steps','overruns','skipped','control_mode','runtime','state_age_ms','task_layout')


def object_observation(model,data,body,cube,pads,floor,dof,support=None,pickup=None):
    """Use compiled geom IDs, not commanded gripper closure or render state."""
    pairs={frozenset((int(c.geom1),int(c.geom2))) for c in data.contact[:data.ncon] if c.dist<=0}
    return {'position':data.xpos[body].tolist(), 'linear_speed':float(math.hypot(*data.qvel[dof:dof+3])),
            'angular_speed':float(math.hypot(*data.qvel[dof+3:dof+6])),
            'left_contact':frozenset((cube,pads[0])) in pairs,'right_contact':frozenset((cube,pads[1])) in pairs,
            'floor_contact':frozenset((cube,floor)) in pairs, 'support_contact':support is not None and frozenset((cube,support)) in pairs, 'pickup_contact':pickup is not None and frozenset((cube,pickup)) in pairs,'mass_kg':float(model.body_mass[body]),
            'friction':model.geom_friction[cube].tolist()}


class Trial:
    """One trial, conservative sampled evidence, no success from reset/teleport.
    Continuous bilateral contact over >= 0.10 simulated seconds precedes lift;
    release requires >= 0.40 simulated seconds settled on the actual raised support in destination.
    """
    def __init__(self,scenario,initial):
        self.layout=initial.get('task_layout') or task_layout()
        self.scenario=scenario; self.goal=tuple(self.layout['goal_xy']) if scenario!='free' else None; self.initial=list(initial['object_observation']['position'])
        self.tolerance=PRECISION_TOLERANCE if scenario=='precision' else NOMINAL_TOLERANCE
        self.last_time=float(initial['sim_time']); self.contact_since=None; self.settled_since=None
        self.grasped=False; self.lifted=False; self.transferred=False; self.success=False; self.max_lift=0.; self.distance=0.; self.samples=0
        self.events=[]; self.ever_armed=False; self.invalid=False

    def update(self,s):
        t=float(s['sim_time']); dt=t-self.last_time; self.last_time=t
        if dt < -1e-6:
            self.invalid=True; self.success=False; return 'Simulation reset'
        if s['mode'] in ('ESTOP','FAULT'):
            self.invalid=True; self.success=False; return s['mode']+': '+str(s.get('reason',''))
        if s['mode']!='ARMED':
            self.contact_since=self.settled_since=None
            if self.ever_armed and not self.success: return 'Disarmed before completion'
            return None
        self.ever_armed=True
        if dt<=0: return None
        o=s['object_observation']; p=o['position']; self.samples+=1
        lift=p[2]-self.initial[2]; self.max_lift=max(self.max_lift,lift)
        self.distance=math.hypot(p[0]-self.initial[0],p[1]-self.initial[1])
        if dt>.15: self.contact_since=self.settled_since=None
        both=o['left_contact'] and o['right_contact']
        if both:
            if self.contact_since is None: self.contact_since=t
            if not self.grasped and t-self.contact_since>=.10:
                self.grasped=True; self.events.append({'kind':'grasp','sim_time':t})
            if self.grasped and t-self.contact_since>=.10 and lift>=.05 and not o['floor_contact'] and not o.get('support_contact',False) and not o.get('pickup_contact',False) and not self.lifted:
                self.lifted=True; self.events.append({'kind':'lift','sim_time':t})
            if self.lifted and lift>=.03 and self.distance>=MIN_TRANSFER and not self.transferred:
                self.transferred=True; self.events.append({'kind':'transfer','sim_time':t})
        else: self.contact_since=None
        if self.goal is not None and self.transferred and not o['left_contact'] and not o['right_contact'] and o.get('support_contact',False) and abs(p[2]-(self.layout['surface_z']+.02))<=.012 and o['linear_speed']<.025 and o['angular_speed']<.25 and math.hypot(p[0]-self.goal[0],p[1]-self.goal[1])<=self.tolerance:
            if self.settled_since is None: self.settled_since=t
            if t-self.settled_since>=.4 and not self.success:
                self.success=True; self.events.append({'kind':'placed','sim_time':t}); return 'Physical placement verified'
        else: self.settled_since=None
        return None

    def summary(self):
        return {'grasped':self.grasped,'lifted':self.lifted,'transferred':self.transferred,'success':self.success and not self.invalid,
                'max_lift_m':round(self.max_lift,4),'displacement_m':round(self.distance,4),'physics_samples':self.samples,
                'layout_id':self.layout['id'],'surface_z':self.layout['surface_z'],'goal_xy':self.goal,'tolerance_m':self.tolerance,'min_transfer_m':MIN_TRANSFER,'events':self.events.copy(),'ever_armed':self.ever_armed}


class ExperimentStore:
    def __init__(self, root):
        self.root=Path(root); self.root.mkdir(parents=True,exist_ok=True)
        self.files=self.root/'experiments'; self.files.mkdir(exist_ok=True)
        self.db=self.root/'kinetiq.db'; self.lock=threading.RLock(); self.active=None; self.closing=False
        with self.connect() as db:
            db.execute('''CREATE TABLE IF NOT EXISTS phase8_experiments (
                id TEXT PRIMARY KEY, scenario TEXT NOT NULL, started REAL NOT NULL, ended REAL,
                status TEXT NOT NULL, reason TEXT NOT NULL, frames INTEGER NOT NULL DEFAULT 0,
                summary TEXT NOT NULL DEFAULT '{}')''')
            db.execute("UPDATE phase8_experiments SET status='interrupted', reason='Service stopped before finalization', ended=? WHERE status='recording'",(time.time(),))

    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.db,timeout=5); db.row_factory=sqlite3.Row
        try:
            with db: yield db
        finally: db.close()

    @staticmethod
    def sample(worker,token):
        # All snapshot state is produced by MuJoCo; verify the authenticated owner under its lock.
        with worker.lock:
            if not worker.safety or worker.safety.owner!=token: return None
            return worker.get()

    def start(self,worker,token,scenario):
        if scenario not in SCENARIOS: raise ValueError('Unknown scenario')
        with self.lock:
            if self.closing or self.active: raise ValueError('Recording already active or service closing')
            initial=self.sample(worker,token)
            if not initial or initial.get('mode')!='READY' or initial.get('reset_pending') or not initial.get('object_observation') or initial.get('state_age_ms',1000)>150:
                raise ValueError('Fresh READY robot and control session required')
            if scenario!='free' and (initial.get('sim_time',1)>.001 or math.dist(initial['object_observation']['position'],(initial.get('task_layout') or task_layout())['cube_start'])>.005):
                raise ValueError('Reset simulation before each physical trial')
            ident=uuid.uuid4().hex; directory=self.files/ident; directory.mkdir()
            trial=Trial(scenario,initial); stop=threading.Event()
            with self.connect() as db: db.execute('INSERT INTO phase8_experiments(id,scenario,started,status,reason,summary) VALUES(?,?,?,?,?,?)',(ident,scenario,time.time(),'recording','Recording',json.dumps(trial.summary())))
            active={'id':ident,'token':token,'stop':stop,'trial':trial,'frames':0,'thread':None,'started':time.monotonic(),'reason':'Stopped by user'}
            self.active=active
            active['thread']=threading.Thread(target=self._run,args=(worker,active,initial),name='kinetiq-recording',daemon=True); active['thread'].start()
            return ident

    def _run(self,worker,a,initial):
        status='complete'; reason='Time limit reached'; count=0; trial=a['trial']; path=self.files/a['id']/'samples.jsonl.gz'; began=a['started']; next_at=began
        try:
            with gzip.open(path.with_suffix('.tmp'),'wt',encoding='utf-8',compresslevel=3) as out:
                while count<MAX_FRAMES and time.monotonic()-began<=MAX_SECONDS:
                    snap=initial if count==0 else self.sample(worker,a['token'])
                    if snap is None: status='interrupted'; reason='Control session lost'; break
                    if snap.get('state_age_ms',1000)>150 or not snap.get('object_observation'):
                        status='interrupted'; reason='Physics snapshot unavailable or stale'; break
                    frame={k:snap[k] for k in FIELDS if k in snap}; frame['elapsed_s']=round(time.monotonic()-began,4)
                    # Store only the current bounded event snapshot, not cumulative raw camera data.
                    out.write(json.dumps(frame,allow_nan=False,separators=(',',':'))+'\n'); count+=1
                    outcome=trial.update(snap)
                    with self.lock: a['frames']=count; a['summary']=trial.summary()
                    if outcome:
                        reason=outcome
                        if trial.invalid: status='interrupted'
                        break
                    next_at+=PERIOD
                    if next_at<time.monotonic(): next_at=time.monotonic()+PERIOD
                    if a['stop'].wait(max(0,next_at-time.monotonic())):
                        reason=a['reason']
                        if reason=='Service shutdown': status='interrupted'
                        break
            path.with_suffix('.tmp').replace(path)
        except Exception as exc:
            status='error'; reason=f'Recording failed: {type(exc).__name__}'
        finally:
            summary=trial.summary(); summary['duration_s']=round(time.monotonic()-began,3)
            try:
                with self.connect() as db: db.execute('UPDATE phase8_experiments SET ended=?,status=?,reason=?,frames=?,summary=? WHERE id=?',(time.time(),status,reason,count,json.dumps(summary),a['id']))
            finally:
                with self.lock:
                    if self.active is a: self.active=None

    def stop(self,token):
        with self.lock:
            a=self.active
            if not a or a['token']!=token: raise ValueError('No owned recording')
            a['stop'].set(); return a['id']

    def close(self):
        with self.lock:
            self.closing=True; a=self.active
            if a: a['reason']='Service shutdown'; a['stop'].set()
        if a: a['thread'].join(5)

    def status(self):
        with self.lock:
            a=self.active
            return None if a is None else {'id':a['id'],'frames':a['frames'],'summary':a.get('summary',a['trial'].summary()),'scenario':a['trial'].scenario}

    def list(self,layout=None):
        with self.connect() as db: rows=db.execute('SELECT * FROM phase8_experiments ORDER BY started DESC LIMIT 100').fetchall()
        result=[{**self.row(r),'has_recording':(self.files/r['id']/'samples.jsonl.gz').is_file() and r['status']!='recording'} for r in rows]
        # Report all armed nominal attempts, not just favorable ones or latest 100.
        with self.connect() as db: trials=db.execute("SELECT status,summary FROM phase8_experiments WHERE scenario='pick_place' AND status!='recording'").fetchall()
        def aggregate(items):
            attempted=sum(bool(s.get('ever_armed')) or r['status'] in ('interrupted','error') for r,s in items)
            success=sum(r['status']=='complete' and s.get('success',False) for r,s in items)
            return {'attempts':attempted,'successes':success,'rate':success/attempted if attempted else None}
        items=[(r,json.loads(r['summary'])) for r in trials]
        current=aggregate([(r,s) for r,s in items if s.get('layout_id')==LAYOUT_ID])
        previous=aggregate([(r,s) for r,s in items if s.get('layout_id')!=LAYOUT_ID])
        return {'experiments':result,'layout':layout or task_layout(),'nominal':current,'previous_nominal':previous}

    @staticmethod
    def row(row):
        result=dict(row); result['summary']=json.loads(result['summary']); return result

    def recording(self,ident):
        if len(ident)!=32 or any(c not in '0123456789abcdef' for c in ident): raise FileNotFoundError
        with self.connect() as db: row=db.execute('SELECT * FROM phase8_experiments WHERE id=?',(ident,)).fetchone()
        path=self.files/ident/'samples.jsonl.gz'
        if not row or row['status']=='recording' or not path.is_file(): raise FileNotFoundError
        return self.row(row),path
