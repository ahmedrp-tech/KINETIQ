"""Order-balanced thread/process benchmark with the *actual* gripper/cube model.
Standalone loop/IPC comparison, not a full webcam or grasp benchmark.
"""
import argparse
import hashlib
import json
import multiprocessing as mp
from pathlib import Path
import statistics
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'services/backend'))
from benchmark_simulation import run, clock_probe


def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--seconds',type=int,default=12);parser.add_argument('--runs',type=int,default=3);args=parser.parse_args()
    if not 3<=args.seconds<=120 or not 2<=args.runs<=10: parser.error('seconds 3..120; runs 2..10')
    directory=ROOT/'vendor/mujoco_menagerie/universal_robots_ur5e'
    pin=json.loads((ROOT/'vendor/menagerie.lock.json').read_text(encoding='utf-8-sig'))
    actual=subprocess.check_output(['git','-C',str(directory.parent),'rev-parse','HEAD'],text=True).strip()
    if actual!=pin['commit']: raise RuntimeError('Menagerie commit mismatch')
    for filename,digest in pin['model_files_sha256'].items():
        if hashlib.sha256((directory/filename).read_bytes()).hexdigest()!=digest: raise RuntimeError('Model hash mismatch: '+filename)
    report={'scope':'standalone 250 Hz model stepping with physical gripper and floor-supported cube; synthetic joint commands and IPC; no webcam, planner, recorder, or grasp validation','model_commit':actual,'clock':clock_probe(),'runs':{'thread':[],'process':[]},'passed':False}
    try:
        for i in range(args.runs):
            for mode in (('thread','process') if i%2==0 else ('process','thread')):
                result=run(mode,str(directory/'scene.xml'),args.seconds,'phase8_final')
                result['task_cube_contact_fraction']=result.pop('proxy_contact_fraction');result['task_cube_contact_steps']=result.pop('proxy_contact_steps')
                report['runs'][mode].append(result)
                print(mode,i+1,round(result['achieved_hz'],2),'Hz; cube contact fraction',round(result['task_cube_contact_fraction'],3),flush=True)
        report['summary']={mode:{'mean_hz':statistics.mean(r['achieved_hz'] for r in runs),'worst_p99_lateness_ms':max(r['lateness_ms']['p99'] for r in runs),'min_cube_contact_fraction':min(r['task_cube_contact_fraction'] for r in runs),'overruns':sum(r['deadline_overruns'] for r in runs),'skipped':sum(r['skipped_deadlines'] for r in runs)} for mode,runs in report['runs'].items()}
        report['passed']=all(r['task_cube_contact_fraction']>=.9 and r['transport_samples']>0 and abs(r['physics_timestep_s']-.004)<1e-9 for runs in report['runs'].values() for r in runs)
        report['note']='PASS means benchmark fixture and samples valid, not that either runtime meets production timing targets. Inspect both modes before revisiting the existing thread choice.'
    except Exception as exc: report['error']=str(exc)
    finally:
        output=ROOT/'reports/phase8';output.mkdir(parents=True,exist_ok=True);path=output/('thread-process-'+time.strftime('%Y%m%d-%H%M%S')+'.json');path.write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf-8');print('Evidence:',path)
    return 0 if report['passed'] else 1

if __name__=='__main__': mp.freeze_support(); raise SystemExit(main())
