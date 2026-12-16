import hashlib
import json
import struct
from pathlib import Path

def test_generated_visual_assets():
    root=Path(__file__).resolve().parents[3]
    directory=root/'apps/web/public/robot'
    manifest=json.loads((directory/'manifest.json').read_text())
    blob=(directory/'ur5e.glb').read_bytes()
    assert hashlib.sha256(blob).hexdigest()==manifest['glb_sha256']
    assert struct.unpack_from('<4sII',blob)==(b'glTF',2,len(blob))
    size,kind=struct.unpack_from('<I4s',blob,12)
    assert kind==b'JSON'
    doc=json.loads(blob[20:20+size]); assert len(doc['nodes'])==len(manifest['geoms'])>0
    assert {n['name'] for n in doc['nodes']}=={g['node'] for g in manifest['geoms']}
    assert manifest['fk_max_error']<=1e-8
