export function apiURL(path:string){
 const host=typeof window!=='undefined'&&window.location.hostname==='localhost'?'localhost':'127.0.0.1';
 return 'http://'+host+':8000'+path;
}
export function wsURL(path:string){return apiURL(path).replace(/^http:/,'ws:');}
export async function authRequest<T>(path:string,body?:object):Promise<T>{
 const r=await fetch(apiURL('/api/auth'+path),{credentials:'include',cache:'no-store',signal:AbortSignal.timeout(8000),...(body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})});
 if(!r.ok){const data=await r.json().catch(()=>null);throw Error(typeof data?.detail==='string'?data.detail:'Authentication unavailable ('+r.status+')');}
 return r.json();
}
