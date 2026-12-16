import time
import pytest
from app.robot_runtime import ROOT, SimulationWorker

@pytest.mark.skipif(not (ROOT/'vendor/menagerie.lock.json').exists(),reason='Pinned model not installed in this environment')
def test_real_ur5e_runtime():
    w=SimulationWorker()
    try:
        assert w.ready.wait(15)
        state=w.get(); assert state['mode']=='READY',state
        assert len(state['joints'])==6 and len(state['points'])==7
        assert w.claim('test'); assert w.command('test','arm',{'snapshot_ms':w.get()['snapshot_ms']})[0]
        dest=state['joints'].copy(); dest[0]+=.04
        assert w.command('test','target',{'snapshot_ms':w.get()['snapshot_ms'],'joints':dest})[0]
        for _ in range(8):
            time.sleep(.05); w.command('test','poll',{})
        final=w.get(); assert final['mode']=='ARMED',final
        assert final['steps']>0 and abs(final['joints'][0]-state['joints'][0])>.001
        assert w.command('test','estop',{})[0]; time.sleep(.05)
        stopped=w.get(); assert stopped['mode']=='ESTOP'; time.sleep(.05)
        assert w.get()['steps']==stopped['steps']
    finally: w.close()
