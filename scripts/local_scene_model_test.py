import json
from pathlib import Path
import sys
from local_scene_model import parse_response
def reject(v):
    try:parse_response(v)
    except ValueError:return
    raise AssertionError("Invalid response accepted")
p,s=parse_response('{"objects":[{"shape":"sphere","color":[1,0,0]}]}')
assert s["objects"][0]["material"]["albedo"]==[1,0,0]
reject('{"objects":[{"shape":"unsupported"}]}')
reject('not json')
reject('{"objects":[]}')
if len(sys.argv)>1:
    root=Path(sys.argv[1]);r=json.loads((root/"report.json").read_text())
    p,s=parse_response((root/"raw-response.txt").read_text())
    assert s==json.loads((root/"scene.json").read_text())
    assert r["generated_tokens"]>0 and not r["fallback_used"]
    spheres=[o for o in s["objects"] if o["type"]=="sphere"]
    assert len(spheres)==1 and spheres[0]["material"]["albedo"][0]>.7 and spheres[0]["material"]["albedo"][1]<.3 and spheres[0]["material"]["albedo"][2]<.3
print("Bounded model response and prompt-specific scene checks passed")
