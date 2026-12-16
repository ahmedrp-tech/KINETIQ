"""Export compiled MuJoCo visual meshes, without reinterpreting source OBJ axes."""
import hashlib
import json
import struct
import subprocess
from pathlib import Path
import numpy as np
import mujoco

ROOT = Path(__file__).resolve().parents[1]

def visual_ids(model):
    return [i for i in range(model.ngeom) if model.geom_type[i] == mujoco.mjtGeom.mjGEOM_MESH and model.geom_group[i] == 2 and model.geom_bodyid[i] != 0]

def export(model, commit):
    blob = bytearray()
    doc = {'asset': {'version': '2.0', 'generator': 'KINETIQ compiled MJCF exporter'}, 'scene': 0, 'scenes': [{'nodes': []}], 'nodes': [], 'meshes': [], 'materials': [], 'accessors': [], 'bufferViews': []}
    def accessor(array, component, kind, target):
        while len(blob)%4: blob.append(0)
        offset=len(blob); raw=array.tobytes(); blob.extend(raw)
        view=len(doc['bufferViews']); doc['bufferViews'].append({'buffer':0,'byteOffset':offset,'byteLength':len(raw),'target':target})
        item={'bufferView':view,'componentType':component,'count':len(array),'type':kind}
        if kind=='VEC3': item.update(min=array.min(0).tolist(),max=array.max(0).tolist())
        doc['accessors'].append(item); return len(doc['accessors'])-1
    manifest={'schema':1,'commit':commit,'coordinate_system':'MuJoCo Z-up; viewer root rotates -90deg X','geoms':[]}
    for i in visual_ids(model):
        mesh=int(model.geom_dataid[i]); va=int(model.mesh_vertadr[mesh]); vn=int(model.mesh_vertnum[mesh]); fa=int(model.mesh_faceadr[mesh]); fn=int(model.mesh_facenum[mesh])
        verts=np.asarray(model.mesh_vert[va:va+vn],dtype='<f4'); faces=np.asarray(model.mesh_face[fa:fa+fn],dtype='<u4').reshape(-1,3)
        if not len(verts) or not len(faces) or faces.max()>=len(verts) or not np.isfinite(verts).all(): raise ValueError(f'Invalid mesh {mesh}')
        pos=accessor(verts,5126,'VEC3',34962); idx=accessor(faces.flatten(),5125,'SCALAR',34963)
        mid=int(model.geom_matid[i]); rgba=(model.mat_rgba[mid] if mid>=0 else model.geom_rgba[i]).tolist()
        mat=len(doc['materials']); doc['materials'].append({'pbrMetallicRoughness':{'baseColorFactor':rgba,'metallicFactor':.25,'roughnessFactor':.38}})
        name=f'geom_{i}'; node=len(doc['nodes']); doc['nodes'].append({'name':name,'mesh':node}); doc['meshes'].append({'primitives':[{'attributes':{'POSITION':pos},'indices':idx,'material':mat}]}); doc['scenes'][0]['nodes'].append(node)
        manifest['geoms'].append({'id':i,'node':name,'body':int(model.geom_bodyid[i]),'local_pos':model.geom_pos[i].tolist(),'local_quat_wxyz':model.geom_quat[i].tolist()})
    if not manifest['geoms']: raise ValueError('No group-2 visual meshes found')
    while len(blob)%4: blob.append(0)
    doc['buffers']=[{'byteLength':len(blob)}]; raw=json.dumps(doc,separators=(',',':')).encode(); raw+=b' '*(-len(raw)%4)
    glb=struct.pack('<4sII',b'glTF',2,12+8+len(raw)+8+len(blob))+struct.pack('<I4s',len(raw),b'JSON')+raw+struct.pack('<I4s',len(blob),b'BIN\x00')+blob
    manifest['glb_sha256']=hashlib.sha256(glb).hexdigest()
    return glb,manifest

def verify_fk(model, manifest):
    data=mujoco.MjData(model); rng=np.random.default_rng(42); worst=0.
    for _ in range(24):
        data.qpos[:]=rng.uniform(-1,1,model.nq); mujoco.mj_forward(model,data)
        for item in manifest['geoms']:
            i,b=item['id'],item['body']; rot=data.xmat[b].reshape(3,3); local=np.empty(9); mujoco.mju_quat2Mat(local,np.asarray(item['local_quat_wxyz']))
            worst=max(worst,float(np.max(np.abs(data.xpos[b]+rot@item['local_pos']-data.geom_xpos[i]))),float(np.max(np.abs(rot@local.reshape(3,3)-data.geom_xmat[i].reshape(3,3)))))
    if worst>1e-8: raise AssertionError(f'FK mismatch {worst}')
    return worst

def main():
    vendor=ROOT/'vendor'; directory=vendor/'mujoco_menagerie'/'universal_robots_ur5e'; pin=json.loads((vendor/'menagerie.lock.json').read_text(encoding='utf-8-sig')); sha=subprocess.check_output(['git','-C',str(directory.parent),'rev-parse','HEAD'],text=True).strip()
    if sha!=pin['commit']: raise RuntimeError('Commit mismatch')
    for name,digest in pin['model_files_sha256'].items():
        if hashlib.sha256((directory/name).read_bytes()).hexdigest()!=digest: raise RuntimeError('Model hash mismatch: '+name)
    if subprocess.check_output(['git','-C',str(directory.parent),'status','--porcelain','--untracked-files=no','--','universal_robots_ur5e'],text=True).strip(): raise RuntimeError('Tracked UR5e assets modified')
    model=mujoco.MjModel.from_xml_path(str(directory/'scene.xml')); glb,manifest=export(model,sha); manifest['fk_max_error']=verify_fk(model,manifest)
    dest=ROOT/'apps/web/public/robot'; dest.mkdir(parents=True,exist_ok=True); (dest/'ur5e.glb').write_bytes(glb); (dest/'manifest.json').write_text(json.dumps(manifest,indent=2)); print(f'Exported {len(manifest["geoms"])} visual geoms; FK max error {manifest["fk_max_error"]:.3g}; GLB {len(glb)} bytes')
if __name__=='__main__': main()
