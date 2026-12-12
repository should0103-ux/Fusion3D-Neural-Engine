"""Original synthetic T-pose mesh; anatomical rig binding integration fixture."""
import json
from pathlib import Path
import sys
from humanoid_bind import build_rig,bind_scene,HIERARCHY,NAMES

def landmarks():
    return {"pelvis":[0,1,0],"spine":[0,1.25,0],"chest":[0,1.55,0],"neck":[0,1.75,0],"head":[0,2,0],
     "left_shoulder":[-.3,1.6,0],"left_elbow":[-.65,1.6,0],"left_wrist":[-1,1.6,0],
     "right_shoulder":[.3,1.6,0],"right_elbow":[.65,1.6,0],"right_wrist":[1,1.6,0],
     "left_hip":[-.16,.95,0],"left_knee":[-.16,.5,0],"left_ankle":[-.16,.12,0],"left_toe":[-.16,.06,-.16],
     "right_hip":[.16,.95,0],"right_knee":[.16,.5,0],"right_ankle":[.16,.12,0],"right_toe":[.16,.06,-.16]}
def mannequin(points):
    vertices=[];faces=[]
    # Disconnected box segments are intentionally simple, not realistic anatomy.
    for name,parent in HIERARCHY:
        if parent is None:continue
        a,b=points[parent],points[name]
        center=[(x+y)/2 for x,y in zip(a,b)]
        half=[max(.055,abs(x-y)*.53) for x,y in zip(a,b)]
        if name in ("spine","chest"):half[0]=.20;half[2]=.12
        if name=="head":half=[.12,.14,.12]
        start=len(vertices)
        vertices.extend([[center[0]+x*half[0],center[1]+y*half[1],center[2]+z*half[2]] for z in (-1,1) for y in (-1,1) for x in (-1,1)])
        faces.extend([[start+i for i in f] for f in [[0,2,3],[0,3,1],[4,5,7],[4,7,6],[0,4,6],[0,6,2],[1,3,7],[1,7,5],[0,1,5],[0,5,4],[2,6,7],[2,7,3]]])
    return {"type":"mesh","name":"Humanoid fixture","vertices":vertices,"faces":faces,"material":{"albedo":[.18,.48,.7],"roughness":.45}}
def make_scene():
    pts=landmarks()
    doc={"render":{"width":240,"height":180,"fps":24,"frames":24,"samples":8},
      "camera":{"position":[0,1.4,-4.5],"target":[0,1.05,0],"fov":40},
      "objects":[mannequin(pts),{"type":"quad","vertices":[[-5,0,-5],[5,0,-5],[5,0,5],[-5,0,5]],"material":{"albedo":[.45,.45,.45]}}]}
    doc=bind_scene(doc,"Humanoid fixture",pts)
    joints=doc["objects"][0]["rig"]["joints"]
    for name,angle in (("left_shoulder",.4),("left_elbow",.9),("right_shoulder",-.25),("right_elbow",-.7)):
        joints[NAMES.index(name)]["rotation"]={"keys":[{"time":0,"value":[0,0,0]},{"time":.5,"value":[0,0,angle]},{"time":1,"value":[0,0,0]}]}
    return doc
if __name__=="__main__":Path(sys.argv[1]).write_text(json.dumps(make_scene(),indent=2))
