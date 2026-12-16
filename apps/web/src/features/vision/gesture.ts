// Image coordinates drive translation; world landmarks drive finger geometry and optional orientation.
// Both depth modes are relative monocular proxies, not measured robot depth.
export type Point={x:number;y:number;z:number};
export type Quat=[number,number,number,number]; // scalar-first (MuJoCo convention)
export type Pose='open'|'fist'|'neutral';
export type Sample={position:number[];pose:Pose;palmRoll:number;orientation:Quat|null;extended:number;curled:number};
export const MAX_FRAME_AGE_MS=200;
export const LOSS_HOLD_MS=120;
export const LOSS_DISARM_MS=600;
export const GRIP_DWELL_MS=140;
const distance=(a:Point,b:Point)=>Math.hypot(a.x-b.x,a.y-b.y);
const valid=(p:Point[])=>p.length===21&&p.every(v=>[v.x,v.y,v.z].every(Number.isFinite));
const vector=(a:Point,b:Point)=>[a.x-b.x,a.y-b.y,a.z-b.z];
const dot=(a:number[],b:number[])=>a.reduce((s,x,i)=>s+x*b[i],0);
const cross=(a:number[],b:number[])=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const unit=(v:number[])=>{const n=Math.hypot(...v);return n>1e-7?v.map(x=>x/n):null;};
const angle=(a:Point,b:Point,c:Point)=>{
 const u=vector(a,b),v=vector(c,b),den=Math.hypot(...u)*Math.hypot(...v);
 return den>1e-8?Math.acos(Math.max(-1,Math.min(1,dot(u,v)/den)))*180/Math.PI:NaN;
};
const normQ=(q:number[]):Quat=>{const n=Math.hypot(...q);return q.map(x=>x/n) as Quat;};
export function multiplyQ(a:Quat,b:Quat):Quat {
 const [w,x,y,z]=a,[v,i,j,k]=b;
 return normQ([w*v-x*i-y*j-z*k,w*i+x*v+y*k-z*j,w*j-x*k+y*v+z*i,w*k+x*j-y*i+z*v]);
}
const inverseQ=(q:Quat):Quat=>[q[0],-q[1],-q[2],-q[3]];
export function quatAngle(a:Quat,b:Quat):number{return 2*Math.acos(Math.min(1,Math.abs(dot(a,b))));}
export function slerpQ(a:Quat,b:Quat,t:number):Quat {
 let d=dot(a,b);if(d<0){b=b.map(x=>-x) as Quat;d=-d;}d=Math.min(1,d);
 if(d>.9995)return normQ(a.map((x,i)=>x+t*(b[i]-x)));
 const theta=Math.acos(d),s=Math.sin(theta);
 return normQ(a.map((x,i)=>(Math.sin((1-t)*theta)*x+Math.sin(t*theta)*b[i])/s));
}
// Rotation matrix columns are orthogonal palm axes in robot-world coordinates.
// Proper camera-to-robot rotation: x -> -Y, y -> -Z, z -> +X.
export function palmOrientation(p:Point[]):Quat|null {
 if(!valid(p))return null;
 const convert=(v:number[])=>[v[2],-v[0],-v[1]];
 const y=unit(convert(vector(p[9],p[0]))),side=unit(convert(vector(p[5],p[17])));
 if(!y||!side)return null;
 const z=unit(cross(side,y));if(!z||Math.abs(dot(side,y))>.93)return null;
 const x=cross(y,z);const [m00,m10,m20]=x,[m01,m11,m21]=y,[m02,m12,m22]=z;
 let q:number[];const tr=m00+m11+m22;
 if(tr>0){const s=2*Math.sqrt(tr+1);q=[s/4,(m21-m12)/s,(m02-m20)/s,(m10-m01)/s];}
 else if(m00>m11&&m00>m22){const s=2*Math.sqrt(1+m00-m11-m22);q=[(m21-m12)/s,s/4,(m01+m10)/s,(m02+m20)/s];}
 else if(m11>m22){const s=2*Math.sqrt(1+m11-m00-m22);q=[(m02-m20)/s,(m01+m10)/s,s/4,(m12+m21)/s];}
 else{const s=2*Math.sqrt(1+m22-m00-m11);q=[(m10-m01)/s,(m02+m20)/s,(m12+m21)/s,s/4];}
 return normQ(q);
}
export function mapOrientation(anchor:Quat,current:Quat,origin:Quat,previous:Quat,maxDegrees=30):Quat {
 const identity:Quat=[1,0,0,0],delta=multiplyQ(current,inverseQ(anchor));
 const angle=quatAngle(identity,delta),limit=Math.max(15,Math.min(60,maxDegrees))*Math.PI/180;
 const bounded=angle>limit?slerpQ(identity,delta,limit/angle):delta;
 const desired=multiplyQ(bounded,origin),remaining=quatAngle(previous,desired);
 return remaining<1e-6?desired:slerpQ(previous,desired,Math.min(.45,(Math.PI/90)/remaining));
}
export type DepthMode='corrected'|'legacy';
/** Compensate foreshortening by comparing the same two palm axes in image and
 * world landmarks. Normalize the world extent by its full 3D extent to avoid
 * treating MediaPipe's inferred hand size as metric camera distance.
 * Reject unreliable geometry rather than switching depth coordinates mid-gesture. */
export function depthProxy(p:Point[],world:Point[]|undefined,aspect=1):number|null {
 if(!valid(p)||!world||!valid(world)||!Number.isFinite(aspect)||aspect<.4||aspect>3)return null;
 let image2=0,projected2=0,full2=0;
 for(const [i,j] of [[0,9],[5,17]]){
  const a=p[i],b=p[j],u=world[i],v=world[j];
  image2+=((a.x-b.x)*aspect)**2+(a.y-b.y)**2;
  const projected=(u.x-v.x)**2+(u.y-v.y)**2;
  projected2+=projected;full2+=projected+(u.z-v.z)**2;
 }
 if(full2<1e-8||projected2/full2<.18||image2<.0001)return null;
 const corrected=Math.sqrt(image2/2)*Math.sqrt(full2/projected2);
 return corrected>=.015&&corrected<=1.6?Math.log(corrected):null;
}
/** Independent pinch command: neutral band prevents flicker and cancels dwell. */
export function pinchPose(world:Point[]|undefined):Pose {
 if(!world||!valid(world))return 'neutral';
 const palm=Math.hypot(...vector(world[9],world[0]));
 if(palm<1e-5)return 'neutral';
 const ratio=Math.hypot(...vector(world[4],world[8]))/palm;
 return ratio<=.30?'fist':ratio>=.60?'open':'neutral';
}
export function sampleHand(p:Point[],world?:Point[],depthMode:DepthMode='legacy',aspect=1):Sample|null {
 if(!valid(p))return null;
 const palm=[0,5,9,13,17];
 const center=palm.map(i=>p[i]).reduce((s,v)=>[s[0]+v.x/5,s[1]+v.y/5],[0,0]);
 const scale=(distance(p[0],p[9])+distance(p[5],p[17]))/2;
 if(scale<.025||scale>.6)return null;
 const depth=depthMode==='corrected'?depthProxy(p,world,aspect):Math.log(scale);
 if(depth===null)return null;
 const geometry=world&&valid(world)?world:p;
 const fingers=[5,9,13,17].map(i=>({pip:angle(geometry[i],geometry[i+1],geometry[i+2]),dip:angle(geometry[i+1],geometry[i+2],geometry[i+3])}));
 if(fingers.some(f=>!Number.isFinite(f.pip)||!Number.isFinite(f.dip)))return null;
 // A slightly bent pinky must not prevent opening. Require three straight fingers
 // and no strongly curled fourth finger; reject ambiguous mixed shapes as neutral.
 const extended=fingers.filter(f=>f.pip>=145&&f.dip>=130).length;
 const curled=fingers.filter(f=>f.pip<=110).length;
 const open=extended>=3&&curled===0;
 const fist=curled>=3&&extended===0;
 return {position:[...center,depth],pose:open?'open':fist?'fist':'neutral',palmRoll:Math.atan2(p[9].y-p[0].y,p[9].x-p[0].x),orientation:world&&valid(world)?palmOrientation(world):null,extended,curled};
}
export type Candidate={pose:Pose;since:number};
export function advanceCandidate(old:Candidate,pose:Pose,at:number):Candidate{return old.pose===pose?old:{pose,since:at};}
export function gripReady(candidate:Candidate,at:number,acked:Pose|null):boolean{return candidate.pose!=='neutral'&&candidate.pose!==acked&&at-candidate.since>=GRIP_DWELL_MS;}
// Handedness confidence is NOT a detector confidence. Never adopt the opposite label.
// Acquire at .75; retain the unique matching hand at .45 only with continuity.
export function continuousHand(previous:number[],next:number[],elapsed:number):boolean {
 return Math.hypot(next[0]-previous[0],next[1]-previous[1])<=Math.min(.33,.12+Math.max(0,elapsed)*.002);
}
export function mapTarget(origin:number[],anchor:number[],current:number[],previous:number[],sensitivity=1,responsive=false):number[]{
 const gain=Math.max(.5,Math.min(2,sensitivity));
 const delta=current.map((v,i)=>{const d=v-anchor[i],dead=i===2?.025:.008;return Math.sign(d)*Math.max(0,Math.abs(d)-dead);});
 const target=[origin[0]+gain*.32*delta[2],origin[1]-gain*.85*delta[0],origin[2]-gain*.85*delta[1]];
 return target.map((v,i)=>{const bounded=Math.max(i===2?Math.max(.06,origin[i]-.22):origin[i]-.22,Math.min(origin[i]+.22,v));const d=bounded-previous[i];return previous[i]+Math.max(-.012,Math.min(.012,(responsive?1:(Math.abs(d)>.035?.65:.35))*d));});
}
export function relativePalmRoll(anchor:number,current:number):number {const d=current-anchor;return Math.atan2(Math.sin(d),Math.cos(d));}
