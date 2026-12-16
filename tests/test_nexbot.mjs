import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import ts from 'typescript';

const source = fs.readFileSync(new URL('../apps/web/src/features/landing/nexbot.ts', import.meta.url), 'utf8');
const { outputText } = ts.transpileModule(source, {compilerOptions: {
  target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext,
}});
const {mountNexbot,NEXBOT_SCENE} = await import('data:text/javascript;base64,'+Buffer.from(outputText).toString('base64'));
const flush = () => new Promise(resolve => setImmediate(resolve));

function harness({reduced=false, failure=false, pending=false}={}) {
  const media=new EventTarget();media.matches=reduced;
  const doc=new EventTarget();doc.hidden=false;
  let timer, rafID=0, observer;
  const frames=new Map();
  globalThis.window={
    matchMedia:()=>media,
    setTimeout:callback=>{timer=callback;return 1;},
    clearTimeout:()=>{timer=undefined;},
    requestAnimationFrame:cb=>{frames.set(++rafID,cb);return rafID;},
    cancelAnimationFrame:id=>frames.delete(id)
  };
  globalThis.document=doc;
  globalThis.ResizeObserver=class {
    constructor(cb){this.callback=cb;observer=this;}
    observe(){this.active=true;}
    disconnect(){this.active=false;}
  };
  const stage={dataset:{},getBoundingClientRect:()=>({width:800,height:900})};
  const canvas=new EventTarget();
  const calls=[];
  let resolveLoad;
  class Application {
    constructor(c){assert.equal(c,canvas);calls.push('create');}
    load(url,_variables,options){
      assert.equal(url,NEXBOT_SCENE);assert.equal(options.credentials,'omit');
      calls.push('load');
      if(failure)return Promise.reject(new Error('offline'));
      if(pending)return new Promise(resolve=>{resolveLoad=resolve;});
      return Promise.resolve();
    }
    setGlobalEvents(global){assert.equal(global,true);calls.push('global');}
    setSize(w,h){assert.equal(w,800);assert.equal(h,900);calls.push('size');}
    dispose(){calls.push('dispose');}
    stop(){calls.push('stop');}
    play(){calls.push('play');}
  }
  const loader=async()=>({Application});
  return {stage,canvas,doc,media,calls,loader,
    get observer(){return observer;},
    tick(){const batch=[...frames.values()];frames.clear();batch.forEach(cb=>cb());},
    expire(){timer?.();},finish(){resolveLoad?.();}
  };
}

test('native scene appears only after load and two paint frames; global events, visibility, cleanup',async()=>{
  const h=harness(), dispose=mountNexbot(h.stage,h.canvas,h.loader);
  assert.equal(h.stage.dataset.scene,'loading');
  await flush();
  assert.equal(h.stage.dataset.scene,'loading');
  h.tick();assert.equal(h.stage.dataset.scene,'loading');
  h.tick();assert.equal(h.stage.dataset.scene,'ready');
  assert.deepEqual(h.calls,['create','load','global','size','play']);
  h.doc.hidden=true;h.doc.dispatchEvent(new Event('visibilitychange'));
  assert.equal(h.calls.at(-1),'stop');
  dispose();assert.equal(h.calls.at(-1),'dispose');assert.equal(h.observer.active,false);
});

test('failed fetch and context loss leave the static poster',async()=>{
  const h=harness({failure:true}), dispose=mountNexbot(h.stage,h.canvas,h.loader);
  await flush();assert.equal(h.stage.dataset.scene,'still');assert.equal(h.calls.at(-1),'dispose');dispose();
  const h2=harness(), dispose2=mountNexbot(h2.stage,h2.canvas,h2.loader);
  await flush();h2.tick();h2.tick();
  h2.canvas.dispatchEvent(new Event('webglcontextlost',{cancelable:true}));
  assert.equal(h2.stage.dataset.scene,'still');assert.equal(h2.calls.at(-1),'dispose');dispose2();
});

test('late scene resolution after timeout or navigation cannot make a removed scene ready',async()=>{
  const h=harness({pending:true}),dispose=mountNexbot(h.stage,h.canvas,h.loader);
  await flush();h.expire();h.finish();await flush();h.tick();h.tick();
  assert.equal(h.stage.dataset.scene,'still');assert.equal(h.calls.at(-1),'dispose');dispose();
  const h2=harness({pending:true}),dispose2=mountNexbot(h2.stage,h2.canvas,h2.loader);
  await flush();dispose2();h2.finish();await flush();h2.tick();h2.tick();
  assert.equal(h2.calls.at(-1),'dispose');assert.notEqual(h2.stage.dataset.scene,'ready');
});

test('reduced motion uses the real local poster without loading Spline',async()=>{
  const h=harness({reduced:true}),dispose=mountNexbot(h.stage,h.canvas,h.loader);
  await flush();assert.equal(h.stage.dataset.scene,'still');assert.deepEqual(h.calls,[]);dispose();
});
