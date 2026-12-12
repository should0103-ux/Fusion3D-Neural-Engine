"""MediaPipe world-pose landmarks -> editable anatomical skeleton candidate.
Coordinates are estimated, not measured mesh-local anatomy.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
from humanoid_bind import build_rig

INDEX={"left_shoulder":11,"right_shoulder":12,"left_elbow":13,"right_elbow":14,
 "left_wrist":15,"right_wrist":16,"left_hip":23,"right_hip":24,"left_knee":25,"right_knee":26,
 "left_ankle":27,"right_ankle":28,"left_toe":31,"right_toe":32}
def midpoint(a,b):
    return [(x+y)*.5 for x,y in zip(a,b)]
def landmarks_to_rig(points,minimum=.5):
    if len(points)!=33 or not 0<=minimum<=1:raise ValueError("Expected 33 landmarks and confidence threshold")
    required=set(INDEX.values())|{7,8}
    converted={}
    for i in required:
        p=points[i]
        xyz=[p["x"],p["y"],p["z"]]
        confidence=min(p.get("visibility",0),p.get("presence",0))
        if not all(math.isfinite(x) for x in xyz+[confidence]) or confidence<minimum:
            raise ValueError(f"Low confidence or invalid landmark {i}")
        # MediaPipe image-aligned coordinates: x right, y down, z away.
        converted[i]=[xyz[0],-xyz[1],xyz[2]]
    out={name:converted[i] for name,i in INDEX.items()}
    pelvis=midpoint(out["left_hip"],out["right_hip"])
    chest=midpoint(out["left_shoulder"],out["right_shoulder"])
    head=midpoint(converted[7],converted[8])
    out.update(pelvis=pelvis,spine=midpoint(pelvis,chest),chest=chest,neck=midpoint(chest,head),head=head)
    return out,build_rig(out)

def detect(image,model,minimum=.5):
    import mediapipe as mp
    from mediapipe.tasks import python
    from mediapipe.tasks.python import vision
    image=Path(image).resolve(strict=True);model=Path(model).resolve(strict=True)
    if image.stat().st_size>32*1024*1024 or model.stat().st_size>128*1024*1024:raise ValueError("Input size exceeded")
    options=vision.PoseLandmarkerOptions(base_options=python.BaseOptions(model_asset_path=str(model)),
        running_mode=vision.RunningMode.IMAGE,num_poses=1,min_pose_detection_confidence=.5,min_pose_presence_confidence=.5)
    with vision.PoseLandmarker.create_from_options(options) as detector:
        result=detector.detect(mp.Image.create_from_file(str(image)))
    if len(result.pose_world_landmarks)!=1:raise RuntimeError("Expected one detected pose")
    points=[{"x":float(p.x),"y":float(p.y),"z":float(p.z),"visibility":float(p.visibility or 0),"presence":float(p.presence or 0)} for p in result.pose_world_landmarks[0]]
    anatomical,rig=landmarks_to_rig(points,minimum)
    return {"schema":"fusion3d.pose_candidate.v1","actual_model_execution":True,"model_sha256":hashlib.sha256(model.read_bytes()).hexdigest(),"coordinate_space":"estimated image-aligned world pose; not mesh-local","raw_landmarks":points,"anatomical_landmarks":anatomical,"candidate_rig":rig}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("image");p.add_argument("model");p.add_argument("output");p.add_argument("--minimum-confidence",type=float,default=.5)
    a=p.parse_args()
    report=detect(a.image,a.model,a.minimum_confidence)
    with Path(a.output).open("x") as f:json.dump(report,f,indent=2,allow_nan=False)
    print(f"Detected {len(report['raw_landmarks'])} points; {len(report['candidate_rig']['joints'])} candidate joints")
if __name__=="__main__":main()
