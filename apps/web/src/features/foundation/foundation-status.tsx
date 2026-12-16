"use client";
import { useEffect, useState } from "react";

import {apiURL,wsURL} from "@/lib/local-api";

type Result = {health: unknown; status: unknown; handshake: string; rtt: number | null; error: string | null};
const initial: Result = {health:null,status:null,handshake:"Checking",rtt:null,error:null};
export function FoundationStatus() {
  const [attempt,setAttempt]=useState(0);
  const [result,setResult]=useState<Result>(initial);
  useEffect(()=>{
    const controller=new AbortController();
    let active=true;
    const ws=new WebSocket(wsURL("/ws/control"));
    const session=crypto.randomUUID();
    let start=0;
    const update=(patch:Partial<Result>)=>{if(active)setResult(old=>({...old,...patch}));};
    const timer=window.setTimeout(()=>{update({handshake:"Offline",error:"WebSocket timed out"});ws.close();},5000);
    async function read(path:string){const r=await fetch(apiURL(path),{signal:controller.signal,cache:"no-store"});if(!r.ok)throw Error(`HTTP ${r.status}`);return r.json();}
    const httpTimer=window.setTimeout(()=>controller.abort(),5000);
    Promise.all([read("/api/health"),read("/api/system/status")]).then(([health,status])=>update({health,status})).catch(()=>update({error:"HTTP diagnostics unavailable"})).finally(()=>window.clearTimeout(httpTimer));
    ws.onopen=()=>ws.send(JSON.stringify({protocol_version:"1.0",type:"client_hello",session_id:session,seq:1,timestamp_ms:performance.now(),payload:{}}));
    ws.onmessage=(event)=>{try{const m=JSON.parse(event.data);if(m.session_id!==session)throw Error("Session mismatch");if(m.type==="server_hello"){update({handshake:"Online"});start=performance.now();ws.send(JSON.stringify({protocol_version:"1.0",type:"clock_ping",session_id:session,seq:2,timestamp_ms:start,payload:{client_send_monotonic_ms:start}}));}else if(m.type==="clock_pong"){update({rtt:performance.now()-start});window.clearTimeout(timer);ws.close();}}catch{update({handshake:"Offline",error:"Invalid protocol response"});window.clearTimeout(timer);ws.close();}};
    ws.onerror=()=>{update({handshake:"Offline",error:"WebSocket unavailable"});window.clearTimeout(timer);};
    return ()=>{active=false;controller.abort();window.clearTimeout(timer);window.clearTimeout(httpTimer);ws.close();};
  },[attempt]);
  return <section id="diagnostics" className="scroll-mt-6 rounded-2xl border border-white/10 bg-[#111119] p-6 shadow-2xl">
    <div className="flex items-center justify-between gap-3"><div><h2 className="font-semibold">Foundation Diagnostics</h2><p className="text-xs text-white/50">Local · Read-only</p></div><button onClick={()=>{setResult(initial);setAttempt(x=>x+1);}} className="rounded-lg border border-white/20 px-3 py-2 text-xs">Refresh</button></div>
    <div className="my-5 space-y-3" aria-live="polite">{[["FastAPI",result.health?"Online":result.error?"Unavailable":"Checking"],["WebSocket handshake",result.handshake],["Clock ping RTT",result.rtt===null?"—":`${result.rtt.toFixed(2)} ms`]].map(([label,value])=><div key={label} className="flex justify-between rounded-lg border border-white/10 p-3 text-sm"><span>{label}</span><span className={value==="Online"?"text-emerald-300":"text-white/65"}>{value}</span></div>)}</div>
    {result.error&&<p role="alert" className="text-sm text-rose-300">{result.error}</p>}
    <details open className="mt-4 rounded-lg bg-black/30 p-4"><summary className="cursor-pointer text-sm">Health response</summary><pre className="mt-2 overflow-x-auto text-xs text-violet-200">{JSON.stringify(result.health,null,2)}</pre></details>
    <details className="mt-3 rounded-lg bg-black/30 p-4"><summary className="cursor-pointer text-sm">System status / API diagnostics</summary><pre className="mt-2 overflow-x-auto text-xs text-violet-200">{JSON.stringify(result.status,null,2)}</pre></details>
    <p className="mt-5 text-xs text-white/45">This diagnostics channel is read-only. Robot control uses a separate authenticated connection.</p>
  </section>;
}
