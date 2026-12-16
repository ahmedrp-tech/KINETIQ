const {test}=require('node:test');
const assert=require('node:assert/strict');
const path=require('node:path');
const {sampleHand,depthProxy,pinchPose,quatAngle,mapOrientation,mapTarget}=require(process.argv[2]);
const {benchmarkSample,summarizeBenchmark}=require(path.join(path.dirname(process.argv[2]),'benchmark.js'));
function hand(theta=0,zoom=1,aspect=4/3){
 const p=Array.from({length:21},()=>({x:0,y:0,z:0}));p[0]={x:0,y:.1,z:0};
 for(const [k,i] of [5,9,13,17].entries()){
  const x=-.075+k*.05;
  for(let j=0;j<4;j++)p[i+j]={x,y:-j*.04,z:0};
 }
 p[4]={x:-.12,y:-.03,z:0};
 const world=p.map(v=>({x:v.x*Math.cos(theta),y:v.y,z:v.x*Math.sin(theta)}));
 const image=world.map(v=>({x:.5+v.x*zoom/aspect,y:.5+v.y*zoom,z:v.z*zoom}));
 return {world,image};
}
test('tilt compensation removes synthetic foreshortening at fixed depth',()=>{
 const a=hand(0),b=hand(Math.PI/3);
 const legacyA=sampleHand(a.image,a.world,'legacy').position[2],legacyB=sampleHand(b.image,b.world,'legacy').position[2];
 const depthA=depthProxy(a.image,a.world,4/3),depthB=depthProxy(b.image,b.world,4/3);
 assert.ok(Math.abs(legacyA-legacyB)>.12);
 assert.ok(Math.abs(depthA-depthB)<1e-10);
});
test('true depth change still translates corrected proxy',()=>{
 const a=hand(.9,1),b=hand(.9,1.25);
 assert.ok(Math.abs(depthProxy(b.image,b.world,4/3)-depthProxy(a.image,a.world,4/3)-Math.log(1.25))<1e-10);
});
test('aspect correction stays consistent across image sizes',()=>{
 const a=hand(.7,1,4/3),b=hand(.7,1,16/9);
 assert.ok(Math.abs(depthProxy(a.image,a.world,4/3)-depthProxy(b.image,b.world,16/9))<1e-10);
});
test('corrected mode rejects missing or degenerate world geometry instead of jumping',()=>{
 const a=hand();assert.equal(sampleHand(a.image,undefined,'corrected',4/3),null);
 assert.equal(depthProxy(a.image,a.world.map(()=>({x:0,y:0,z:0})),4/3),null);
 assert.ok(sampleHand(a.image,undefined,'legacy'));
});
test('pinch has explicit open/closed/neutral hysteresis band',()=>{
 const a=hand().world;
 a[4]={...a[8]};assert.equal(pinchPose(a),'fist');
 a[4]={...a[8],x:a[8].x+.045};assert.equal(pinchPose(a),'neutral');
 a[4]={...a[8],x:a[8].x+.12};assert.equal(pinchPose(a),'open');
 assert.equal(pinchPose(undefined),'neutral');
});
test('expanded wrist range still bounds relative orientation and each step',()=>{
 const id=[1,0,0,0],q=[Math.cos(Math.PI/3),Math.sin(Math.PI/3),0,0];let previous=id;
 for(let i=0;i<120;i++){const next=mapOrientation(id,q,id,previous,60);assert.ok(quatAngle(previous,next)<=Math.PI/90+1e-6);previous=next;}
 assert.ok(Math.abs(quatAngle(id,previous)-Math.PI/3)<1e-6);
});
test('responsive target removes second lowpass without raising slew or workspace bound',()=>{
 const o=[.4,.1,.4],a=[.5,.5,-2],b=[.51,.49,-1.96];
 const old=mapTarget(o,a,b,o,1,false),next=mapTarget(o,a,b,o,1,true);
 assert.ok(next[0]>old[0]);let v=o;
 for(let i=0;i<100;i++){const n=mapTarget(o,a,[1,-1,2],v,2,true);assert.ok(n.every((x,j)=>Math.abs(x-v[j])<=.012000001));v=n;}
 assert.ok(v.every((x,j)=>Math.abs(x-o[j])<=.22000001));
});
test('benchmark pairs the same frames and reports missing observations',()=>{
 const rows=[0,.25,.5,.8,1.05].map((theta,i)=>{const h=hand(theta);return benchmarkSample(h.image,h.world,4/3,33*i,11+i);});
 rows.push(benchmarkSample(undefined,undefined,4/3,165,20));
 const s=summarizeBenchmark(rows,1000,640,480);
 assert.equal(s.frames,6);assert.equal(s.paired_frames,5);assert.equal(s.inference_p95_ms,20);assert.ok(s.legacy_depth_rms>.05);assert.ok(s.corrected_depth_rms<1e-10);
 const empty=summarizeBenchmark([],1000,640,480);assert.equal(empty.corrected_depth_rms,null);
});
