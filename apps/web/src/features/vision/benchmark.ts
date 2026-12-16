import {sampleHand,type Point} from './gesture';
export type BenchmarkSample={at:number;ms:number;legacy:number|null;corrected:number|null;xy:number[]|null};
export function benchmarkSample(p:Point[]|undefined,world:Point[]|undefined,aspect:number,at:number,ms:number):BenchmarkSample {
 const legacy=p?sampleHand(p,world,'legacy',aspect):null;
 const corrected=p?sampleHand(p,world,'corrected',aspect):null;
 return {at,ms,legacy:legacy?.position[2]??null,corrected:corrected?.position[2]??null,xy:legacy?.position.slice(0,2)??null};
}
export function summarizeBenchmark(rows:BenchmarkSample[],durationMs:number,width:number,height:number){
 const valid=rows.filter(r=>r.legacy!==null&&r.corrected!==null&&r.xy!==null);
 const percentile=(a:number[],p:number)=>a.length?[...a].sort((x,y)=>x-y)[Math.ceil(a.length*p)-1]:null;
 const rms=(values:number[])=>values.length?Math.sqrt(values.reduce((sum,v)=>sum+v*v,0)/values.length):null;
 const first=valid[0];
 return {
  duration_ms:durationMs,frames:rows.length,paired_frames:valid.length,
  valid_percent:rows.length?100*valid.length/rows.length:null,
  fps:durationMs>0?1000*rows.length/durationMs:0,
  inference_p95_ms:percentile(rows.map(r=>r.ms),.95),
  gap_p95_ms:percentile(rows.slice(1).map((r,i)=>r.at-rows[i].at),.95),
  legacy_depth_rms:first?rms(valid.map(r=>r.legacy!-first.legacy!)):null,
  corrected_depth_rms:first?rms(valid.map(r=>r.corrected!-first.corrected!)):null,
  palm_displacement_rms_px:first?rms(valid.map(r=>Math.hypot((r.xy![0]-first.xy![0])*width,(r.xy![1]-first.xy![1])*height))):null,
 };
}
