"use client";
import {useEffect,useRef,useState} from 'react';
import {Activity,Camera,ChartNoAxesCombined,PanelLeft,ScanLine,SlidersHorizontal,Box,LogOut,House,ShieldAlert} from 'lucide-react';
import {Brand} from '@/components/brand';
import {wsURL} from '@/lib/local-api';
import type {User} from '../auth/gate';
import {RobotViewer, type VisualPose, type ExtraPose} from './robot-viewer';
import type {HandLandmarkerResult} from '@mediapipe/tasks-vision';
import {sampleHand,pinchPose,mapTarget,relativePalmRoll,mapOrientation,quatAngle,continuousHand,advanceCandidate,gripReady,MAX_FRAME_AGE_MS,LOSS_HOLD_MS,LOSS_DISARM_MS,type DepthMode,type Sample,type Quat,type Pose,type Candidate} from '../vision/gesture';
import {HandStabilizer} from '../vision/stability';
import {HandLab} from '../vision/hand-lab';
import {ExperimentPanel,type ObjectObservation} from './experiments';
import {FoundationStatus} from '../foundation/foundation-status';

type Timing={n:number;p50:number;p95:number;p99:number;max:number};
type RuntimeStatus={physics_steps_last_second?:number;step_ms?:Timing|null;lateness_ms?:Timing|null;ik_ms?:Timing|null;queue_ms?:Timing|null;counts?:Record<string,number>;events?:{kind:string;reason:string;utc:number}[]};
type MotionTrace={seq:number;accept_to_motion_ms:number;revision:number};
type RobotState={object_observation?:ObjectObservation;runtime?:RuntimeStatus;motion_trace?:MotionTrace|null;reset_pending?:boolean;reset_status?:string;plan_status?:string;last_collision_pairs?:string[][];control_mode?:string;visual_poses?:VisualPose[];extra_poses?:ExtraPose[];tcp?:number[];tcp_quat?:Quat;grip_target?:number|null;tracking_suspended?:boolean;orientation_error_deg?:number|null;last_stop_reason?:string; jaw_positions?:number[];ik_status?:string;ik_solve_ms?:number;state_age_ms?:number;collision_pairs?:string[][];mode:string;reason:string;snapshot_ms:number;joints?:number[];velocities?:number[];target?:number[];low?:number[];high?:number[];home?:number[];points?:number[][];wrist_axes?:number[][];sim_time?:number;contacts?:number;steps?:number;overruns?:number;skipped?:number;commit?:string};
type Action='arm'|'disarm'|'estop'|'reset'|'home'|'target'|'poll'|'cartesian'|'cartesian_path'|'gripper'|'tracking'|'gesture_move'|'gesture_grip'|'gesture_hold';
const readFrameClock=()=>performance.now();
const deg=(x:number)=>x*180/Math.PI;
const rad=(x:number)=>x*Math.PI/180;
const btn='rounded-lg border border-white/15 px-4 py-2 text-sm font-medium hover:bg-white/10 disabled:cursor-not-allowed disabled:opacity-35';
export function Workspace({onExit,onSignOut,user,accountError}:{onExit:()=>void;onSignOut:()=>Promise<void>;user:User;accountError:string}){
  const [collapsed,setCollapsed]=useState(false),[signingOut,setSigningOut]=useState(false);
  const [scheme,setScheme]=useState<'single'|'dual'>('single'),schemeRef=useRef<'single'|'dual'>('single');
  const [depthMode,setDepthMode]=useState<DepthMode>('corrected'),depthRef=useRef<DepthMode>('corrected');
  const [wristRange,setWristRange]=useState(45),wristRangeRef=useRef(45);
  const gripPoseRef=useRef<Pose>('neutral'),recoveryFrame=useRef<{position:number[];at:number}|null>(null);
  const [state,setState]=useState<RobotState|null>(null),[connection,setConnection]=useState('Connecting'),[notice,setNotice]=useState('Waiting for model'),[section,setSection]=useState('Control'),[retry,setRetry]=useState(0),[desired,setDesired]=useState<number[]|null>(null);
  const [experimentToken,setExperimentToken]=useState(''),[experimentGoal,setExperimentGoal]=useState<number[]|undefined>();
  const [xyz,setXYZ]=useState<string[]>(['0.35','0.15','0.40']);
  const [gesture,setGesture]=useState(false),[hand,setHand]=useState('Right'),[gStatus,setGStatus]=useState('Camera off'),[calibrated,setCalibrated]=useState(false),[calNotice,setCalNotice]=useState('Reset if needed, then start camera and calibrate.'),[poseStatus,setPoseStatus]=useState('No valid hand');
  const stableSince=useRef(0), stableAnchor=useRef<number[]|null>(null), lastValidAt=useRef(0), lastIdentity=useRef<number[]|null>(null), lossHeld=useRef(false), sensitivity=useRef(1);
  const stabilizer=useRef(new HandStabilizer());
  const frameTraces=useRef(new Map<number,number>()), renderSamples=useRef<number[]>([]), lastLatencyUpdate=useRef(0);
  const [renderLatency,setRenderLatency]=useState<{last:number;p95:number;n:number}|null>(null);
  const [gain,setGain]=useState(1),[roll,setRoll]=useState<number|null>(null),[gTarget,setGTarget]=useState<number[]|null>(null);
  const [orientation,setOrientation]=useState(false), orientationEnabled=useRef(false);
  const [lastFault,setLastFault]=useState('None'),[gripStatus,setGripStatus]=useState('No gesture command');
  const sample=useRef<{value:Sample;at:number}|null>(null), calibration=useRef<{anchor:number[];origin:number[];last:number[];roll:number;handQ:Quat|null;originQ:Quat|null;lastQ:Quat|null}|null>(null);
  const selected=useRef('Right'), gestureEnabled=useRef(false), gestureArmed=useRef(false), armIntent=useRef(false);
  const latestState=useRef<RobotState|null>(null), lastGrip=useRef<Pose|null>(null), candidate=useRef<Candidate>({pose:'neutral',since:0}), frozen=useRef(false), gripInFlight=useRef(false), holdInFlight=useRef(false), lastTrackingFrame=useRef(0), lastObservedAt=useRef(0), recovering=useRef<{position:number[];at:number}|null>(null);
  const trackingAt=useRef(0), lastGestureMove=useRef(0), lastFrameUsed=useRef(0);
  const task=useRef<{action:Action;payload:Record<string,unknown>;frameAt?:number}|null>(null);
  const pump=useRef<()=>void>(()=>{});
  const [rtt,setRtt]=useState<number|null>(null);
  const socket=useRef<WebSocket|null>(null), pending=useRef<Action[]>([]), target=useRef<number[]|null>(null), requested=useRef<number[]|null>(null);
  useEffect(()=>{
    let alive=true,token='',seq=0,stamp=0,inflight=false,lastSend=0,lastMotion=0,lastPoll=0,lastAction:Action='poll';
    let sentPayload:Record<string,unknown>={},closeReason='WebSocket connection closed';
    frameTraces.current.clear();renderSamples.current=[];lastLatencyUpdate.current=0;
    const ws=new WebSocket(wsURL('/ws/robot/v1'));socket.current=ws;pending.current=[];target.current=null;requested.current=null;task.current=null;gestureArmed.current=false;armIntent.current=false;lastTrackingFrame.current=0;gripInFlight.current=false;holdInFlight.current=false;
    const send=(action:Action,joints?:number[],extra?:Record<string,unknown>)=>{
      if(ws.readyState!==WebSocket.OPEN||!token)return;
      inflight=true;lastAction=action;sentPayload=extra??{};lastSend=performance.now();
      if(action==='target')lastMotion=lastSend;if(action==='poll')lastPoll=lastSend;
      if(action==='gesture_grip')gripInFlight.current=true;if(action==='gesture_hold')holdInFlight.current=true;
      ws.send(JSON.stringify({seq:++seq,token,action,payload:{snapshot_ms:stamp,...(joints?{joints}:{}),...extra}}));
      if(action==='gesture_move'&&typeof extra?.frame_age_ms==='number'){frameTraces.current.set(seq,lastSend-extra.frame_age_ms);while(frameTraces.current.size>128){const oldest=frameTraces.current.keys().next().value;if(oldest===undefined)break;frameTraces.current.delete(oldest);}}
    };
    ws.onmessage=e=>{if(!alive)return;try{
      const m=JSON.parse(e.data);if(m.type==='state'&&m.seq!==seq){if(m.seq<seq&&lastAction==='estop')return;closeReason='Unexpected acknowledgement sequence';setNotice(closeReason);ws.close();return;}if(inflight)setRtt(performance.now()-lastSend);inflight=false;
      if(m.type==='error'){closeReason=String(m.reason);setNotice(closeReason);setLastFault(old=>old==='None'?closeReason:old);ws.close();return;}
      if(m.type==='hello'){token=m.token;setExperimentToken(token);setConnection('Online');}
      if(!m.state)return;
      stamp=m.state.snapshot_ms;
      if(lastAction==='gesture_grip'){
        gripInFlight.current=false;
        if(m.ok===true&&!lossHeld.current&&!(task.current?.action==='gesture_hold'&&task.current.payload.tracking_lost===true)){lastGrip.current=sentPayload.closure===1?'fist':'open';setGripStatus(lastGrip.current==='open'?'OPEN acknowledged':'CLOSE acknowledged');}
        else if(m.ok===false)setGripStatus(`Gripper rejected: ${m.reason}`);
      }
      if(lastAction==='gesture_hold'){holdInFlight.current=false;if(m.ok===true&&sentPayload.tracking_lost===true){lastGrip.current=null;setGripStatus('Tracking hold · gripper paused');}}
      if(latestState.current?.mode==='ARMED'&&m.state.mode!=='ARMED'&&gestureEnabled.current){calibration.current=null;setCalibrated(false);setLastFault(old=>m.state.last_stop_reason==='Disarmed'&&old!=='None'?old:(m.state.last_stop_reason||m.state.reason));setGStatus('Disarmed · recalibrate');}
      if(m.state.tracking_suspended&&!latestState.current?.tracking_suspended){frozen.current=true;lastGrip.current=null;if(task.current?.action!=='gesture_hold')task.current=null;setGripStatus('Backend tracking hold');}
      latestState.current=m.state;gestureArmed.current=m.state.mode==='ARMED'&&m.state.control_mode==='gesture'&&calibration.current!==null&&!pending.current.some(a=>a==='disarm'||a==='estop');
      if(m.state.mode==='ESTOP'||m.state.mode==='FAULT')setLastFault(m.state.last_stop_reason||m.state.reason);
      if(m.state.mode==='ARMED'||m.ok===false)armIntent.current=false;
      setState(m.state);
      if(m.state.mode!=='ARMED'){setGTarget(null);gestureArmed.current=false;target.current=null;requested.current=null;task.current=null;setDesired(null);}
      if(m.ok===false){
        setNotice(m.reason);
        if(m.reason==='Session does not own control'){setLastFault(m.reason);ws.close();return;}
        const gestureCommand=['gesture_move','gesture_grip','gesture_hold','tracking'].includes(lastAction);
        // Only explicitly recoverable transient refusals may be retried. Never retry a stale motion.
        if(gestureCommand&&gestureArmed.current&&['Target rate limited','Stale or invalid snapshot','Tracking hold; fresh tracking required','Stale hand frame','Snapshot token mismatch'].includes(m.reason)){
          task.current={action:'gesture_hold',payload:{tracking_lost:true}};frozen.current=true;lastGrip.current=null;setGTarget(null);setLastFault(`Recovered refusal: ${m.reason}`);setGStatus('Transient refusal · holding');
        }else if(gestureCommand){
          task.current=null;calibration.current=null;setCalibrated(false);gestureArmed.current=false;if(!pending.current.includes('estop'))pending.current=['disarm'];setLastFault(m.reason);setGStatus(`Gesture rejected: ${m.reason} · recalibrate`);
        }
        if(m.reason!=='Target rate limited'){requested.current=null;target.current=null;setDesired(null);}
      }else if(m.type==='hello'||m.reason!=='Snapshot'&&m.reason!=='Target accepted')setNotice(m.reason??m.state.reason);
    }catch{closeReason='Invalid server response';setNotice(closeReason);setLastFault(old=>old==='None'?closeReason:old);ws.close();}};
    ws.onclose=()=>{if(alive){setExperimentToken('');gestureArmed.current=false;armIntent.current=false;latestState.current=null;calibration.current=null;setCalibrated(false);setConnection('Disconnected');setGTarget(null);setState(null);setDesired(null);setLastFault(old=>old==='None'?closeReason:old);frameTraces.current.clear();setRenderLatency(null);stabilizer.current.reset();setNotice(`${closeReason}. Reconnect and arm manually.`);}};
    ws.onerror=()=>{if(alive){closeReason='WebSocket transport error';setNotice(closeReason);}};
    const dispatch=()=>{
      if(!alive||!token||ws.readyState!==WebSocket.OPEN)return;
      const now=performance.now();
      // E-stop bypasses an outstanding ordinary ACK; server still authenticates it.
      if(pending.current[0]==='estop'){pending.current.shift();send('estop');return;}
      if(inflight){if(now-lastSend>800){closeReason='Server acknowledgement timed out';setNotice(closeReason);ws.close();}return;}
      const next=pending.current.shift();if(next){if(next==='arm'&&gestureEnabled.current&&(!armIntent.current||!calibration.current||!sample.current||now-sample.current.at>LOSS_HOLD_MS)){armIntent.current=false;setLastFault('Arm cancelled: fresh hand required');return;}send(next,undefined,next==='arm'?{control_mode:gestureEnabled.current?'gesture':'manual'}:undefined);return;}
      // Holds preempt tracking and motion. They cannot be delayed by a grip or target job.
      if(task.current?.action==='gesture_hold'){const job=task.current;task.current=null;setGTarget(null);if(gestureArmed.current)send(job.action,undefined,job.payload);return;}
      if(gestureArmed.current&&sample.current&&now-sample.current.at<=LOSS_HOLD_MS&&sample.current.at>lastTrackingFrame.current&&now-trackingAt.current>=80){trackingAt.current=now;lastTrackingFrame.current=sample.current.at;send('tracking',undefined,{frame_age_ms:now-sample.current.at});return;}
      const job=task.current;
      if(job?.frameAt!==undefined&&(!sample.current||now-job.frameAt>LOSS_HOLD_MS||!gestureArmed.current||(job.action==='gesture_grip'&&gripPoseRef.current!==(job.payload.closure===1?'fist':'open')))){task.current=null;if(job.action==='gesture_move')frozen.current=true;}
      else if(job){if(now-lastMotion<20)return;task.current=null;lastMotion=now;if(job.action==='gesture_move')setGTarget(job.payload.xyz as number[]);else if(job.action==='gesture_grip')setGTarget(null);send(job.action,undefined,{...job.payload,...(job.frameAt!==undefined?{frame_age_ms:now-job.frameAt}:{})});return;}
      if(now-lastPoll>=100){send('poll');return;}
      const t=target.current;if(t&&now-lastMotion>=20){target.current=null;send('target',t);return;}if(now-lastSend>=33)send('poll');
    };
    pump.current=dispatch;
    const timer=window.setInterval(dispatch,10);
    return()=>{alive=false;pump.current=()=>{};window.clearInterval(timer);ws.close();socket.current=null;pending.current=[];target.current=null;requested.current=null;task.current=null;};
  },[retry]);
  const invalidate=()=>{gripPoseRef.current='neutral';recoveryFrame.current=null;stabilizer.current.reset();calibration.current=null;setCalibrated(false);stableSince.current=0;stableAnchor.current=null;sample.current=null;lastValidAt.current=0;lastIdentity.current=null;lastObservedAt.current=0;recovering.current=null;lossHeld.current=false;lastGrip.current=null;setRoll(null);setGTarget(null);task.current=null;target.current=null;requested.current=null;if(gestureArmed.current||armIntent.current){if(!pending.current.includes('estop'))pending.current=['disarm'];armIntent.current=false;pump.current();}gestureArmed.current=false;};
  const onHandFrame=(r:HandLandmarkerResult|null,at:number,aspect:number)=>{
    const now=readFrameClock();
    if(r===null){invalidate();setLastFault('Camera stopped');setGStatus('Camera stopped · recalibrate and arm');return;}
    if(at<=lastObservedAt.current)return;lastObservedAt.current=at;
    if((gestureArmed.current||armIntent.current)&&lastValidAt.current&&now-lastValidAt.current>LOSS_DISARM_MS){invalidate();setLastFault('Tracking timeout');setGStatus('Tracking timeout · recalibrate and arm');return;}
    const matches=r.landmarks.map((_,i)=>i).filter(i=>r.handedness[i]?.[0]?.categoryName===selected.current);
    const index=matches.length===1?matches[0]:-1;
    const score=index>=0?(r.handedness[index]?.[0]?.score??0):0;
    const value=index>=0?sampleHand(r.landmarks[index],r.worldLandmarks?.[index],depthRef.current,aspect):null;
    let invalid= !value?'No unique valid selected hand':now-at>LOSS_HOLD_MS?'Frame too old':now-at<0?'Invalid capture time':'';
    const dual=schemeRef.current==='dual';
    const otherMatches=dual?r.landmarks.map((_,i)=>i).filter(i=>i!==index&&r.handedness[i]?.[0]?.categoryName===(selected.current==='Right'?'Left':'Right')&&(r.handedness[i]?.[0]?.score??0)>=.65):[];
    const other=otherMatches.length===1?otherMatches[0]:-1;
    const secondary=other>=0?sampleHand(r.landmarks[other],r.worldLandmarks?.[other],'legacy',aspect):null;
    const secondaryWorld=r.worldLandmarks?.[other];
    if(!invalid&&dual&&(!secondary||secondaryWorld?.length!==21||!secondaryWorld.every(p=>[p.x,p.y,p.z].every(Number.isFinite))))invalid='Second hand not reliably visible';
    const demand=dual?pinchPose(other>=0?r.worldLandmarks?.[other]:undefined):value?.pose??'neutral';
    const continuing=!!(value&&lastIdentity.current&&lastValidAt.current&&at-lastValidAt.current<=LOSS_DISARM_MS&&continuousHand(lastIdentity.current,value.position,at-lastValidAt.current));
    if(!invalid&&score<(continuing ? .45 : .75))invalid='Handedness uncertain';
    if(!invalid&&value&&lastIdentity.current&&lastValidAt.current&&at-lastValidAt.current<=LOSS_DISARM_MS&&!continuing){
      // A sudden position jump is a hold, not a disarm. Two consistent high-confidence
      // frames at the new location are required before rebasing, never a blind identity switch.
      if(!recovering.current||at-recovering.current.at>MAX_FRAME_AGE_MS||!continuousHand(recovering.current.position,value.position,at-recovering.current.at)){
        recovering.current={position:[...value.position],at};invalid='Hand position discontinuity';
      }
    }
    if(!invalid&&orientationEnabled.current&&!value?.orientation)invalid='Palm orientation ambiguous';
    if(invalid||!value){
      gripPoseRef.current='neutral';recoveryFrame.current=null;stabilizer.current.reset();
      stableSince.current=0;stableAnchor.current=null;sample.current=null;setPoseStatus(invalid||'Invalid hand');
      if(gestureArmed.current){
        if(!lossHeld.current){task.current={action:'gesture_hold',payload:{tracking_lost:true}};lossHeld.current=true;lastGrip.current=null;setGripStatus('Tracking hold · gripper paused');setLastFault(`Temporary hold: ${invalid}`);}
        frozen.current=true;candidate.current={pose:'neutral',since:at};pump.current();setGStatus(`Holding · ${invalid}`);
      }else if(armIntent.current||(calibration.current&&now-lastValidAt.current>LOSS_DISARM_MS))invalidate();
      return;
    }
    recovering.current=null;
    // After loss, require two new, consistent, confident frames before rebasing.
    if(lossHeld.current){
      const gate=recoveryFrame.current;
      if(score<.75){recoveryFrame.current=null;return;}
      if(!gate||at-gate.at>MAX_FRAME_AGE_MS||!continuousHand(gate.position,value.position,at-gate.at)){
        recoveryFrame.current={position:[...value.position],at};setGStatus('Holding · confirming fresh hand');return;
      }
      recoveryFrame.current=null;
    }
    gripPoseRef.current=demand;
    if(!stableAnchor.current||Math.hypot(...value.position.map((v,i)=>v-stableAnchor.current![i]))>.045){stableSince.current=now;stableAnchor.current=[...value.position];}
    sample.current={value,at};lastValidAt.current=at;lastIdentity.current=[...value.position];lossHeld.current=false;
    setPoseStatus(`${selected.current} · ${value.pose} · ${Math.round(score*100)}% label · ${value.extended}/4 extended · ${value.curled}/4 curled · ${Math.round(now-at)} ms old`);
    if(calibration.current)setRoll(deg(relativePalmRoll(calibration.current.roll,value.palmRoll)));
    setGStatus(dual?(value.pose==='fist'?'Steering clutch':'Two-hand tracking'):value.pose==='neutral'?'Position tracking':value.pose==='fist'?'Fist · close gripper':'Open hand · open gripper');
    const cal=calibration.current;if(!gestureEnabled.current||!gestureArmed.current||!cal||at<=lastFrameUsed.current)return;lastFrameUsed.current=at;
    if(candidate.current.pose!==demand){
      if(task.current?.action==='gesture_grip')task.current=null;
      candidate.current=advanceCandidate(candidate.current,demand,at);
    }
    // Freeze during discrete gestures. Once OPEN is acknowledged and physical jaws
    // are open, an open palm can also steer; a fist stays a clutch/hold.
    const jaws=latestState.current?.jaw_positions;
    const openComplete=lastGrip.current==='open'&&!!jaws&&jaws.length===2&&jaws.every(x=>x<=.003);
    if(demand==='open'&&openComplete)setGripStatus('OPEN acknowledged · jaws open');
    const gripping=dual
      ?value.pose==='fist'||(demand!=='neutral'&&demand!==lastGrip.current)||(demand==='open'&&!openComplete)||gripInFlight.current
      :value.pose==='fist'||(value.pose==='open'&&!openComplete)||gripInFlight.current;
    if(gripping){
      if(!frozen.current){frozen.current=true;task.current={action:'gesture_hold',payload:{}};pump.current();return;}
      if(gripReady(candidate.current,at,lastGrip.current)&&!task.current&&!gripInFlight.current&&!holdInFlight.current){
        task.current={action:'gesture_grip',payload:{closure:demand==='fist'?1:0},frameAt:at};setGripStatus(demand==='fist'?'Sending CLOSE':'Sending OPEN');pump.current();
      }else if(demand==='open'&&lastGrip.current==='open')setGripStatus('OPEN acknowledged · waiting for physical jaws');
      if(dual&&value.pose==='fist')setGStatus('Steering clutch · release to rebase');
      return;
    }
    if(frozen.current){
      if(task.current?.action==='gesture_grip')task.current=null;if(task.current||holdInFlight.current)return;
      const tcp=latestState.current?.tcp, q=latestState.current?.tcp_quat;if(!tcp||tcp.length!==3||(orientationEnabled.current&&(!q||!value.orientation)))return;
      stabilizer.current.reset();cal.anchor=[...value.position];cal.origin=[...tcp];cal.last=[...tcp];cal.handQ=value.orientation;cal.originQ=q??null;cal.lastQ=q??null;frozen.current=false;setGStatus('Motion tracking · rebased');return;
    }
    setGStatus(value.pose==='open'?'Open palm · motion tracking':orientationEnabled.current?'Position + orientation tracking':'Position tracking');
    if(now-lastGestureMove.current<40||task.current)return;lastGestureMove.current=now;
    const filtered=stabilizer.current.update(value.position,value.orientation,at);
    const next=mapTarget(cal.origin,cal.anchor,filtered.position,cal.last,sensitivity.current,depthRef.current==='corrected');
    const q=orientationEnabled.current&&cal.handQ&&cal.originQ&&cal.lastQ&&filtered.orientation?mapOrientation(cal.handQ,filtered.orientation,cal.originQ,cal.lastQ,wristRangeRef.current):null;
    if(Math.hypot(...next.map((v,i)=>v-cal.last[i]))<.001&&(!q||!cal.lastQ||quatAngle(q,cal.lastQ)<.005))return;
    cal.last=next;if(q)cal.lastQ=q;task.current={action:'gesture_move',payload:{xyz:next,...(q?{quat:q}:{})},frameAt:at};pump.current();
  };
  useEffect(()=>{const timer=window.setInterval(()=>{
    if(!gestureArmed.current&&!armIntent.current)return;
    const age=performance.now()-lastValidAt.current;
    if(!lastValidAt.current||age>LOSS_DISARM_MS){task.current=null;if(!pending.current.includes('estop'))pending.current=['disarm'];gestureArmed.current=false;armIntent.current=false;calibration.current=null;sample.current=null;setCalibrated(false);setGTarget(null);setLastFault('Tracking timeout · 600 ms');setGStatus('Tracking timeout · recalibrate and arm');pump.current();}
    else if(gestureArmed.current&&age>LOSS_HOLD_MS&&!lossHeld.current){sample.current=null;task.current={action:'gesture_hold',payload:{tracking_lost:true}};frozen.current=true;lossHeld.current=true;lastGrip.current=null;candidate.current={pose:'neutral',since:performance.now()};setLastFault('Camera frame stalled');setGStatus('Frame stalled · holding');pump.current();}
  },25);return()=>window.clearInterval(timer);},[]);
  const calibrate=()=>{
    const s=sample.current,t=latestState.current?.tcp,now=readFrameClock();
    if(connection!=='Online'||latestState.current?.mode!=='READY'){setCalNotice('Robot must be Online · READY. Press Reset if ESTOP.');return;}
    if(!s||now-s.at>LOSS_HOLD_MS){setCalNotice('No fresh selected hand. Start camera in Control and match the model hand label.');return;}
    if(!t||t.length!==3||!t.every(Number.isFinite)){setCalNotice('Robot TCP unavailable. Check backend connection.');return;}
    if(s.value.pose==='fist'){setCalNotice('Open or relax your hand before calibration.');return;}
    if(!stableSince.current||now-stableSince.current<300){setCalNotice('Hold your hand still for a moment, then press Calibrate again.');return;}
    const q=latestState.current?.tcp_quat;if(orientationEnabled.current&&(!q||!s.value.orientation)){setCalNotice('World palm orientation and TCP quaternion required. Try position-only.');return;}
    stabilizer.current.reset();calibration.current={anchor:[...s.value.position],origin:[...t],last:[...t],roll:s.value.palmRoll,handQ:s.value.orientation,originQ:q??null,lastQ:q??null};lastGrip.current=null;frozen.current=true;candidate.current={pose:'neutral',since:s.at};lastFrameUsed.current=0;lastGestureMove.current=0;lastTrackingFrame.current=0;setGripStatus('No gesture command');setCalibrated(true);setCalNotice('Calibration accepted. Press Arm; use relaxed or open palm to move.');
  };
  const onMotionRendered=(trace:MotionTrace)=>{
    const at=frameTraces.current.get(trace.seq);if(at===undefined)return;
    frameTraces.current.delete(trace.seq);const ms=performance.now()-at;if(ms<0||ms>1000)return;
    const values=renderSamples.current;values.push(ms);if(values.length>120)values.shift();
    if(performance.now()-lastLatencyUpdate.current>=250){lastLatencyUpdate.current=performance.now();const sorted=[...values].sort((a,b)=>a-b);setRenderLatency({last:ms,p95:sorted[Math.ceil(.95*sorted.length)-1],n:sorted.length});}
  };
  // Leaving the active browser tab is a deliberate safe disarm; no automatic resume.
  useEffect(()=>{const hidden=()=>{if(document.visibilityState==='hidden'&&socket.current?.readyState===WebSocket.OPEN){
    gestureArmed.current=false;armIntent.current=false;calibration.current=null;setCalibrated(false);target.current=null;task.current=null;requested.current=null;
    if(!pending.current.includes('estop'))pending.current=['disarm'];pump.current();
  }};document.addEventListener('visibilitychange',hidden);return()=>document.removeEventListener('visibilitychange',hidden);},[]);
  const armed=state?.mode==='ARMED'&&connection==='Online';
  const command=(a:Action)=>{if(a==='arm'&&gestureEnabled.current){if(armIntent.current||!calibration.current||!sample.current||readFrameClock()-sample.current.at>LOSS_HOLD_MS)return;armIntent.current=true;}if(a==='estop'||a==='disarm'||a==='reset'){calibration.current=null;setCalibrated(false);gestureArmed.current=false;armIntent.current=false;}if(a==='estop'||a==='disarm'){target.current=null;requested.current=null;task.current=null;setDesired(null);if(a==='estop'||!pending.current.includes('estop'))pending.current=[a];}else if(pending.current.length<4)pending.current.push(a);pump.current();};
  const change=(i:number,v:number)=>{if(!armed||gestureEnabled.current||!state?.joints)return;const values=[...(requested.current??state.target??state.joints)];values[i]=v;requested.current=values;target.current=values;setDesired(values);pump.current();};
  const joints=state?.joints??[];
  const sendTask=(action:Action,payload:Record<string,unknown>)=>{if(!armed||gestureEnabled.current)return;target.current=null;requested.current=null;setDesired(null);task.current={action,payload};pump.current();};
  const changeSection=(next:string)=>{
    if(next===section)return;
    if(armed||armIntent.current||pending.current.includes('arm'))command('disarm');
    invalidate();gestureEnabled.current=false;setGesture(false);setSection(next);
  };
  const signOut=async()=>{if(signingOut)return;command('disarm');invalidate();setSigningOut(true);try{await onSignOut();}finally{setSigningOut(false);}};
  const navGroups=[{title:'Operate',items:[{name:'Control',label:'Robot control',icon:SlidersHorizontal},{name:'Simulation',label:'Simulation',icon:Box}]},{title:'Analyze',items:[{name:'Experiments',label:'Experiments',icon:ChartNoAxesCombined},{name:'Camera',label:'Tracking lab',icon:Camera},{name:'Diagnostics',label:'Diagnostics',icon:Activity}]}];
  const displayName=navGroups.flatMap(g=>g.items).find(i=>i.name===section)?.label??section;
  const showJoints=section==='Control'||section==='Simulation';
  return <main className="workspace-shell" data-collapsed={collapsed}>
    <header className="workspace-header">
      <div className="workspace-header-left"><button type="button" className="workspace-toggle" aria-label={collapsed?'Expand sidebar':'Collapse sidebar'} onClick={()=>setCollapsed(c=>!c)}><PanelLeft size={19}/></button><button type="button" onClick={onExit} aria-label="KINETIQ home" title="Return to home" className="brand-link"><Brand/></button><span className="header-divider"/><span className="hidden text-xs text-white/45 sm:inline">Workspace / {displayName}</span></div>
      <div className="workspace-header-right"><span className="connection-pill" data-online={connection==='Online'}><i/>{connection}</span><span className="mode-pill" data-mode={state?.mode??'OFFLINE'}>{state?.mode??'OFFLINE'}</span><button className="estop-button" disabled={connection!=='Online'} onClick={()=>command('estop')}><ShieldAlert size={16}/>E-STOP</button></div>
    </header>
    {accountError&&<p role="alert" className="workspace-account-error">{accountError}</p>}
    <div className="workspace-body">
      <nav className="workspace-nav" aria-label="Workspace navigation">
        {navGroups.map(g=><div className="nav-group" key={g.title}><p className="nav-group-title">{g.title}</p>{g.items.map(({name,label,icon:Icon})=><button key={name} type="button" title={label} aria-label={label} aria-current={section===name?'page':undefined} className="nav-item" onClick={()=>changeSection(name)}><Icon size={18}/><span className="nav-label">{label}</span></button>)}</div>)}
        <div className="nav-spacer"/><div className="nav-group"><button type="button" className="nav-item" onClick={onExit} title="Home" aria-label="Home"><House size={18}/><span className="nav-label">Home</span></button><button type="button" className="nav-item" disabled={signingOut} onClick={()=>void signOut()} title="Sign out" aria-label="Sign out"><LogOut size={18}/><span className="nav-label">{signingOut?'Signing out…':'Sign out'}</span></button></div><div className="nav-account" title={user.username}><div className="account-avatar">{user.username.slice(0,2).toUpperCase()}</div><div className="account-text"><strong>{user.username}</strong><small>Local operator</small></div></div>
      </nav>
      <div className="workspace-content">
        <div className="workspace-main-heading"><div><h1>{displayName}</h1><p>{section==='Control'?'UR5e · Live teleoperation':section==='Simulation'?'UR5e · Manual simulation':section==='Camera'?'Camera performance & depth calibration':section==='Experiments'?'Recorded pick & place trials':'Runtime health & safety events'}</p></div><div className="flex gap-2"><span className="stat-pill">WS RTT {rtt===null?'—':rtt.toFixed(1)+' ms'}</span><span className="stat-pill">250 Hz physics target</span></div></div>
        <div className="workspace-content-grid" data-single={!showJoints}>
        <section className="min-w-0 space-y-4">
        {section==='Control'&&<div className="control-mode-card rounded-xl border p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3"><h2 className="font-semibold">Control mode</h2><div className="teleop-actions">{['Manual','Gesture'].map(label=><button key={label} className="teleop-action" disabled={armed} aria-pressed={gesture===(label==='Gesture')} onClick={()=>{if(armIntent.current||gesture===(label==='Gesture'))return;invalidate();gestureEnabled.current=label==='Gesture';setGesture(gestureEnabled.current);}}>{label}</button>)}</div></div>
          {gesture&&<>
          <div className="flex flex-wrap items-center gap-3 text-xs">
            <label>Control <select aria-label="Gesture scheme" disabled={armed} value={scheme} onChange={e=>{if(armIntent.current)return;invalidate();schemeRef.current=e.target.value as 'single'|'dual';setScheme(schemeRef.current);}}><option value="single">Single hand (open / fist)</option><option value="dual">Two hands (steer / pinch)</option></select></label>
            <label>Steering hand <select aria-label="Steering hand" disabled={armed} value={hand} onChange={e=>{if(armIntent.current)return;invalidate();selected.current=e.target.value;setHand(e.target.value);}}><option>Right</option><option>Left</option></select></label>
            <label>Depth <select aria-label="Depth algorithm" disabled={armed} value={depthMode} onChange={e=>{if(armIntent.current)return;invalidate();depthRef.current=e.target.value as DepthMode;setDepthMode(depthRef.current);}}><option value="corrected">Tilt compensated</option><option value="legacy">Phase 9 baseline</option></select></label>
          </div>
          <details className="teleop-help"><summary>Gesture guide</summary><p className="text-xs leading-5 text-white/65">{scheme==='dual'?'Show both hands. Move the steering hand; make a fist to clutch and re-center. Pinch thumb and index on the other hand to close; separate them to open.':'Relax or open your hand to steer. Make a fist to close and hold; open to release. Wait for the jaws to open before steering.'} Brief tracking loss holds; sustained loss disarms.</p></details>
          <div className="flex flex-wrap items-center gap-3">
            <button className="primary-button" disabled={armed||state?.mode!=='READY'} onClick={calibrate}><ScanLine size={15}/> Calibrate hand</button><span className="text-xs font-medium text-violet-200">{calibrated?'Calibrated':'Not calibrated'} · {gStatus}</span>
          </div><p className="text-xs text-white/65" role="status">{calNotice}</p>
          <div className="flex flex-wrap items-center gap-x-6 gap-y-2 border-t border-white/10 pt-3 text-xs">
            <label className="flex items-center gap-2">Sensitivity <input aria-label="Gesture sensitivity" type="range" min="0.5" max="2" step="0.1" value={gain} disabled={armed} onChange={e=>{sensitivity.current=Number(e.target.value);setGain(sensitivity.current);}}/> {gain.toFixed(1)}×</label>
            <label className="flex items-center gap-2"><input type="checkbox" checked={orientation} disabled={armed} onChange={e=>{if(armIntent.current)return;invalidate();orientationEnabled.current=e.target.checked;setOrientation(e.target.checked);}}/> Wrist orientation (6D IK)</label>
            {orientation&&<label>Wrist range <select aria-label="Wrist range" disabled={armed} value={wristRange} onChange={e=>{if(armIntent.current)return;invalidate();wristRangeRef.current=Number(e.target.value);setWristRange(wristRangeRef.current);}}>{[30,45,60].map(n=><option key={n} value={n}>{n}°</option>)}</select></label>}
          </div>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs"><p className="text-teal-200">{poseStatus}</p><p className="text-white/65">Grip: {gripStatus}</p></div>{lastFault!=='None'&&<p className="text-xs text-amber-200">Last hold / fault: {lastFault}</p>}
          </>}
        </div>}
  <div className={gesture&&section==='Control'?'gesture-stage grid gap-3 xl:grid-cols-2':''}>
  {showJoints&&<div><RobotViewer poses={state?.visual_poses} extras={state?.extra_poses} tcp={state?.tcp} commit={state?.commit} motionTrace={state?.motion_trace} onMotionRendered={onMotionRendered} goal={experimentGoal}/><p className="mt-2 text-xs text-white/40">Compiled UR5e visual meshes · authoritative physics transforms</p></div>}
  {gesture&&section==='Control'&&<HandLab key={scheme} onFrame={onHandFrame} dualRequired={scheme==='dual'}/>}</div>
  {['Control','Simulation','Experiments'].includes(section)&&<ExperimentPanel token={connection==='Online'?experimentToken:''} mode={state?.mode??'OFFLINE'} observation={state?.object_observation} history={section==='Experiments'} onGoal={setExperimentGoal}/>}
  {section==='Camera'?<HandLab key='benchmark' benchmark/>:section==='Diagnostics'?<><FoundationStatus/><div className="rounded-xl border border-white/10 p-4 space-y-2 text-xs"><h2 className="text-base font-semibold">Runtime diagnostics · bounded window</h2><p>Physics steps / last second (armed): {state?.runtime?.physics_steps_last_second??'—'}</p><p>Step p95: {state?.runtime?.step_ms?.p95.toFixed(2)??'—'} ms · Scheduling p99: {state?.runtime?.lateness_ms?.p99.toFixed(2)??'—'} ms</p><p>IK p95: {state?.runtime?.ik_ms?.p95.toFixed(2)??'—'} ms · Queue p95: {state?.runtime?.queue_ms?.p95.toFixed(2)??'—'} ms</p><p>Rejected IK: {state?.runtime?.counts?.ik_rejected??0} · Superseded jobs: {state?.runtime?.counts?.superseded_jobs??0}</p><p>Observed motion traces / accepted gesture IK requests: {state?.runtime?.counts?.motion_observed??0} / {state?.runtime?.counts?.gesture_ik_accepted??0} (not a success rate)</p><p>Recent events (service session):</p>{state?.runtime?.events?.slice(-8).reverse().map((event,i)=><p key={i} className="text-white/70">{new Date(event.utc*1000).toLocaleTimeString()} · {event.kind} · {event.reason}</p>)}</div></>:<div className="grid grid-cols-2 gap-3 sm:grid-cols-4">{[['Sim time',`${(state?.sim_time??0).toFixed(2)} s`],['Steps',state?.steps??0],['Contacts',state?.contacts??0],['Overruns',state?.overruns??0]].map(([k,v])=><div key={k} className="rounded-xl border border-white/10 bg-white/[.03] p-4"><p className="text-xs text-white/40">{k}</p><p className="mt-2 font-mono text-xl">{v}</p></div>)}</div>}

  <div className="rounded-xl border border-white/10 p-4 text-sm" aria-live="polite"><p className="text-violet-200">{state?.reason??notice}</p><p className="mt-1 text-xs text-white/50">{notice}</p>{connection==='Disconnected'&&<button className={`${btn} mt-3`} onClick={()=>{setConnection('Connecting');setRetry(n=>n+1);}}>Reconnect</button>}</div></section>
  {showJoints&&<aside className="robot-side rounded-xl p-4"><h2 className="font-semibold">{gesture?"Operator controls":"Joint commands"}</h2><p className="mt-1 text-xs text-white/40">{gesture?"Gesture-controlled UR5e":"Degrees · simulated joints only"}</p><p className="mt-2 text-xs text-violet-200">{connection!=='Online'?'Connect first':state?.mode!=='READY'?`Robot: ${state?.mode??'OFFLINE'}`:gesture&&!calibrated?'Arm locked: calibrate hand first':'Ready to arm'}</p><div className="mt-4 grid grid-cols-2 gap-2"><button className={`${btn} bg-violet-500/20`} disabled={state?.mode!=='READY'||state?.reset_pending||connection!=='Online'||(gesture&&!calibrated)} onClick={()=>command('arm')}>Arm</button><button className={btn} disabled={!armed} onClick={()=>command('disarm')}>Disarm</button><button className={btn} disabled={!armed||gesture} onClick={()=>{requested.current=null;setDesired(null);target.current=null;command('home');}}>Plan home</button><button className={btn} disabled={connection!=='Online'||!state||state.reset_pending||!['READY','ESTOP'].includes(state.mode)} onClick={()=>command('reset')}>{state?.reset_pending?'Resetting…':'Reset'}</button></div><p className="mt-2 text-xs text-white/65">Reset: {state?.reset_status??'—'}</p><p className="mt-1 text-xs text-white/65">Plan: {state?.plan_status??'—'}</p><p className="mt-1 min-h-8 text-xs text-amber-200">{notice}</p>{state?.last_stop_reason&&<p className="mt-1 text-xs text-red-300">Last stop: {state.last_stop_reason}</p>}{!!state?.last_collision_pairs?.length&&<p className="mt-1 text-xs text-red-300">Last contact: {state.last_collision_pairs.map(p=>p.join(' × ')).join('; ')}</p>}
  {!gesture&&<div className="mt-5 space-y-3">{Array.from({length:6},(_,i)=>{const actual=joints[i]??0;const wanted=desired?.[i]??state?.target?.[i]??actual;return <label key={i} className="block"><div className="flex justify-between text-xs"><span className="font-semibold text-white/80">J{i+1}</span><span className="font-mono text-violet-200">{deg(actual).toFixed(1)}° <span className="text-white/35">→ {deg(wanted).toFixed(1)}°</span></span></div><input aria-label={`Joint ${i+1} target degrees`} className="mt-2 w-full accent-violet-400" type="range" min={deg(state?.low?.[i]??-Math.PI)} max={deg(state?.high?.[i]??Math.PI)} step="0.5" value={deg(wanted)} disabled={!armed||gesture} onChange={e=>change(i,rad(Number(e.target.value)))}/><p className="text-[10px] text-white/40">Velocity {(state?.velocities?.[i]??0).toFixed(3)} rad/s</p></label>;})}</div>}<div className="mt-5 space-y-3 border-t border-white/10 pt-4"><h3 className="font-semibold">Cartesian TCP · meters</h3><p className="font-mono text-xs text-violet-200">{state?.tcp?.map(v=>v.toFixed(3)).join(' / ')??'—'}</p>{!gesture&&<><div className="grid grid-cols-3 gap-2">{['X','Y','Z'].map((axis,i)=><label key={axis} className="text-xs">{axis}<input className="mt-1 w-full rounded bg-white/10 p-2" type="number" step="0.01" value={xyz[i]} onChange={e=>setXYZ(old=>old.map((v,j)=>j===i?e.target.value:v))}/></label>)}</div><button className={btn} disabled={!state?.tcp} onClick={()=>setXYZ(state!.tcp!.map(v=>v.toFixed(4)))}>Use current TCP</button><button className={btn} disabled={!armed||gesture||xyz.some(v=>!v.trim()||!Number.isFinite(Number(v)))} onClick={()=>sendTask('cartesian',{xyz:xyz.map(Number)})}>Move TCP</button><button className={btn} disabled={!armed||gesture||xyz.some(v=>!v.trim()||!Number.isFinite(Number(v)))} onClick={()=>sendTask('cartesian_path',{xyz:xyz.map(Number)})}>Plan TCP path</button></>}<p className="text-xs text-white/60">{state?.ik_status}</p><p className="min-h-8 text-xs tabular-nums text-white/55">Last IK solve: {state?.ik_solve_ms===undefined?'—':`${state.ik_solve_ms.toFixed(2)} ms`} · snapshot age at send: {state?.state_age_ms===undefined?'—':`${state.state_age_ms.toFixed(1)} ms`}</p>{gesture&&<div className="text-xs text-white/65"><p>Tracking: {state?.tracking_suspended?"Backend hold":gStatus}</p><p>Palm roll: {roll===null?"—":roll.toFixed(1)+"°"}</p><p>Last sent TCP: {gTarget?.map(v=>v.toFixed(3)).join(' / ')??'—'}</p><p>Requested-to-actual distance: {gTarget&&state?.tcp?`${(Math.hypot(...gTarget.map((v,i)=>v-state.tcp![i]))*1000).toFixed(1)} mm`:'—'}</p></div>}<p className="min-h-10 text-xs tabular-nums text-white/55">Observed capture → rendered joint motion: {connection==='Online'&&renderLatency?`${renderLatency.last.toFixed(0)} ms · p95 ${renderLatency.p95.toFixed(0)} ms (n=${renderLatency.n})`:'—'}. Sampled moving IK commands only; not display scanout.</p><p className="text-xs text-white/55">Orientation residual (last IK): {state?.orientation_error_deg==null?'—':`${state.orientation_error_deg.toFixed(1)}°`}</p><h3 className="font-semibold">Physical gripper</h3><p className="text-xs text-white/55">Accepted closure: {state?.grip_target==null?'—':state.grip_target===0?'OPEN':state.grip_target===1?'CLOSE':state.grip_target.toFixed(2)}</p>{!gesture&&<div className="flex gap-2"><button className={btn} disabled={!armed||gesture} onClick={()=>sendTask('gripper',{closure:0})}>Open</button><button className={btn} disabled={!armed||gesture} onClick={()=>sendTask('gripper',{closure:1})}>Close</button></div>}<p className="text-xs text-white/60">Jaw travel: {state?.jaw_positions?.map(v=>(v*1000).toFixed(1)).join(' / ')??'—'} mm</p><p className="text-xs text-red-300">{state?.collision_pairs?.map(p=>p.join(' × ')).join('; ')}</p></div><p className="mt-5 text-xs leading-5 text-white/45">E-stop pauses simulated physics. Reset never arms. Disconnect requires explicit re-arm. Not a hardware safety controller.</p></aside>}</div></div></div></main>;
}
