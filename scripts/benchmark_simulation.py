from __future__ import annotations

import argparse
import json
import math
import multiprocessing as mp
import os
import statistics
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from queue import Queue, Empty, Full
import platform
from typing import Any

import mujoco
import psutil

DT_NS = 4_000_000  # 250 Hz
MAX_CATCH_UP = 2


def _load_model(scene_path: str, contact_fixture: bool):
    scene = Path(scene_path).resolve()
    if contact_fixture == "phase8_final":
        from app.robotics import build_model
        return build_model(scene.parent), None
    if not contact_fixture:
        return mujoco.MjModel.from_xml_path(str(scene)), None

    base_model = mujoco.MjModel.from_xml_path(str(scene))
    base_data = mujoco.MjData(base_model)
    if base_model.nkey:
        mujoco.mj_resetDataKeyframe(base_model, base_data, 0)
    mujoco.mj_forward(base_model, base_data)

    wrist3_id = mujoco.mj_name2id(base_model, mujoco.mjtObj.mjOBJ_BODY, "wrist_3_link")
    if wrist3_id < 0:
        raise RuntimeError("wrist_3_link not found in UR5e model")

    candidate_geom = None
    for geom_id in range(base_model.ngeom):
        if int(base_model.geom_bodyid[geom_id]) == wrist3_id and int(base_model.geom_group[geom_id]) == 3:
            candidate_geom = geom_id
            break
    if candidate_geom is None:
        raise RuntimeError("No wrist_3_link collision geometry found for contact fixture")

    pos = [float(x) for x in base_data.geom_xpos[candidate_geom]]
    tree = ET.parse(scene)
    root = tree.getroot()
    worldbody = root.find("worldbody")
    if worldbody is None:
        raise RuntimeError("scene.xml has no worldbody")

    fixture = ET.SubElement(
        worldbody,
        "body",
        {"name": "kinetiq_benchmark_fixture", "pos": " ".join(f"{x:.9f}" for x in pos)},
    )
    ET.SubElement(
        fixture,
        "geom",
        {
            "name": "kinetiq_contact_proxy",
            "type": "sphere",
            "size": "0.035",
            "rgba": "0.7 0.2 0.2 0.25",
            "friction": "1.2 0.01 0.001",
            "contype": "1",
            "conaffinity": "1",
        },
    )

    fd, temp_name = tempfile.mkstemp(prefix="kinetiq_bench_", suffix=".xml", dir=scene.parent)
    os.close(fd)
    tmp = Path(temp_name)
    tree.write(tmp, encoding="utf-8", xml_declaration=True)
    try:
        model = mujoco.MjModel.from_xml_path(str(tmp))
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    return model, tmp


CLOCK = time.perf_counter_ns

def stats(values):
    ordered = sorted(values)
    return {key: ordered[max(0, math.ceil(len(ordered)*p)-1)]/1e6 if ordered else None
            for key,p in (("p50",.5),("p95",.95),("p99",.99),("max",1))}

def clock_probe():
    samples = [CLOCK() for _ in range(10000)]
    deltas = [b-a for a,b in zip(samples,samples[1:]) if b>a]
    info = time.get_clock_info("perf_counter")
    return {"implementation":info.implementation,"nominal_resolution_ns":info.resolution*1e9,
            "min_positive_delta_ns":min(deltas) if deltas else None}

def wait_until(deadline):
    # Sleep for the coarse portion; spin only for the final 300 us.
    while True:
        remaining = deadline-CLOCK()
        if remaining <= 0: return
        if remaining > 300_000: time.sleep((remaining-300_000)/1e9)

def _run_loop(scene, duration, contact, commands, states):
    model, generated = _load_model(scene, contact)
    try:
        model.opt.timestep = DT_NS/1e9
        assert abs(model.opt.timestep-.004)<1e-12
        data = mujoco.MjData(model)
        if model.nkey: mujoco.mj_resetDataKeyframe(model,data,0)
        mujoco.mj_forward(model,data)
        proxy = mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_GEOM,"task_cube" if contact == "phase8_final" else "kinetiq_contact_proxy")
        home = data.ctrl.copy()
        # warm up without advancing the measured initial state
        for _ in range(100): mujoco.mj_step(model,data)
        mujoco.mj_resetData(model,data)
        if model.nkey: mujoco.mj_resetDataKeyframe(model,data,0)
        mujoco.mj_forward(model,data)
        proc=psutil.Process(); proc.cpu_percent(None)
        step_times=[]; late=[]; intervals=[]; contacts=0; proxy_steps=0
        overrun=skipped=late_starts=streak=worst_streak=0
        previous=None; last_command=None; last_command_id=-1; dropped_states=0
        start=CLOCK(); deadline=start; end=start+int(duration*1e9); index=0
        while deadline<end and CLOCK()<end:
            wait_until(deadline)
            begin=CLOCK()
            if begin>=end: break
            late.append(max(0,begin-deadline)); late_starts+=begin-deadline>0
            if previous is not None: intervals.append(begin-previous)
            previous=begin
            # Representative target and snapshot transport, not a production controller.
            while True:
                try: last_command=commands.get_nowait()
                except Empty: break
            if last_command is not None:
                cid, sent, target = last_command
                data.ctrl[:]=home
                data.ctrl[5]=max(model.actuator_ctrlrange[5,0], min(model.actuator_ctrlrange[5,1],home[5]+target))
            t=CLOCK(); mujoco.mj_step(model,data); finish=CLOCK()
            step_times.append(finish-t)
            if data.ncon: contacts+=1
            if proxy>=0 and any(proxy in (int(c.geom1),int(c.geom2)) for c in data.contact[:data.ncon]): proxy_steps+=1
            if last_command is not None and cid!=last_command_id:
                snapshot=(cid,sent,CLOCK(),data.qpos.tolist(),data.qvel.tolist())
                try: states.put_nowait(snapshot); last_command_id=cid
                except Full: dropped_states+=1
            finish=CLOCK(); missed=finish>deadline+DT_NS
            overrun+=missed; streak=streak+1 if missed else 0; worst_streak=max(streak,worst_streak)
            deadline+=DT_NS
            # At most two immediately overdue slots retained; discard older wall deadlines.
            overdue=max(0,(finish-deadline)//DT_NS+1)
            if overdue>MAX_CATCH_UP:
                skip=overdue-MAX_CATCH_UP; skipped+=skip; deadline+=skip*DT_NS
            index+=1
        elapsed=(CLOCK()-start)/1e9
        return {"steps":index,"achieved_hz":index/elapsed,"elapsed_s":elapsed,
                "physics_timestep_s":float(model.opt.timestep),"simulated_seconds":float(data.time),
                "step_ms":stats(step_times),"lateness_ms":stats(late),"interval_ms":stats(intervals),
                "late_starts":late_starts,"deadline_overruns":overrun,"skipped_deadlines":skipped,
                "max_consecutive_overruns":worst_streak,"any_contact_steps":contacts,
                "proxy_contact_steps":proxy_steps,"proxy_contact_fraction":proxy_steps/max(index,1),
                "dropped_state_messages":dropped_states,"worker_cpu_percent":proc.cpu_percent(None),
                "worker_rss_mb":proc.memory_info().rss/2**20,"clock":clock_probe()}
    finally:
        if generated: generated.unlink(missing_ok=True)

def worker(scene,duration,contact,commands,states,results,ready):
    try:
        ready.set()
        results.put({"ok":True,"result":_run_loop(scene,duration,contact,commands,states)})
    except Exception as exc: results.put({"ok":False,"error":repr(exc)})

def run(mode,scene,duration,contact):
    ctx=mp.get_context("spawn")
    q=ctx.Queue if mode=="process" else Queue
    commands=q(2); states=q(32); results=q(1)
    ready=ctx.Event() if mode=="process" else threading.Event()
    args=(scene,duration,contact,commands,states,results,ready)
    w=ctx.Process(target=worker,args=args) if mode=="process" else threading.Thread(target=worker,args=args,daemon=True)
    w.start(); samples=[]; sent=0; dropped=0; received=0
    try:
        if not ready.wait(30): raise RuntimeError("Worker startup timeout")
        deadline=CLOCK(); timeout=deadline+int((duration+90)*1e9)
        while CLOCK()<timeout:
            now=CLOCK()
            if now>=deadline:
                try: commands.put_nowait((sent,now,.01*math.sin(sent*.025))); sent+=1
                except Full: dropped+=1
                deadline=now+10_000_000
            while True:
                try: cid,t0,t1,pos,vel=states.get_nowait()
                except Empty: break
                received+=1
                # Exclude initial startup and warmup messages.
                if received>20: samples.append(CLOCK()-t0)
            try: result=results.get_nowait(); break
            except Empty: pass
            if not w.is_alive():
                try: result=results.get(timeout=2); break
                except Empty: raise RuntimeError("Worker exited without result")
            time.sleep(.0005)
        else: raise RuntimeError("Benchmark timed out")
        if not result["ok"]: raise RuntimeError(result["error"])
        r=result["result"]; r.update(command_state_rtt_ms=stats(samples),transport_samples=len(samples),commands_sent=sent,command_queue_full=dropped)
        return r
    finally:
        w.join(timeout=5)
        if mode=="process":
            if w.is_alive(): w.terminate(); w.join()
            for queue in (commands,states,results): queue.cancel_join_thread(); queue.close()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--scene",required=True,type=Path)
    parser.add_argument("--duration",type=float,default=12)
    parser.add_argument("--runs",type=int,default=3)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--no-contact-fixture",action="store_true")
    args=parser.parse_args()
    if args.duration<3 or args.runs<1: parser.error("duration >=3 and runs >=1 required")
    probe=clock_probe()
    if not probe["min_positive_delta_ns"] or probe["min_positive_delta_ns"]>100_000: raise RuntimeError(f"Performance clock too coarse: {probe}")
    report={"schema_version":2,"clock":probe,"python":os.sys.version,"mujoco":mujoco.__version__,"platform":platform.platform(),"fixed_timestep_ms":4,"runs":{"thread":[],"process":[]}}
    for i in range(args.runs):
        for mode in (["thread","process"] if i%2==0 else ["process","thread"]):
            r=run(mode,str(args.scene.resolve()),args.duration,not args.no_contact_fixture)
            report["runs"][mode].append(r)
            print(mode,i+1,round(r["achieved_hz"],2),"Hz; p99 lateness",r["lateness_ms"]["p99"],"ms; proxy fraction",round(r["proxy_contact_fraction"],3),flush=True)
    report["summary"]={mode:{"mean_hz":statistics.mean(r["achieved_hz"] for r in runs),"worst_p99_lateness_ms":max(r["lateness_ms"]["p99"] for r in runs),"min_proxy_contact_fraction":min(r["proxy_contact_fraction"] for r in runs),"overruns":sum(r["deadline_overruns"] for r in runs),"transport_samples":sum(r["transport_samples"] for r in runs)} for mode,runs in report["runs"].items()}
    args.output.parent.mkdir(parents=True,exist_ok=True); args.output.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report["summary"],indent=2))
    print("Saved",args.output)

if __name__=="__main__":
    mp.freeze_support(); main()
