"use client";
import {useEffect,useRef,useState} from 'react';
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
export type VisualPose={id:number;pos:number[];quat:number[]};
export type ExtraPose={name:string;pos:number[];quat:number[];half:number[]};
type MotionTrace={seq:number;accept_to_motion_ms:number;revision:number};
type Manifest={commit:string;geoms:{id:number;node:string}[];glb_sha256:string};
export function RobotViewer({poses,commit,extras,tcp,motionTrace,onMotionRendered,replay=false,goal,trail}:{poses?:VisualPose[];commit?:string;extras?:ExtraPose[];tcp?:number[];motionTrace?:MotionTrace|null;onMotionRendered?:(trace:MotionTrace)=>void;replay?:boolean;goal?:number[];trail?:number[][]}){
 const host=useRef<HTMLDivElement>(null),latest=useRef({poses,commit,extras,tcp,motionTrace,onMotionRendered,replay,goal,trail}),view=useRef<(name:string)=>void>(()=>{}),gridVisible=useRef(true);
 const [status,setStatus]=useState('Loading visual assets'),[grid,setGrid]=useState(true),[fps,setFps]=useState<number|null>(null);
 useEffect(()=>{latest.current={poses,commit,extras,tcp,motionTrace,onMotionRendered,replay,goal,trail};},[poses,commit,extras,tcp,motionTrace,onMotionRendered,replay,goal,trail]);
 useEffect(()=>{gridVisible.current=grid;},[grid]);
 useEffect(()=>{
  const el=host.current;if(!el)return;let renderer:THREE.WebGLRenderer;
  try{renderer=new THREE.WebGLRenderer({antialias:true});}catch{const timer=window.setTimeout(()=>setStatus('WebGL unavailable'),0);return()=>window.clearTimeout(timer);}
  renderer.setPixelRatio(Math.min(window.devicePixelRatio,1.5));renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFSoftShadowMap;renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.25;el.appendChild(renderer.domElement);
  const scene=new THREE.Scene();scene.background=new THREE.Color(0x10121d);scene.fog=new THREE.Fog(0x10121d,3.5,9);
  const camera=new THREE.PerspectiveCamera(38,1,.02,30);camera.position.set(1.15,.85,1.2);
  const controls=new OrbitControls(camera,renderer.domElement);controls.target.set(0,.43,0);controls.enableDamping=true;controls.minDistance=.45;controls.maxDistance=5;controls.maxPolarAngle=Math.PI*.49;controls.update();
  scene.add(new THREE.HemisphereLight(0xe3ebff,0x343041,2));
  const key=new THREE.DirectionalLight(0xfff4e9,3.2);key.position.set(2,4,3);key.castShadow=true;key.shadow.mapSize.set(1024,1024);key.shadow.camera.left=-2;key.shadow.camera.right=2;key.shadow.camera.top=2;key.shadow.camera.bottom=-2;key.shadow.bias=-.0003;scene.add(key);
  const rim=new THREE.DirectionalLight(0xb69cff,2.3);rim.position.set(-3,2,-2);scene.add(rim);
  const floor=new THREE.Mesh(new THREE.PlaneGeometry(18,18),new THREE.MeshStandardMaterial({color:0x222634,roughness:.75}));floor.rotation.x=-Math.PI/2;floor.position.y=-.085;floor.receiveShadow=true;scene.add(floor);
  const pedestal=new THREE.Mesh(new THREE.CylinderGeometry(.24,.27,.08,64),new THREE.MeshStandardMaterial({color:0x424a5e,metalness:.65,roughness:.35}));pedestal.position.y=-.04;pedestal.receiveShadow=true;scene.add(pedestal);
  const helper=new THREE.GridHelper(5,50,0x625d83,0x34384a);helper.position.y=-.081;scene.add(helper);
  const root=new THREE.Group();root.rotation.x=-Math.PI/2;scene.add(root);root.visible=false;
  const extraNodes=new Map<string,THREE.Mesh>();
  const tcpMarker=new THREE.Mesh(new THREE.SphereGeometry(.012,16,16),new THREE.MeshBasicMaterial({color:0x7df9ff}));root.add(tcpMarker);tcpMarker.visible=false;
  const goalRing=new THREE.Mesh(new THREE.RingGeometry(.85,1,48),new THREE.MeshBasicMaterial({color:0xb69cff,side:THREE.DoubleSide,transparent:true,opacity:.85}));root.add(goalRing);goalRing.visible=false;
  const trailGeometry=new THREE.BufferGeometry();const trailBuffer=new Float32Array(2401*3);trailGeometry.setAttribute('position',new THREE.BufferAttribute(trailBuffer,3));trailGeometry.setDrawRange(0,0);const trailLine=new THREE.Line(trailGeometry,new THREE.LineBasicMaterial({color:0x7df9ff}));trailLine.frustumCulled=false;root.add(trailLine);let lastTrail:number[][]|undefined;
  const abort=new AbortController();
  const nodes=new Map<number,THREE.Object3D>();let manifest:Manifest|undefined,alive=true,frame=0,model:THREE.Group|undefined;
  const dispose=(obj:THREE.Object3D)=>obj.traverse(o=>{if(o instanceof THREE.Mesh){o.geometry.dispose();const mats=Array.isArray(o.material)?o.material:[o.material];mats.forEach(m=>m.dispose());}});
  (async()=>{try{
   const response=await fetch('/robot/manifest.json',{cache:'no-store',signal:abort.signal});if(!response.ok)throw Error('Generate assets with setup-phase3a.ps1');const m:Manifest=await response.json();
   const asset=await fetch('/robot/ur5e.glb',{cache:'no-store',signal:abort.signal});if(!asset.ok)throw Error('GLB missing');const bytes=await asset.arrayBuffer();const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))).map(b=>b.toString(16).padStart(2,'0')).join('');if(digest!==m.glb_sha256)throw Error('GLB hash mismatch');
   const result=await new GLTFLoader().parseAsync(bytes,'');if(!alive){dispose(result.scene);return;}model=result.scene;root.add(model);
   for(const g of m.geoms){const node=model.getObjectByName(g.node);if(!node)throw Error('Missing visual node');nodes.set(g.id,node);node.traverse(o=>{if(o instanceof THREE.Mesh){o.castShadow=true;o.receiveShadow=true;if(!o.geometry.attributes.normal)o.geometry.computeVertexNormals();}});}
   manifest=m;setStatus('Waiting for physics state');
  }catch(e){if(alive)setStatus(e instanceof Error?e.message:'Asset load failed');}})();
  view.current=(name)=>{const positions:Record<string,number[]>={Perspective:[1.15,.85,1.2],Front:[0,.55,2.1],Side:[2.1,.55,0],Top:[0,2.4,.01],Task:[.85,.73,.92]};const p=positions[name];if(p){camera.position.set(p[0],p[1],p[2]);if(name==='Task'){const shelf=latest.current.extras?.find(v=>v.name==='task_platform');if(shelf){const [x,y,z]=shelf.pos;controls.target.set(x,z+.08,-y);camera.position.set(x+.52,z+.42,-y+.65);}else controls.target.set(.46,.16,.08);}else controls.target.set(0,.43,0);controls.update();}};
  const resize=()=>{const w=Math.max(1,el.clientWidth),h=Math.max(1,el.clientHeight);renderer.setSize(w,h);camera.aspect=w/h;camera.updateProjectionMatrix();};const observer=new ResizeObserver(resize);observer.observe(el);resize();
  let previous='',previousTrace='',taskFramed=false,frames=0,fpsStart=performance.now();let previousPaint=-Infinity;
  const draw=()=>{
   const nowPaint=performance.now();
   if(document.hidden||el.clientWidth===0||el.clientHeight===0||nowPaint-previousPaint<15){
    frame=requestAnimationFrame(draw);return;
   }
   previousPaint=nowPaint;
   const s=latest.current;helper.visible=gridVisible.current;const valid=!!manifest&&manifest.commit===s.commit&&s.poses?.length===nodes.size&&s.poses.every(p=>nodes.has(p.id)&&p.pos.length===3&&p.quat.length===4&&[...p.pos,...p.quat].every(Number.isFinite));root.visible=valid;if(valid&&s.poses){for(const p of s.poses){const n=nodes.get(p.id)!;n.position.set(p.pos[0],p.pos[1],p.pos[2]);n.quaternion.set(p.quat[1],p.quat[2],p.quat[3],p.quat[0]).normalize();}}for(const mesh of extraNodes.values())mesh.visible=false;
  if(valid&&s.extras){for(const p of s.extras){if(p.half.length!==3||p.pos.length!==3||p.quat.length!==4||![...p.half,...p.pos,...p.quat].every(Number.isFinite))continue;let mesh=extraNodes.get(p.name);if(!mesh){mesh=new THREE.Mesh(new THREE.BoxGeometry(1,1,1),new THREE.MeshStandardMaterial({color:p.name==='task_cube'?0xffbc45:p.name==='task_platform'?0x454f69:p.name==='task_pickup'?0x64748b:0x343c48,roughness:.45,metalness:.3}));mesh.castShadow=true;mesh.receiveShadow=true;root.add(mesh);extraNodes.set(p.name,mesh);}mesh.visible=true;mesh.scale.set(p.half[0]*2,p.half[1]*2,p.half[2]*2);mesh.position.fromArray(p.pos);mesh.quaternion.set(p.quat[1],p.quat[2],p.quat[3],p.quat[0]).normalize();}}
  tcpMarker.visible=!!valid&&!!s.tcp&&s.tcp.length===3&&s.tcp.every(Number.isFinite);if(tcpMarker.visible&&s.tcp)tcpMarker.position.fromArray(s.tcp);
  goalRing.visible=!!valid&&!!s.goal&&s.goal.length===3&&s.goal.every(Number.isFinite);if(goalRing.visible&&s.goal){const shelf=s.extras?.find(p=>p.name==='task_platform');const height=shelf?shelf.pos[2]+shelf.half[2]:0;goalRing.position.set(s.goal[0],s.goal[1],height+.003);goalRing.scale.setScalar(s.goal[2]);}
  if(s.trail!==lastTrail){lastTrail=s.trail;const points=(s.trail??[]).slice(-2401);points.forEach((p,i)=>trailBuffer.set(p,i*3));trailGeometry.attributes.position.needsUpdate=true;trailGeometry.setDrawRange(0,points.length);}trailLine.visible=!!valid&&!!s.trail;
  if(valid&&!taskFramed&&!s.replay){const shelf=s.extras?.find(p=>p.name==='task_platform');if(shelf){taskFramed=true;const [x,y,z]=shelf.pos;controls.target.set(x*.45,Math.max(.36,z),-y*.45);controls.update();}}if(manifest){const text=valid?(s.replay?'REPLAY · recorded MuJoCo transforms':'LIVE · compiled UR5e meshes'):s.commit&&s.commit!==manifest.commit?'Model version mismatch':'Waiting for physics state';if(text!==previous){previous=text;setStatus(text);}}controls.update();renderer.render(scene,camera);const now=performance.now();if(el.clientWidth>0&&el.clientHeight>0&&document.visibilityState==='visible'){frames++;if(now-fpsStart>=1000){setFps(frames*1000/(now-fpsStart));fpsStart=now;frames=0;}}else{fpsStart=now;frames=0;}if(valid&&s.motionTrace&&el.clientWidth>0&&el.clientHeight>0&&document.visibilityState==='visible'){const key=`${s.motionTrace.revision}:${s.motionTrace.seq}`;if(key!==previousTrace){previousTrace=key;s.onMotionRendered?.(s.motionTrace);}}else if(!s.motionTrace)previousTrace='';frame=requestAnimationFrame(draw);};draw();
  return()=>{alive=false;abort.abort();cancelAnimationFrame(frame);observer.disconnect();controls.dispose();dispose(scene);trailGeometry.dispose();(trailLine.material as THREE.Material).dispose();helper.geometry.dispose();(helper.material as THREE.Material).dispose();renderer.dispose();renderer.domElement.remove();view.current=()=>{};};
 },[]);
 return <div className="overflow-hidden rounded-xl border border-white/10 bg-[#10121d]"><div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 px-3 py-2"><span className="text-xs text-violet-200" role="status">{status} · {fps===null?'—':`${fps.toFixed(0)} FPS`}</span><div className="flex flex-wrap gap-1">{['Perspective','Front','Side','Top','Task'].map(n=><button key={n} onClick={()=>view.current(n)} className="rounded border border-white/10 px-2 py-1 text-xs hover:bg-white/10">{n}</button>)}<button aria-pressed={grid} onClick={()=>setGrid(v=>!v)} className="rounded border border-white/10 px-2 py-1 text-xs">Grid {grid?'on':'off'}</button></div></div><div ref={host} className="h-[clamp(330px,58vh,650px)] w-full touch-none" aria-label="UR5e visual model, orbit zoom and pan"/></div>;
}
