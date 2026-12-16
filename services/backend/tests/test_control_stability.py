from app.robot_runtime import Safety, LEASE_MS

def test_drag_renews_lease_for_five_simulated_minutes():
    s=Safety([-2]*6,[2]*6,[.6]*6)
    assert s.claim('a',0)
    assert s.command('a','arm',{'snapshot_ms':0},0)[0]
    for now in range(20,300001,20):
        assert s.command('a','target',{'snapshot_ms':now,'joints':[.2]*6},now)[0]
    assert s.mode=='ARMED' and s.owner=='a'
    s.expire(300001+LEASE_MS)
    assert s.mode=='READY' and s.owner is None
    assert not s.command('a','target',{'snapshot_ms':301000,'joints':[.1]*6},301000)[0]

def test_foreign_traffic_cannot_renew_lease():
    s=Safety([-2]*6,[2]*6,[.6]*6)
    assert s.claim('a',0)
    assert not s.command('b','poll',{},500)[0]
    s.expire(LEASE_MS+1)
    assert s.owner is None

def test_estop_clears_latest_target():
    s=Safety([-2]*6,[2]*6,[.6]*6)
    assert s.claim('a',0)
    assert s.command('a','arm',{'snapshot_ms':0},0)[0]
    assert s.command('a','target',{'snapshot_ms':20,'joints':[.2]*6},20)[0]
    assert s.command('a','estop',{},21)[0]
    assert s.target is None and s.mode=='ESTOP'
