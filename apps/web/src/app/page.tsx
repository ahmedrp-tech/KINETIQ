"use client";
import {useCallback,useEffect,useRef,useState} from 'react';
import {ArrowUpRight} from 'lucide-react';
import {mountNexbot,NEXBOT_SOURCE} from '@/features/landing/nexbot';
import './entry.css';

import {AuthGate} from '@/features/auth/gate';
import {Brand} from '@/components/brand';

function Entry({launch}:{launch:()=>void}){
  const portrait=useRef<HTMLDivElement>(null);
  const canvas=useRef<HTMLCanvasElement>(null);
  const credits=useRef<HTMLDialogElement>(null);
  const [leaving,setLeaving]=useState(false);
  useEffect(()=>{
    if(!portrait.current||!canvas.current)return;
    return mountNexbot(portrait.current,canvas.current);
  },[]);
  useEffect(()=>{
    if(!leaving)return;
    const timer=window.setTimeout(launch,window.matchMedia('(prefers-reduced-motion: reduce)').matches?0:340);
    return ()=>window.clearTimeout(timer);
  },[leaving,launch]);
  return <main className={'entry'+(leaving?' leaving':'')}>
    <header><strong><Brand/></strong></header>
    <div className="portrait" ref={portrait} data-scene="still" role="img" aria-label="NEXBOT interactive humanoid robot">
      <div className="portrait-still" aria-hidden="true"/>
      <canvas ref={canvas} className="nexbot-canvas" aria-hidden="true"/>
    </div>
    <section>
      <h1>Motion.<br/><em>Translated.</em></h1>
      <p className="pitch">Control a robotic arm with your hand.<br className="desktop-break"/> Experience motion in real time.</p>
      <button className="enter" disabled={leaving} onClick={()=>setLeaving(true)}>Launch experience <ArrowUpRight size={20} aria-hidden="true"/></button>
    </section>
    <footer className="scene-credit">
      <button type="button" className="credits-trigger" aria-haspopup="dialog" onClick={()=>credits.current?.showModal()}>Credits</button>
      <dialog ref={credits} className="credits-dialog" aria-labelledby="credits-title">
        <div className="credits-heading">
          <h2 id="credits-title">Credits</h2>
          <button type="button" className="credits-close" onClick={()=>credits.current?.close()} aria-label="Close credits">Close</button>
        </div>
        <p><a href={NEXBOT_SOURCE} target="_blank" rel="noreferrer">NEXBOT by aximoris</a></p>
        <p>Licensed under <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noreferrer">CC BY 4.0</a>.</p>
        <p className="credits-note">Original Spline scene embedded in KINETIQ; the offline preview is a cropped still.</p>
      </dialog>
    </footer>
  </main>;
}
export default function HomePage(){
  const [open,setOpen]=useState(false);
  const launch=useCallback(()=>setOpen(true),[]);
  const goHome=useCallback(()=>setOpen(false),[]);
  return open?<AuthGate onExit={goHome}/>:<Entry launch={launch}/>;
}
