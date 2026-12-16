"""Simulation-only discrete joint planner. Never used per webcam frame."""
from __future__ import annotations
import math
import time
import numpy as np


def plan_joint_path(start, goal, low, high, valid, *, budget_ms=250, seed=6, resolution=.025, max_nodes=1000):
    """Direct edge first, then bounded bidirectional RRT-Connect. Sampled checks,
    not continuous collision certification. `valid` owns its scratch state.
    """
    start,goal,low,high=map(lambda x:np.asarray(x,dtype=float),(start,goal,low,high))
    if any(x.shape!=start.shape or not np.isfinite(x).all() for x in (start,goal,low,high)) or start.ndim!=1 or np.any(low>high):
        return None,'Invalid joint bounds'
    if not math.isfinite(budget_ms) or budget_ms<=0 or resolution<=0: return None,'Invalid planning settings'
    deadline=time.perf_counter()+budget_ms/1000
    def point(x):
        return time.perf_counter()<deadline and np.all(x>=low) and np.all(x<=high) and valid(x)
    def edge(a,b):
        n=max(1,math.ceil(float(np.max(np.abs(b-a)))/resolution))
        return all(point(a+(b-a)*(i/n)) for i in range(n+1))
    if not point(start) or not point(goal): return None,'Start or goal invalid / collision'
    if edge(start,goal): return [start.tolist(),goal.tolist()],'Direct path validated'
    rng=np.random.default_rng(seed)
    trees=[([start],[-1]),([goal],[-1])]
    def extend(tree,target):
        nodes,parents=tree
        i=int(np.argmin([np.linalg.norm(x-target) for x in nodes]))
        delta=target-nodes[i]; distance=float(np.linalg.norm(delta))
        if distance<1e-9: return i,True
        p=nodes[i]+delta*min(1.,.2/distance)
        if not edge(nodes[i],p): return None,False
        nodes.append(p); parents.append(i)
        return len(nodes)-1,distance<=.2
    def trace(tree,i):
        nodes,parents=tree; out=[]
        while i>=0: out.append(nodes[i]); i=parents[i]
        return out[::-1]
    side=0
    while time.perf_counter()<deadline and sum(len(t[0]) for t in trees)<max_nodes:
        a,b=trees[side],trees[1-side]
        target=b[0][0] if rng.random()<.15 else rng.uniform(low,high)
        i,_=extend(a,target)
        if i is not None:
            while time.perf_counter()<deadline and sum(len(t[0]) for t in trees)<max_nodes:
                j,joined=extend(b,a[0][i])
                if j is None: break
                if joined:
                    left,right=trace(a,i),trace(b,j)
                    if side: left,right=right,left
                    path=left+right[-2::-1]
                    # Deterministic shortcut and final revalidation, within same budget.
                    k=0
                    while k+2<len(path) and time.perf_counter()<deadline:
                        if edge(path[k],path[k+2]): del path[k+1]
                        else: k+=1
                    if all(edge(x,y) for x,y in zip(path,path[1:])):
                        return [x.tolist() for x in path],'RRT-Connect path validated'
                    return None,'Path revalidation failed or budget expired'
        side=1-side
    return None,'No collision-free path within planning budget'


class JointTrajectory:
    """Stop at each waypoint using a quintic time law; bounded setpoint v/a.
    Actual dynamics are separately supervised by the physics runtime.
    """
    def __init__(self,path,velocity,acceleration):
        self.path=np.asarray(path,dtype=float); v=np.asarray(velocity); a=np.asarray(acceleration)
        if self.path.ndim!=2 or len(self.path)<2 or v.shape!=self.path.shape[1:] or a.shape!=v.shape or not all(np.isfinite(x).all() for x in (self.path,v,a)) or np.any(v<=0) or np.any(a<=0): raise ValueError('Invalid trajectory')
        d=np.abs(np.diff(self.path,axis=0))
        self.durations=np.maximum(.05,np.maximum(np.max(1.875*d/v,axis=1),np.max(np.sqrt((10/math.sqrt(3))*d/a),axis=1)))
        self.ends=np.cumsum(self.durations); self.duration=float(self.ends[-1])
    def sample(self,t):
        if t>=self.duration: return tuple(self.path[-1]),True
        i=int(np.searchsorted(self.ends,max(0,t),side='right'))
        u=max(0.,min(1.,(t-(self.ends[i-1] if i else 0))/self.durations[i])); s=u**3*(10+u*(-15+6*u))
        return tuple(self.path[i]+s*(self.path[i+1]-self.path[i])),False


def cartesian_waypoints(start, goal, spacing=.025):
    """Straight-line position samples (not exact continuous Cartesian interpolation)."""
    start,goal=np.asarray(start,dtype=float),np.asarray(goal,dtype=float)
    if start.shape!=(3,) or goal.shape!=(3,) or not np.isfinite(start).all() or not np.isfinite(goal).all() or not math.isfinite(spacing) or spacing<=0:
        raise ValueError('Invalid Cartesian endpoints')
    n=max(1,math.ceil(float(np.linalg.norm(goal-start))/spacing))
    if n>100: raise ValueError('Too many Cartesian waypoints')
    return [start+(goal-start)*(i/n) for i in range(1,n+1)]
