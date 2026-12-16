"use client";
import {lazy,Suspense,useEffect,useState,useRef} from 'react';
import {ArrowLeft,ArrowRight,LockKeyhole,Eye,EyeOff,RefreshCw} from 'lucide-react';
import {Brand} from '@/components/brand';
import {authRequest} from '@/lib/local-api';
import {NEXBOT_SOURCE} from '../landing/nexbot';
export type User={username:string};
type Status={configured:boolean;user:User|null};
const Workspace=lazy(()=>import('@/features/control/workspace').then(m=>({default:m.Workspace})));

export function AuthGate({onExit}:{onExit:()=>void}){
 const [status,setStatus]=useState<Status|null>(null),[error,setError]=useState(''),[retry,setRetry]=useState(0);
 const [username,setUsername]=useState(''),[password,setPassword]=useState(''),[visible,setVisible]=useState(false),[busy,setBusy]=useState(false);
 const alive=useRef(true),generation=useRef(0),mutating=useRef(false),credits=useRef<HTMLDialogElement>(null);
 useEffect(()=>{alive.current=true;return()=>{alive.current=false;};},[]);
 useEffect(()=>{
  let active=true;
  const read=async()=>{if(mutating.current)return;const id=++generation.current;try{const data=await authRequest<Status>('/status');if(active&&id===generation.current){setStatus(data);setError(old=>old.startsWith('Cannot reach local authentication service')?'':old);}}catch{if(active&&id===generation.current)setError('Cannot reach local authentication service. Start KINETIQ and retry.');}};
  void read();const timer=setInterval(()=>void read(),15000);
  return()=>{active=false;clearInterval(timer);};
 },[retry]);
 const submit=async(e:React.FormEvent)=>{
  e.preventDefault();if(busy||!status||mutating.current)return;mutating.current=true;++generation.current;setBusy(true);setError('');
  try{const data=await authRequest<Status>(status.configured?'/login':'/register',{username,password});if(alive.current){setPassword('');setVisible(false);setStatus(data);}}
  catch(e){if(alive.current)setError(e instanceof Error?e.message:'Sign in failed');}
  finally{mutating.current=false;if(alive.current)setBusy(false);}
 };
 const signOut=async()=>{
  if(mutating.current)return;mutating.current=true;++generation.current;setError('');
  try{await authRequest('/logout',{});if(alive.current){setStatus({configured:true,user:null});setPassword('');}}
  catch(e){if(alive.current)setError(e instanceof Error?e.message:'Sign out failed. Retry.');}
  finally{mutating.current=false;}
 };
 if(status?.user)return <Suspense fallback={<main className="labWait" role="status">Opening workspace…</main>}><Workspace user={status.user} onExit={onExit} onSignOut={signOut} accountError={error}/></Suspense>;
 return <main className="auth-screen">
  <section className="auth-visual"><button className="brand-link" onClick={onExit} aria-label="KINETIQ home"><Brand/></button>
   <div className="auth-portrait" role="img" aria-label="KINETIQ NEXBOT robot"/>
   <div className="auth-art-copy"><h1>Motion.<br/><span>Translated.</span></h1><p>Your local robotics workspace.</p><button type="button" className="auth-credits-trigger" onClick={()=>credits.current?.showModal()}>Credits</button><dialog ref={credits} className="auth-credits" aria-label="Credits"><h3>Robot scene credits</h3><p><a href={NEXBOT_SOURCE} target="_blank" rel="noreferrer">NEXBOT by aximoris</a> · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noreferrer">CC BY 4.0</a></p><button className="outline-button" type="button" onClick={()=>credits.current?.close()}>Close</button></dialog></div>
  </section>
  <section className="auth-form-side">
   <button className="home-link" onClick={onExit}><ArrowLeft size={16}/> Back to home</button>
   <div className="auth-form-wrap">
    <span className="auth-lock"><LockKeyhole size={25}/></span>
    {!status?<><h2>Connecting</h2><p>Checking the local operator account.</p>{error&&<p role="alert" className="auth-error">{error}</p>}<button className="primary-button" onClick={()=>{setError('');setRetry(n=>n+1);}}><RefreshCw size={15}/> Retry</button></>:<>
     <h2>{status.configured?'Welcome back':'Create your account'}</h2>
     <p>{status.configured?'Sign in to your KINETIQ workspace.':'Set up the local operator account on this device.'}</p>
     <form onSubmit={submit}>
      <label htmlFor="username">Username</label><input id="username" autoComplete="username" value={username} onChange={e=>setUsername(e.target.value)} required minLength={3} maxLength={40} pattern="[A-Za-z0-9_.\-]+" placeholder="Your username"/>
      <label htmlFor="password">Password</label><div className="password-field"><input id="password" value={password} onChange={e=>setPassword(e.target.value)} type={visible?'text':'password'} required minLength={8} maxLength={128} autoComplete={status.configured?'current-password':'new-password'} placeholder={status.configured?'Enter your password':'At least 8 characters'}/><button type="button" aria-label={visible?'Hide password':'Show password'} onClick={()=>setVisible(x=>!x)}>{visible?<EyeOff size={18}/>:<Eye size={18}/>}</button></div>
      {error&&<p role="alert" className="auth-error">{error}</p>}
      <button className="auth-submit" disabled={busy} type="submit">{busy?'Please wait…':status.configured?'Sign in':'Create account'}<ArrowRight size={18}/></button>
     </form>
    </>}
    <p className="auth-foot"><LockKeyhole size={14}/> Local account · no cloud sign-in</p>
   </div>
  </section>
 </main>;
}
