from app.robot_runtime import Safety, TRACKING_LEASE_MS

def setup():
    s=Safety([-2]*6,[2]*6,[.6]*6); assert s.claim('a',0); return s

def test_gesture_mode_excludes_manual_and_expires_despite_poll():
    s=setup(); assert s.command('a','arm',{'snapshot_ms':0,'control_mode':'gesture'},0)[0]
    assert not s.command('a','target',{'snapshot_ms':20,'joints':[.1]*6},20)[0]
    assert s.command('a','tracking',{'snapshot_ms':30},30)[0]
    assert s.command('a','gesture_move',{'snapshot_ms':50,'xyz':[.3,.1,.4]},50)[0]
    assert s.command('a','poll',{},30+TRACKING_LEASE_MS+1)[0]
    assert s.mode=='READY' and s.cartesian is None and s.target is None
    assert not s.command('a','gesture_move',{'snapshot_ms':400,'xyz':[.3,.1,.4]},400)[0]

def test_hold_clears_motion_and_grip_keeps_hold():
    s=setup(); assert s.command('a','arm',{'snapshot_ms':0,'control_mode':'gesture'},0)[0]
    assert s.command('a','gesture_move',{'snapshot_ms':20,'xyz':[.3,.1,.4]},20)[0]
    assert s.command('a','gesture_hold',{'snapshot_ms':21},21)[0]
    assert s.cartesian is None and s.target is None and s.hold_requested
    assert s.command('a','gesture_grip',{'snapshot_ms':40,'closure':1},40)[0]
    assert s.grip==1 and s.target is None

def test_manual_cannot_send_gesture():
    s=setup(); assert s.command('a','arm',{'snapshot_ms':0},0)[0]
    assert not s.command('a','gesture_move',{'snapshot_ms':20,'xyz':[.3,.1,.4]},20)[0]
    assert not s.command('a','tracking',{'snapshot_ms':30},30)[0]

def test_stale_tracking_does_not_renew():
    s=setup(); assert s.command('a','arm',{'snapshot_ms':0,'control_mode':'gesture'},0)[0]
    assert not s.command('a','tracking',{'snapshot_ms':-400},100)[0]
    s.expire(TRACKING_LEASE_MS+1); assert s.mode=='READY'
