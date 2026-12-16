// Compiled pure TS module path is supplied by the verification script.
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {sampleHand,mapTarget,relativePalmRoll}=require(process.argv[2]);
function hand(pose){
 const p=Array.from({length:21},()=>({x:.5,y:.6,z:0}));
 p[0]={x:.5,y:.7,z:0};
 for(const [k,i] of [5,9,13,17].entries()){
  const x=.42+k*.05,y=.58;
  p[i]={x,y,z:0}; p[i+1]={x,y:y-.045,z:0};
  if(pose==='open'){p[i+2]={x,y:y-.075,z:0};p[i+3]={x,y:y-.10,z:0};}
  else if(pose==='fist'){p[i+2]={x,y:y-.04,z:.03};p[i+3]={x,y:y-.025,z:.035};}
  else{p[i+2]={x,y:y-.065,z:.026};p[i+3]={x,y:y-.075,z:.048};}
 }
 return p;
}
for(const pose of ['open','fist','neutral'])test(`recognizes synthetic ${pose}`,()=>assert.equal(sampleHand(hand(pose)).pose,pose));
test('world landmarks classify pose independently of projected appearance',()=>assert.equal(sampleHand(hand('open'),hand('fist')).pose,'fist'));
test('invalid or degenerate landmarks rejected',()=>{assert.equal(sampleHand([]),null);const p=hand('open');p[8]=p[7];assert.equal(sampleHand(p),null);p[0].x=NaN;assert.equal(sampleHand(p),null);});
test('calibrated neutral has zero motion and dead zone is continuous',()=>{const o=[.4,.1,.4],a=[.5,.5,-2];assert.deepEqual(mapTarget(o,a,a,o),o);assert.deepEqual(mapTarget(o,a,[.507,.507,-1.98],o),o);const n=mapTarget(o,a,[.508001,.5,-2],o);assert.ok(Math.abs(n[1]-o[1])<1e-6);});
test('translation signs, slew bound, sensitivity and anchor bounds',()=>{const o=[.4,.1,.4],a=[.5,.5,-2],b=[.53,.47,-1.96];const n=mapTarget(o,a,b,o),h=mapTarget(o,a,b,o,2);assert.ok(n[0]>o[0]&&n[1]<o[1]&&n[2]>o[2]);assert.ok(h[0]>n[0]);let v=o;for(let i=0;i<100;i++){const next=mapTarget(o,a,[1,-1,2],v,2);assert.ok(next.every((x,j)=>Math.abs(x-v[j])<=.01200001));v=next;}assert.ok(v.every((x,j)=>Math.abs(x-o[j])<=.22000001));});
test('relative roll wraps at +/- pi (diagnostic only)',()=>assert.ok(Math.abs(relativePalmRoll(Math.PI-.02,-Math.PI+.02)-.04)<1e-9));

const {advanceCandidate,gripReady,continuousHand,LOSS_HOLD_MS,LOSS_DISARM_MS,palmOrientation,mapOrientation,quatAngle,multiplyQ}=require(process.argv[2]);
test('open palm with one mildly bent finger still opens',()=>{const p=hand('open'),n=hand('neutral');for(let i=17;i<=20;i++)p[i]=n[i];const s=sampleHand(p);assert.equal(s.pose,'open');assert.equal(s.extended,3);});
test('mixed strongly curled and straight fingers stay neutral',()=>{const p=hand('open'),f=hand('fist');for(let i=17;i<=20;i++)p[i]=f[i];assert.equal(sampleHand(p).pose,'neutral');});
test('debounced close then open, rejected open is eligible again until ACK',()=>{let c=advanceCandidate({pose:'neutral',since:0},'fist',10);assert.equal(gripReady(c,149,null),false);assert.equal(gripReady(c,150,null),true);assert.equal(gripReady(c,200,'fist'),false);c=advanceCandidate(c,'open',220);assert.equal(gripReady(c,359,'fist'),false);assert.equal(gripReady(c,360,'fist'),true);assert.equal(gripReady(c,380,'fist'),true);assert.equal(gripReady(c,400,'open'),false);});
test('temporary uncertain pose cancels dwell',()=>{let c={pose:'open',since:0};c=advanceCandidate(c,'neutral',100);c=advanceCandidate(c,'open',150);assert.equal(gripReady(c,250,'fist'),false);assert.equal(gripReady(c,290,'fist'),true);});
test('continuity tolerates fast natural vertical motion; discontinuity is distinguishable',()=>{assert.equal(continuousHand([.5,.5,0],[.5,.66,0],33),true);assert.equal(continuousHand([.5,.5,0],[.5,.85,0],33),false);assert.ok(LOSS_HOLD_MS<LOSS_DISARM_MS);});
test('orientation mapping is bounded, shortest arc, no change at calibration',()=>{const id=[1,0,0,0],q=[Math.cos(Math.PI/4),Math.sin(Math.PI/4),0,0];assert.ok(quatAngle(id,mapOrientation(id,id,id,id))<1e-7);let v=id;for(let i=0;i<100;i++){const next=mapOrientation(id,q,id,v);assert.ok(quatAngle(v,next)<=Math.PI/90+1e-7);v=next;}assert.ok(Math.abs(quatAngle(id,v)-Math.PI/6)<1e-5);const neg=q.map(x=>-x);assert.ok(quatAngle(mapOrientation(id,q,id,id),mapOrientation(id,neg,id,id))<1e-7);});
test('palm basis rotates with world landmarks and is independent of translation',()=>{const p=hand('open');const q=palmOrientation(p);assert.ok(q);const translated=p.map(v=>({x:v.x+1,y:v.y-2,z:v.z+3}));assert.ok(quatAngle(q,palmOrientation(translated))<1e-7);const rotated=p.map(v=>({x:-v.y,y:v.x,z:v.z}));assert.ok(Math.abs(quatAngle(q,palmOrientation(rotated))-Math.PI/2)<1e-6);assert.ok(Math.abs(Math.hypot(...multiplyQ(q,q))-1)<1e-10);});
