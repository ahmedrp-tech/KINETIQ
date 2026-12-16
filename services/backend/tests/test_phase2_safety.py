import pytest
from app.robot_runtime import Safety

@pytest.fixture
def s():
    state=Safety([-1]*6,[1]*6,[.6]*6); assert state.claim('a',1000); return state

def cmd(s,a,now=1010,**p): return s.command('a',a,{'snapshot_ms':now,**p},now)

def test_explicit_arm_and_latest_target(s):
    assert not cmd(s,'target',joints=[.5]*6)[0]
    assert cmd(s,'arm')[0]
    assert cmd(s,'target',1020,joints=[.5]*6)[0]
    assert cmd(s,'target',1040,joints=[-.5]*6)[0]
    assert s.advance([0]*6,.004)==pytest.approx([-.0012]*6)

def test_limits_nonfinite_and_rate(s):
    assert cmd(s,'arm')[0]
    for values in ([2]*6,[float('nan')]*6,[True]*6,[0]*5): assert not cmd(s,'target',1020,joints=values)[0]
    assert cmd(s,'target',1020,joints=[.2]*6)[0]
    assert not cmd(s,'target',1021,joints=[.1]*6)[0]

def test_estop_reset_separate_arm(s):
    assert cmd(s,'arm')[0]; assert cmd(s,'estop')[0]
    assert not cmd(s,'arm')[0]; assert not cmd(s,'target',joints=[.1]*6)[0]
    assert cmd(s,'reset')[0]; assert not cmd(s,'arm')[0]
    assert s.mode=='ESTOP'; s.finish_reset(True,''); assert cmd(s,'arm')[0]

def test_stale_and_disconnect(s):
    assert not s.command('a','arm',{'snapshot_ms':500},1010)[0]
    assert cmd(s,'arm')[0]; s.release('a'); assert s.mode=='READY'; assert s.claim('b',1020)
    assert not s.command('b','target',{'snapshot_ms':1020,'joints':[0]*6},1020)[0]

def test_watchdog_and_owner(s):
    assert not s.claim('b',1010); assert cmd(s,'arm')[0]; s.expire(2000); assert s.mode=='READY' and s.owner is None

def test_estop_survives_disconnect(s):
    assert cmd(s,'estop')[0]; s.release('a'); assert s.mode=='ESTOP'
