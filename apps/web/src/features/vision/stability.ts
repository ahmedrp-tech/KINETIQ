import {quatAngle,slerpQ,type Quat} from './gesture';
const alpha=(cutoff:number,dt:number)=>1/(1+1/(2*Math.PI*cutoff*dt));
const mix=(a:number,b:number,t:number)=>a+(b-a)*t;
/** Conservative velocity-adaptive smoothing in image/log-scale coordinates.
 * Hysteresis anchors the output against cumulative micro-jitter, not frame-to-frame drift.
 * Discrete gestures and identity tests must continue to consume raw landmarks. */
export class HandStabilizer {
 private raw:number[]|null=null;
 private filtered:number[]=[];
 private velocity:number[]=[];
 private output:number[]=[];
 private at=0;
 private rotation:Quat|null=null;
 private rotationOutput:Quat|null=null;
 reset(){this.raw=null;this.rotation=null;this.rotationOutput=null;this.at=0;}
 update(position:number[],orientation:Quat|null,at:number){
  if(!this.raw||at<=this.at||at-this.at>200){
   this.raw=[...position];this.filtered=[...position];this.output=[...position];this.velocity=[0,0,0];this.at=at;
   this.rotation=orientation;this.rotationOutput=orientation;
   return {position:[...position],orientation};
  }
  const dt=Math.max(.008,Math.min(.12,(at-this.at)/1000));
  for(let i=0;i<3;i++){
   const speed=(position[i]-this.raw[i])/dt;
   this.velocity[i]=mix(this.velocity[i],speed,alpha(2,dt));
   this.filtered[i]=mix(this.filtered[i],position[i],alpha(Math.min(18,4+7*Math.abs(this.velocity[i])),dt));
   const threshold=i===2?.012:.003;
   if(Math.abs(this.filtered[i]-this.output[i])>threshold)this.output[i]=this.filtered[i];
  }
  this.raw=[...position];this.at=at;
  if(orientation){
   if(!this.rotation||!this.rotationOutput){this.rotation=orientation;this.rotationOutput=orientation;}
   else{
    const speed=quatAngle(this.rotation,orientation)/dt;
    this.rotation=slerpQ(this.rotation,orientation,alpha(Math.min(18,5+speed),dt));
    if(quatAngle(this.rotationOutput,this.rotation)>.012)this.rotationOutput=this.rotation;
   }
  }else{this.rotation=null;this.rotationOutput=null;}
  return {position:[...this.output],orientation:this.rotationOutput};
 }
}
