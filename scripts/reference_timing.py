"""Apply candidate shot timing to an authored scene without inventing camera motion."""
import argparse
import copy
import json
import math
from pathlib import Path

def apply_timing(scene,report,cameras):
    if report.get("schema")!="fusion3d.reference.v1" or report.get("truncated"):
        raise ValueError("Complete reference analysis required")
    shots=report["shots"];fps=report["fps"];frames=report["frames"]
    if type(frames) is not int or not 1<=frames<=10000 or not math.isfinite(fps) or fps<1 or fps>120 or abs(fps-round(fps))>1e-6:
        raise ValueError("Renderer requires integer FPS and at most 10000 frames; conform footage first")
    if not isinstance(shots,list) or not shots or len(shots)!=len(cameras):
        raise ValueError("Provide one authored camera per candidate shot")
    out=copy.deepcopy(scene);out["shots"]=[];previous=0
    for shot,camera in zip(shots,cameras):
        a,b=shot["start_frame"],shot["end_frame_exclusive"]
        if type(a) is not int or type(b) is not int or a!=previous or not a<b<=frames:
            raise ValueError("Invalid shot boundaries")
        if not isinstance(camera,dict) or "position" not in camera or "target" not in camera:
            raise ValueError("Each camera needs position and target")
        out["shots"].append({"start":a/fps,"end":b/fps,"camera":copy.deepcopy(camera)})
        previous=b
    if previous!=frames:raise ValueError("Incomplete shot coverage")
    out["render"]["fps"]=round(fps);out["render"]["frames"]=frames;out["render"]["motionSpeed"]=1
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("scene");p.add_argument("report");p.add_argument("cameras");p.add_argument("output")
    a=p.parse_args()
    load=lambda path:json.loads(Path(path).read_text())
    out=apply_timing(load(a.scene),load(a.report),load(a.cameras))
    with open(a.output,"x",encoding="utf-8") as f:json.dump(out,f,indent=2,allow_nan=False)
