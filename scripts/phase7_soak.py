"""Standalone live-model soak; stop the web/backend first. No camera or browser.
Writes diagnostic evidence even on failure. Does not certify real-time or memory safety.
"""
import argparse
import json
import math
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'services/backend'))
from app.robot_runtime import SimulationWorker


def main():
    import psutil
    parser=argparse.ArgumentParser(); parser.add_argument('--seconds',type=int,default=120)
    args=parser.parse_args()
    if not 10<=args.seconds<=3600: parser.error('Use 10..3600 seconds')
    process=psutil.Process(); w=SimulationWorker(); session='phase7-soak-local'; claimed=False
    report={'duration_requested_s':args.seconds,'scope':'standalone MuJoCo nominal tiny joint motion; no webcam/browser','samples':[],'passed':False}
    try:
        if not w.ready.wait(15): raise RuntimeError('Model loading timeout')
        initial=w.get()
        if initial['mode']!='READY': raise RuntimeError(str(initial.get('reason')))
        if not w.claim(session): raise RuntimeError('Could not claim runtime')
        claimed=True
        def command(action,**payload):
            ok,reason=w.command(session,action,{'snapshot_ms':w.get()['snapshot_ms'],**payload})
            if not ok: raise RuntimeError(f'{action}: {reason}')
        command('arm'); home=initial['home']; start=time.perf_counter(); next_sample=0.; next_target=0.
        while time.perf_counter()-start<args.seconds:
            elapsed=time.perf_counter()-start
            command('poll'); state=w.get()
            if state['mode']!='ARMED': raise RuntimeError(state.get('last_stop_reason') or state['reason'])
            if elapsed>=next_target:
                joints=list(home); joints[0]=max(state['low'][0],min(state['high'][0],home[0]+.015*math.sin(elapsed*2)))
                command('target',joints=joints); next_target=elapsed+.5
            if elapsed>=next_sample:
                monitor=state.get('runtime',{})
                report['samples'].append({'elapsed_s':round(elapsed,3),'rss_mb':process.memory_info().rss/1048576,'threads':process.num_threads(),'steps':state.get('steps'),'overruns':state.get('overruns'),'skipped':state.get('skipped'),'physics_steps_last_second':monitor.get('physics_steps_last_second'),'step_ms':monitor.get('step_ms'),'lateness_ms':monitor.get('lateness_ms')})
                next_sample=elapsed+1.
            time.sleep(.04)
        command('disarm'); report['passed']=True
    except Exception as exc:
        report['error']=str(exc)
    finally:
        if claimed: w.release(session)
        report['final_state']={k:v for k,v in w.get().items() if k in ('mode','reason','last_stop_reason','runtime','steps','overruns','skipped')}
        w.close(); report['worker_stopped']=not w.thread.is_alive()
        if not report['worker_stopped']: report['passed']=False
        out=ROOT/'reports'/'phase7'; out.mkdir(parents=True,exist_ok=True)
        path=out/('soak-'+time.strftime('%Y%m%d-%H%M%S')+'.json'); path.write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf-8')
        print(f'Evidence: {path}'); print('PASS' if report['passed'] else 'FAIL: '+report.get('error','worker shutdown'))
    return 0 if report['passed'] else 1

if __name__=='__main__': raise SystemExit(main())
