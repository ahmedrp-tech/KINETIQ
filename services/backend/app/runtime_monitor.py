"""Bounded runtime monitoring; only the physics/command lock owns these counters."""
from collections import deque, Counter
import math
import time

class RuntimeMonitor:
    def __init__(self, capacity=512):
        self.capacity=capacity
        self.samples={k:deque(maxlen=capacity) for k in ('step_ms','lateness_ms','ik_ms','queue_ms')}
        self.events=deque(maxlen=64)
        self.counts=Counter()
        self.cached={}
        self.last_summary=-math.inf
        self.last_step_at=None
        self.step_times=deque(maxlen=capacity)

    def observe(self, key, value):
        if math.isfinite(value) and value>=0: self.samples[key].append(float(value))

    def count(self, key): self.counts[key]+=1

    def event(self, kind, reason, **details):
        self.events.append({'kind':kind,'reason':str(reason)[:300],'utc':time.time(),**details})
        self.count(kind)

    def step(self, at_ms, duration_ms, lateness_ms):
        self.observe('step_ms',duration_ms); self.observe('lateness_ms',lateness_ms)
        self.step_times.append(at_ms); self.last_step_at=at_ms

    def summary(self, now_ms):
        if now_ms-self.last_summary>=1000:
            def stats(values):
                if not values:return None
                a=sorted(values)
                return {'n':len(a),'p50':a[math.ceil(.5*len(a))-1],'p95':a[math.ceil(.95*len(a))-1],'p99':a[math.ceil(.99*len(a))-1],'max':a[-1]}
            recent=[v for v in self.step_times if now_ms-v<=1000]
            self.cached={**{k:stats(v) for k,v in self.samples.items()},'physics_steps_last_second':len(recent)}
            self.last_summary=now_ms
        return {**self.cached,'counts':dict(self.counts),'events':list(self.events)}


def frame_age_valid(value, limit_ms=120):
    return type(value) in (int,float) and 0<=value<=limit_ms and math.isfinite(value)
