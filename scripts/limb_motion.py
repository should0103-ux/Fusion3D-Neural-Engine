"""Convert authored mesh-local wrist/ankle trajectories to editable native IK tracks."""
import argparse
import copy
import json
import math
from pathlib import Path
from humanoid_bind import point

LIMBS={"left_wrist":("left_shoulder","left_wrist"),"right_wrist":("right_shoulder","right_wrist"),
       "left_ankle":("left_hip","left_ankle"),"right_ankle":("right_hip","right_ankle")}

def attach_motion(scene,name,frames):
    result=copy.deepcopy(scene)
    matches=[o for o in result["objects"] if o.get("name")==name and o.get("type")=="mesh"]
    if len(matches)!=1:raise ValueError("Expected a unique named mesh")
    rig=matches[0].get("rig")
    if not isinstance(rig,dict) or "ik" in rig:raise ValueError("Expected a rig without existing IK constraints")
    joints=rig["joints"]
    names={j.get("name"):i for i,j in enumerate(joints)}
    if len(names)!=len(joints):raise ValueError("Joint names must be unique")
    if not isinstance(frames,list) or not 2<=len(frames)<=1200:raise ValueError("Expected 2–1200 motion samples")
    tracks={}
    previous=-1.
    limit=(result["render"]["frames"]-1)/result["render"]["fps"]*result["render"].get("motionSpeed",1)
    if not math.isfinite(limit) or limit<=0:raise ValueError("Invalid scene duration")
    for frame in frames:
        if not isinstance(frame,dict) or set(frame)!={"time","targets"}:raise ValueError("Expected time and targets")
        t=frame["time"];targets=frame["targets"]
        if type(t) not in (int,float) or not math.isfinite(t) or not 0<=t<=limit or t-previous<1e-4:raise ValueError("Invalid or unordered sample time")
        if not isinstance(targets,dict) or not targets or not set(targets)<=set(LIMBS):raise ValueError("Unknown limb target")
        if tracks and set(targets)!=set(tracks):raise ValueError("Every sample must specify the same limbs")
        for limb,v in targets.items():
            tracks.setdefault(limb,[]).append({"time":t,"value":list(point(v)),"interpolation":"linear"})
        previous=t
    constraints=[]
    for limb,keys in sorted(tracks.items()):
        root,tip=LIMBS[limb]
        if root not in names or tip not in names:raise ValueError("Missing limb joints")
        a,b=names[root],names[tip]
        cursor=b;visited=set()
        while cursor!=a:
            if not 0<=cursor<len(joints) or cursor in visited:raise ValueError("Invalid limb hierarchy")
            visited.add(cursor);cursor=joints[cursor].get("parent",-1)
        constraints.append({"root":a,"tip":b,"target":{"keys":keys},"strength":1,"iterations":32})
    rig["ik"]=constraints
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("scene");p.add_argument("object");p.add_argument("motion");p.add_argument("output")
    a=p.parse_args()
    source=Path(a.scene).resolve(strict=True);output=Path(a.output).resolve()
    if source.parent!=output.parent:raise ValueError("Keep output beside source to preserve assets")
    doc=attach_motion(json.loads(source.read_text()),a.object,json.loads(Path(a.motion).read_text()))
    with output.open("x") as f:json.dump(doc,f,indent=2,allow_nan=False)
    print(output)
if __name__=="__main__":main()
