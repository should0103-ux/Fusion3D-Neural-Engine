"""Build an editable humanoid rig from supplied mesh-local 3D landmarks."""
import argparse
import copy
import json
import math
from pathlib import Path

HIERARCHY=[
 ("pelvis",None),("spine","pelvis"),("chest","spine"),("neck","chest"),("head","neck"),
 ("left_shoulder","chest"),("left_elbow","left_shoulder"),("left_wrist","left_elbow"),
 ("right_shoulder","chest"),("right_elbow","right_shoulder"),("right_wrist","right_elbow"),
 ("left_hip","pelvis"),("left_knee","left_hip"),("left_ankle","left_knee"),("left_toe","left_ankle"),
 ("right_hip","pelvis"),("right_knee","right_hip"),("right_ankle","right_knee"),("right_toe","right_ankle")]
NAMES=[name for name,parent in HIERARCHY]
def point(v):
    if not isinstance(v,list) or len(v)!=3 or any(type(x) not in (int,float) or not math.isfinite(x) or abs(x)>10000 for x in v):
        raise ValueError("Expected finite mesh-local xyz")
    return v

def build_rig(landmarks):
    if not isinstance(landmarks,dict) or set(landmarks)!=set(NAMES):
        raise ValueError("Expected exactly the documented 19 anatomical landmarks")
    points={k:point(v) for k,v in landmarks.items()}
    joints=[]
    for name,parent in HIERARCHY:
        local=points[name] if parent is None else [a-b for a,b in zip(points[name],points[parent])]
        if parent and math.hypot(*local)<1e-5:raise ValueError("Coincident landmarks: "+name)
        joints.append({"name":name,"parent":-1 if parent is None else NAMES.index(parent),"bindTranslation":local})
    return {"joints":joints,"autoWeights":True,"weightFalloff":4}

def bind_scene(scene,name,landmarks):
    result=copy.deepcopy(scene)
    matches=[x for x in result["objects"] if x.get("name")==name]
    if len(matches)!=1 or matches[0].get("type")!="mesh":raise ValueError("Expected unique named mesh")
    obj=matches[0]
    if any(k in obj for k in ("rig","clip","cloth","morphs","attachment")):raise ValueError("Mesh already has deformation data; preserve it")
    obj["rig"]=build_rig(landmarks)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("scene");p.add_argument("object");p.add_argument("landmarks");p.add_argument("output")
    a=p.parse_args()
    source=Path(a.scene).resolve(strict=True);output=Path(a.output).resolve()
    if source.parent!=output.parent:raise ValueError("Output must remain beside source to preserve relative assets")
    doc=bind_scene(json.loads(source.read_text()),a.object,json.loads(Path(a.landmarks).read_text()))
    with output.open("x") as f:json.dump(doc,f,indent=2,allow_nan=False)
    print(output)
if __name__=="__main__":main()
