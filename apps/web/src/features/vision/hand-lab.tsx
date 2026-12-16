"use client";
import {useEffect,useRef,useState} from 'react';
import type {HandLandmarker,HandLandmarkerResult} from '@mediapipe/tasks-vision';
import {Camera, Square, Activity, Download} from 'lucide-react';
import {benchmarkSample,summarizeBenchmark,type BenchmarkSample} from './benchmark';

const edges=[[0,1],[1,2],[2,3],[3,4],[0,5],[5,6],[6,7],[7,8],[5,9],[9,10],[10,11],[11,12],[9,13],[13,14],[14,15],[13,17],[0,17],[17,18],[18,19],[19,20]];
type Metrics={hands:number;fps:number;ms:number;label:string;score:number;age:number};
const blank:Metrics={hands:0,fps:0,ms:0,label:'—',score:0,age:0};
type Report=ReturnType<typeof summarizeBenchmark>&{engine:string;test:string;resolution:string;completed:boolean;recorded_at:string};
type Trial={start:number;rows:BenchmarkSample[];label:string|null;test:string;engine:string;width:number;height:number;timer:number};
const fmt=(v:number|null,d=2)=>v===null?'—':v.toFixed(d);

export function HandLab({onFrame,dualRequired=false,benchmark=false}:{onFrame?:(r:HandLandmarkerResult|null, capturedAt:number,aspect:number)=>void;dualRequired?:boolean;benchmark?:boolean}={}){
 const callback=useRef(onFrame);useEffect(()=>{callback.current=onFrame;},[onFrame]);
 const video=useRef<HTMLVideoElement>(null),canvas=useRef<HTMLCanvasElement>(null),stopRef=useRef<()=>void>(()=>{});
 const [status,setStatus]=useState('Camera off'),[running,setRunning]=useState(false),[metrics,setMetrics]=useState(blank),[mode,setMode]=useState('—'),[two,setTwo]=useState(false),[delegate,setDelegate]=useState<'AUTO'|'CPU'>('AUTO');
 const [quality,setQuality]=useState('640'),[test,setTest]=useState('wrist_rotation'),[recording,setRecording]=useState(false),[report,setReport]=useState<Report|null>(null);
 const trial=useRef<Trial|null>(null),engine=useRef('—');
 const finish=(completed:boolean)=>{
  const t=trial.current;if(!t)return;
  clearTimeout(t.timer);trial.current=null;
  setReport({...summarizeBenchmark(t.rows,Math.min(10000,performance.now()-t.start),t.width,t.height),test:t.test,engine:t.engine,resolution:t.width+'×'+t.height,completed,recorded_at:new Date().toISOString()});
  setRecording(false);
 };
 useEffect(()=>()=>{if(trial.current){clearTimeout(trial.current.timer);trial.current=null;}stopRef.current();},[]);
 function beginTrial(){
  const v=video.current;if(!running||!v||!v.videoWidth||engine.current==='—'||trial.current)return;
  setReport(null);setRecording(true);
  trial.current={start:performance.now(),rows:[],label:null,test,engine:engine.current,width:v.videoWidth,height:v.videoHeight,timer:window.setTimeout(()=>finish(true),10000)};
 }
 function exportReport(){
  if(!report)return;const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));
  const a=document.createElement('a');a.href=url;a.download='kinetiq-tracking-benchmark.json';a.click();window.setTimeout(()=>URL.revokeObjectURL(url),1000);
 }
 async function start(){
  stopRef.current();let active=true,stream:MediaStream|undefined,detector:HandLandmarker|undefined,worker:Worker|undefined,frame=0,busy=false,last=-1,lastAt=0,count=0,windowStart=performance.now(),timeout=0;
  const v=video.current!,c=canvas.current!;let workerReady=false,cancelInit:(()=>void)|undefined;
  const videoClock=typeof v.requestVideoFrameCallback==='function';
  const stop=()=>{
   if(!active)return;active=false;
   if(videoClock)v.cancelVideoFrameCallback(frame);else cancelAnimationFrame(frame);
   clearTimeout(timeout);cancelInit?.();cancelInit=undefined;worker?.terminate();
   try{detector?.close();}catch{/* release stream even if detector cleanup fails */}
   stream?.getTracks().forEach(t=>{t.onended=null;t.stop();});v.srcObject=null;
   c.getContext('2d')?.clearRect(0,0,c.width,c.height);
   if(stopRef.current===stop)stopRef.current=()=>{};
   if(trial.current)finish(false);
   engine.current='—';callback.current?.(null,performance.now(),1);
  };
  stopRef.current=stop;
  const fail=(reason:string)=>{if(!active)return;stop();setRunning(false);setMetrics(blank);setMode('—');setStatus(reason);};
  const render=(r:HandLandmarkerResult,ms:number)=>{
   if(!active)return;
   const now=performance.now(),aspect=v.videoWidth/Math.max(1,v.videoHeight);
   callback.current?.(r,lastAt,aspect);
   const t=trial.current;
   if(t&&lastAt>=t.start&&lastAt-t.start<=10000&&t.rows.length<900){
    if(!t.label&&r.landmarks.length===1&&(r.handedness[0]?.[0]?.score??0)>=.75)t.label=r.handedness[0][0].categoryName;
    const matches=r.landmarks.map((_,i)=>i).filter(i=>t.label&&r.handedness[i]?.[0]?.categoryName===t.label&&(r.handedness[i][0].score??0)>=.55);
    const i=matches.length===1?matches[0]:-1;
    t.rows.push(benchmarkSample(r.landmarks[i],r.worldLandmarks?.[i],aspect,lastAt,ms));
   }
   const ctx=c.getContext('2d');if(!ctx)return;
   if(c.width!==v.videoWidth)c.width=v.videoWidth;if(c.height!==v.videoHeight)c.height=v.videoHeight;
   ctx.clearRect(0,0,c.width,c.height);
   for(const hand of r.landmarks){
    ctx.strokeStyle='#b9a4ff';ctx.lineWidth=2.5;
    for(const [a,b] of edges){ctx.beginPath();ctx.moveTo(hand[a].x*c.width,hand[a].y*c.height);ctx.lineTo(hand[b].x*c.width,hand[b].y*c.height);ctx.stroke();}
    ctx.fillStyle='#6ee7b7';for(const pt of hand){ctx.beginPath();ctx.arc(pt.x*c.width,pt.y*c.height,3.5,0,Math.PI*2);ctx.fill();}
   }
   count++;const elapsed=now-windowStart;
   if(elapsed>=500){const cat=r.handedness[0]?.[0];setMetrics({hands:r.landmarks.length,fps:count*1000/elapsed,ms,label:cat?.categoryName??'—',score:cat?.score??0,age:now-lastAt});count=0;windowStart=now;}
   setStatus(r.landmarks.length?'Tracking':'No hand detected');
  };
  try{
   setRunning(true);setStatus('Requesting camera');setMetrics(blank);setMode('—');windowStart=performance.now();
   stream=await navigator.mediaDevices.getUserMedia({audio:false,video:{width:{ideal:Number(quality)},height:{ideal:quality==='640'?480:720},frameRate:{ideal:30,max:60},facingMode:'user'}});
   if(!active){stream.getTracks().forEach(t=>t.stop());return;}
   v.srcObject=stream;await v.play();if(!active)return;
   for(const t of stream.getVideoTracks())t.onended=()=>fail('Camera disconnected');
   setStatus('Loading local model');
   try{
    worker=new Worker(new URL('./hand.worker.ts',import.meta.url));
    const selected=await new Promise<string>((resolve,reject)=>{
     cancelInit=()=>reject(new Error('Camera stopped'));timeout=window.setTimeout(()=>reject(new Error('Worker startup timeout')),20000);
     worker!.onerror=()=>reject(new Error('Worker unavailable'));
     worker!.onmessage=e=>{if(e.data.type==='ready'){clearTimeout(timeout);resolve(e.data.delegate);}else if(e.data.type==='error')reject(new Error(e.data.message));};
     worker!.postMessage({type:'init',origin:location.origin,numHands:dualRequired||two?2:1,delegate});
    });
    cancelInit=undefined;if(!active)return;workerReady=true;
    engine.current='Worker / '+selected;setMode(engine.current);
    worker.onmessage=e=>{busy=false;clearTimeout(timeout);if(e.data.type==='result')render(e.data.result,e.data.ms);else fail('Inference failed. Restart camera using CPU mode.');};
    worker.onerror=()=>fail('Worker stopped. Restart camera using CPU mode.');
   }catch{
    cancelInit=undefined;clearTimeout(timeout);worker?.terminate();worker=undefined;if(!active)return;
    const {FilesetResolver,HandLandmarker}=await import('@mediapipe/tasks-vision');
    const files=await FilesetResolver.forVisionTasks('/vision/wasm');
    const d=await HandLandmarker.createFromOptions(files,{baseOptions:{modelAssetPath:'/vision/hand_landmarker.task',delegate:'CPU'},runningMode:'VIDEO',numHands:dualRequired||two?2:1,minHandDetectionConfidence:.6,minHandPresenceConfidence:.6,minTrackingConfidence:.6});
    if(!active){d.close();return;}detector=d;engine.current='Main thread / CPU fallback';setMode(engine.current);
   }
   windowStart=performance.now();
   const schedule=()=>{frame=videoClock?v.requestVideoFrameCallback(tick):requestAnimationFrame(tick);};
   // Exactly one frame in flight; drop new camera frames while inference is busy.
   // Callback time is an estimate of frame availability, not hardware exposure time.
   const tick=()=>{
    if(!active)return;schedule();const now=performance.now();
    if(busy||v.readyState<2||v.currentTime===last||(!workerReady&&now-lastAt<50))return;
    last=v.currentTime;lastAt=now;busy=true;
    if(workerReady){
     void createImageBitmap(v).then(bitmap=>{
      if(!active){bitmap.close();return;}
      timeout=window.setTimeout(()=>fail('Inference timeout. Restart camera in CPU mode.'),3000);
      try{worker!.postMessage({type:'frame',bitmap,timestamp:now},[bitmap]);}catch{bitmap.close();fail('Frame transfer failed');}
     }).catch(()=>fail('Frame capture failed'));
    }else{
     try{const begin=performance.now();render(detector!.detectForVideo(v,now),performance.now()-begin);}
     catch{fail('Inference failed');}finally{busy=false;}
    }
   };
   schedule();
  }catch(e){fail(e instanceof Error?e.message:'Camera startup failed');}
 }
 return <div className={benchmark?"vision-card benchmark-layout":"vision-card rounded-xl border border-white/10 bg-[#12111b] p-4"}><div className={benchmark?"camera-column space-y-4 rounded-xl border border-white/10 p-4":"space-y-3"}>
  <div className="flex flex-wrap items-center justify-between gap-3"><div><h2 className="text-base font-semibold">Hand tracking</h2><p className="text-xs text-white/50">On-device inference</p></div>
   <div className="flex gap-2"><button disabled={running} className="primary-button" onClick={()=>void start()}><Camera size={15}/> Start camera</button><button disabled={!running} className="outline-button" onClick={()=>{stopRef.current();setRunning(false);setMetrics(blank);setStatus('Camera off');setMode('—');}}><Square size={13}/> Stop</button></div>
  </div>
  <div className="flex flex-wrap items-center gap-3 text-xs">
   <label>Engine <select aria-label="Inference engine" disabled={running} value={delegate} onChange={e=>setDelegate(e.target.value as 'AUTO'|'CPU')}><option value="AUTO">Auto (GPU → CPU)</option><option value="CPU">CPU</option></select></label>
   <label>Resolution <select aria-label="Camera resolution" disabled={running} value={quality} onChange={e=>setQuality(e.target.value)}><option value="640">640 × 480</option><option value="1280">1280 × 720</option></select></label>
   {dualRequired?<span className="text-violet-200">Two-hand control</span>:<label className="flex items-center gap-2"><input type="checkbox" checked={two} disabled={running} onChange={e=>setTwo(e.target.checked)}/>Two hands</label>}
  </div>
  <div className="relative mx-auto aspect-[4/3] w-full overflow-hidden rounded-xl bg-black">
   <video ref={video} muted playsInline className="absolute inset-0 h-full w-full object-contain -scale-x-100"/>
   <canvas ref={canvas} className="pointer-events-none absolute inset-0 h-full w-full object-contain -scale-x-100"/>
   {!running&&<div className="absolute inset-0 grid place-content-center justify-items-center gap-3 text-white/35"><Camera size={28}/><span className="text-xs">Camera off</span></div>}
  </div>
  <p role="status" className="text-xs text-violet-200">{status} · {mode}</p>
  <div className="grid grid-cols-2 gap-2 text-sm sm:grid-cols-4">{[['Hands',metrics.hands],['Inference FPS',metrics.fps.toFixed(1)],['Inference ms',metrics.ms.toFixed(1)],['Frame age ms',metrics.age.toFixed(0)]].map(([k,v])=><div key={k} className="rounded-lg border border-white/10 p-3"><p className="text-xs text-white/50">{k}</p><p className="font-mono">{v}</p></div>)}</div>
  <p className="text-xs text-white/60">Model label: {metrics.label} · {(metrics.score*100).toFixed(0)}% · Mirrored camera preview</p></div>
  {benchmark&&<div className="benchmark-column space-y-3 rounded-xl border border-white/10 p-4">
   <h3 className="flex items-center gap-2 font-semibold"><Activity size={16}/> Tracking benchmark</h3>
   <p className="text-sm text-white/60">Compare both depth algorithms on the same camera frames. Show one hand, stay at the same distance and {test==='wrist_rotation'?'slowly rotate your palm':'hold still'} for ten seconds.</p>
   <div className="flex flex-wrap gap-2"><select aria-label="Benchmark type" disabled={recording} value={test} onChange={e=>setTest(e.target.value)}><option value="wrist_rotation">Wrist rotation</option><option value="stationary">Stationary jitter</option></select><button className="primary-button" disabled={!running||!metrics.fps||recording} onClick={beginTrial}>{recording?'Recording 10 s…':'Run comparison'}</button></div>
   {report&&<><p className="text-xs text-white/60">{report.completed?'Completed':'Interrupted'} · {report.engine} · {report.resolution} · {report.paired_frames}/{report.frames} paired frames · {fmt(report.valid_percent,0)}% valid</p>
   {!report.completed||report.paired_frames<30||(report.valid_percent??0)<80?<p className="text-xs text-amber-200">Insufficient valid frames for a reliable comparison. Repeat with one clearly visible hand.</p>:null}
   <div className="grid gap-2 sm:grid-cols-2">{[['Legacy depth RMS',fmt(report.legacy_depth_rms,4)],['Corrected depth RMS',fmt(report.corrected_depth_rms,4)],['Inference p95',fmt(report.inference_p95_ms,1)+' ms'],['Frame gap p95',fmt(report.gap_p95_ms,1)+' ms'],['Palm displacement RMS',fmt(report.palm_displacement_rms_px,1)+' px'],['Measured FPS',report.fps.toFixed(1)]].map(([k,v])=><div key={k} className="rounded-lg border border-white/10 p-3"><p className="text-xs text-white/50">{k}</p><p className="font-mono text-lg">{v}</p></div>)}</div>
   <p className="text-xs text-white/55">Lower depth RMS is better only when physical depth stays constant. Relative log-depth units; not millimeters. No video or landmarks are saved.</p><button className="outline-button" onClick={exportReport}><Download size={15}/> Export measured report</button></>}
  </div>}
 </div>;
}
