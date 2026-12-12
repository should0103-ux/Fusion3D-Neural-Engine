"""Original clothed-style geometric mannequin fixture for automatic weight interchange.
Not realistic human generation. Existing supplied landmarks, no pretrained human model.
"""
import json
import math
from pathlib import Path
import sys
from humanoid_fixture import make_scene

doc=make_scene()
doc["objects"]=doc["objects"][:1]
doc["render"].update(width=96,height=96,fps=8,frames=9,samples=4)
obj=doc["objects"][0]
# Avoid symmetric distance ties in this numeric parity fixture.
for i,v in enumerate(obj["vertices"]):
    for axis in range(3):
        v[axis]+=0.0003*math.sin((i+1)*(axis+2)*1.732)
for joint in obj["rig"]["joints"]:
    if "rotation" not in joint:continue
    angle=joint.pop("rotation")["keys"][1]["value"][2]
    joint["quaternion"]={"keys":[{"time":0,"value":[1,0,0,0],"interpolation":"smooth"},{"time":1,"value":[math.cos(angle/2),0,0,math.sin(angle/2)]}]}
with Path(sys.argv[1]).open("x") as f:json.dump(doc,f,indent=2,allow_nan=False)
