"""Original synthetic fixture and validation; no human realism claim."""
import copy
import json
from pathlib import Path
import sys
from humanoid_fixture import make_scene
from limb_motion import attach_motion

def fixture():
    base=make_scene()
    for joint in base["objects"][0]["rig"]["joints"]:joint.pop("rotation",None)
    motion=[
        {"time":0,"targets":{"left_wrist":[-1,1.6,0],"right_wrist":[1,1.6,0]}},
        {"time":.5,"targets":{"left_wrist":[-.70,1.98,0],"right_wrist":[.68,1.20,-.12]}},
        {"time":.9,"targets":{"left_wrist":[-1,1.6,0],"right_wrist":[1,1.6,0]}}]
    return base,motion

def reject(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("Expected invalid motion rejection")

base,motion=fixture()
old=copy.deepcopy(base)
doc=attach_motion(base,"Humanoid fixture",motion)
assert base==old
ik=doc["objects"][0]["rig"]["ik"]
assert len(ik)==2 and all(len(c["target"]["keys"])==3 for c in ik)
assert ik[0]["target"]["keys"][1]["value"]==[-.70,1.98,0]
reject(lambda:attach_motion(doc,"Humanoid fixture",motion))
reject(lambda:attach_motion(base,"Humanoid fixture",motion[::-1]))
reject(lambda:attach_motion(base,"Humanoid fixture",[motion[0],{"time":.5,"targets":{"unknown":[0,0,0]}}]))
reject(lambda:attach_motion(base,"Humanoid fixture",[motion[0],{"time":.5,"targets":{"left_wrist":[0,0,0]}}]))
if len(sys.argv)>1:Path(sys.argv[1]).write_text(json.dumps(doc,indent=2))
print("Editable limb motion validation passed")
