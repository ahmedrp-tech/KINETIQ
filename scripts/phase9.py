"""Release preflight and read-only trial summary. No camera access or robot commands."""
from pathlib import Path
import hashlib, json, sqlite3, sys, platform, datetime
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'services/backend'))
from app.task_layout import LAYOUT_ID

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def check(root):
    public=root/'apps/web/public'
    pin=json.loads((root/'vendor/menagerie.lock.json').read_text(encoding='utf-8-sig'))
    manifest=json.loads((public/'robot/manifest.json').read_text())
    if pin['commit']!=manifest['commit'] or digest(public/'robot/ur5e.glb')!=manifest['glb_sha256']:
        raise ValueError('Model/GLB integrity mismatch. Regenerate from the pinned model.')
    for name in ('hand_landmarker.task','wasm/vision_wasm_internal.wasm','wasm/vision_wasm_nosimd_internal.wasm','wasm/vision_wasm_internal.js','wasm/vision_wasm_nosimd_internal.js'):
        path=public/'vision'/name
        if not path.is_file() or path.stat().st_size<1024: raise ValueError('Incomplete asset '+name)
    if (public/'vision/hand_landmarker.task').stat().st_size<1000000: raise ValueError('Hand model truncated')
    return {'commit':pin['commit'],'glb':manifest['glb_sha256'],'hand_model':digest(public/'vision/hand_landmarker.task'),'npm_lock':digest(root/'package-lock.json')}

def campaign(db):
    rows=[]
    if db.exists():
        con=sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)
        try:
            if con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='phase8_experiments'").fetchone():
                for ident,status,summary in con.execute("SELECT id,status,summary FROM phase8_experiments WHERE scenario='pick_place' AND status!='recording' ORDER BY started DESC,rowid DESC"):
                    s=json.loads(summary)
                    if s.get('layout_id')!=LAYOUT_ID: continue
                    if not s.get('ever_armed') and status not in ('error','interrupted'): continue
                    rows.append({'id':ident,'status':status,'success':status=='complete' and bool(s.get('success'))})
                    if len(rows)==10: break
        finally: con.close()
    count=sum(r['success'] for r in rows)
    return {'layout':LAYOUT_ID,'attempts':len(rows),'successes':count,'meets_9_of_10':count>=9 if len(rows)==10 else None,'trials':rows[::-1]}

if __name__=='__main__':
    command=sys.argv[1] if len(sys.argv)==2 else ''
    if command not in ('check','report'): raise SystemExit('Use check or report')
    result=check(ROOT)
    if command=='report':
        result.update(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),python=platform.python_version(),
                      build=(ROOT/'apps/web/.next/BUILD_ID').read_text().strip(),pickup=campaign(ROOT/'data/kinetiq.db'))
        folder=ROOT/'reports/phase9';folder.mkdir(exist_ok=True,parents=True)
        (folder/'release.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
