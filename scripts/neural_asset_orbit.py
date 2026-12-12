"""Create a portable editable full-orbit scene and verify native object rendering."""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
from fusion_render import export_project,ROOT

def orbit(scene,seconds=3,fps=24,radius=4.5,height=1.1,segments=16):
    if type(fps) is not int or not 1<=fps<=60 or not 1<=seconds<=10 or not 2<=radius<=20 or not -2<=height<=5 or type(segments) is not int or not 8<=segments<=64:
        raise ValueError("Invalid orbit settings")
    doc=copy.deepcopy(scene)
    doc.pop("shots",None)
    doc["render"].update({"fps":fps,"frames":round(seconds*fps)})
    keys=[]
    # Cubic Hermite tangents are time derivatives of a circular camera path.
    omega=2*math.pi/seconds
    for i in range(segments+1):
        a=2*math.pi*i/segments
        p=[radius*math.sin(a),height,-radius*math.cos(a)]
        derivative=[radius*omega*math.cos(a),0,radius*omega*math.sin(a)]
        keys.append({"time":seconds*i/segments,"value":p,"interpolation":"cubic","inTangent":derivative,"outTangent":derivative})
    doc["camera"]={"position":{"keys":keys},"target":[0,0,0],"fov":38,"focusDistance":math.hypot(radius,height)}
    return doc

def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for data in iter(lambda:f.read(1024*1024),b""):h.update(data)
    return h.hexdigest()

def benchmark(root,build=ROOT/"build"):
    root=Path(root).resolve(strict=True);project=root/"project"
    source=project/"scene.json"
    generated=json.loads((root/"report.json").read_text())
    if not generated.get("actual_pretrained_execution") or generated.get("triangles",0)<100:
        raise ValueError("Expected real generated object")
    originals={p:sha(p) for p in (source,project/"mesh.obj",project/"texture.png")}
    doc=orbit(json.loads(source.read_text()),seconds=2,fps=24)
    doc["render"].update({"width":240,"height":180,"samples":8,"computeSamples":2,"computeBounces":0})
    output=project/"orbit.json"
    with output.open("x") as f:json.dump(doc,f,indent=2,allow_nan=False)
    for backend in ("cpu","vulkan"):
        dest=root/("orbit-"+backend)
        video=export_project(output,dest,build,backend,"source",timeout=600)
        if video.stat().st_size<1000:raise RuntimeError("Invalid orbit video")
        report=dest/"report.json"
        r=json.loads(report.read_text())
        if int(r["video"]["nb_frames"])!=48:raise RuntimeError("Wrong frame count")
        r["source_scene"]="../project/orbit.json"
        report.write_text(json.dumps(r,indent=2))
    if any(sha(p)!=digest for p,digest in originals.items()):
        raise RuntimeError("Source changed")
    print("Native full-orbit exports verified; original scene, mesh and texture preserved")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project_root");p.add_argument("--build",default=str(ROOT/"build"))
    a=p.parse_args();benchmark(a.project_root,a.build)
if __name__=="__main__":main()
