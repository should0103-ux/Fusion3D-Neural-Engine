"""Bounded single-person pose video capture and explicit mesh-local IK alignment."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from pose_landmarks import landmarks_to_rig
from pose_registration import register
from humanoid_bind import point
from limb_motion import attach_motion,LIMBS

def capture(source,model,minimum=.5,max_frames=240):
    import cv2
    import mediapipe as mp
    from mediapipe.tasks import python
    from mediapipe.tasks.python import vision
    source=Path(source).resolve(strict=True);model=Path(model).resolve(strict=True)
    if not 2<=max_frames<=240 or not 0<=minimum<=1 or source.stat().st_size>128*1024*1024 or model.stat().st_size>128*1024*1024:raise ValueError("Capture budget exceeded")
    digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    sh,mh=digest(source),digest(model)
    cap=cv2.VideoCapture(str(source));frames=[]
    try:
        fps=cap.get(cv2.CAP_PROP_FPS)
        if not cap.isOpened() or not math.isfinite(fps) or not 1<=fps<=120:raise ValueError("Expected valid constant-frame-rate video")
        options=vision.PoseLandmarkerOptions(base_options=python.BaseOptions(model_asset_path=str(model)),running_mode=vision.RunningMode.VIDEO,num_poses=2,min_pose_detection_confidence=.5,min_pose_presence_confidence=.5,min_tracking_confidence=.5)
        with vision.PoseLandmarker.create_from_options(options) as detector:
            for i in range(max_frames+1):
                ok,bgr=cap.read()
                if not ok:break
                if i==max_frames:raise ValueError("Trim video to the capture budget")
                if max(bgr.shape[:2])>4096:raise ValueError("Frame too large")
                rgb=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
                image=mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb)
                result=detector.detect_for_video(image,round(i*1000/fps))
                if len(result.pose_world_landmarks)!=1:raise ValueError(f"Expected one pose at frame {i}")
                raw=[{"x":float(p.x),"y":float(p.y),"z":float(p.z),"visibility":float(p.visibility or 0),"presence":float(p.presence or 0)} for p in result.pose_world_landmarks[0]]
                anatomical,_=landmarks_to_rig(raw,minimum)
                frames.append({"time":i/fps,"landmarks":anatomical})
    finally:cap.release()
    if len(frames)<2:raise ValueError("Expected at least two captured frames")
    if digest(source)!=sh or digest(model)!=mh:raise RuntimeError("Input changed")
    return {"schema":"fusion3d.pose_video.v1","source_sha256":sh,"model_sha256":mh,"actual_model_execution":True,"fps":fps,"timing":"nominal CFR; hip-relative estimated pose","frames":frames}

def apply(scene,name,report,anchors,limbs):
    if report.get("schema")!="fusion3d.pose_video.v1":raise ValueError("Unsupported capture schema")
    if not isinstance(limbs,list) or not limbs or len(set(limbs))!=len(limbs) or not set(limbs)<=set(LIMBS):raise ValueError("Invalid limbs")
    frames=report["frames"]
    if not 2<=len(frames)<=240:raise ValueError("Invalid capture length")
    _,fit=register(frames[0]["landmarks"],anchors)
    rotation=fit["rotation_row_vector"];scale=fit["scale"];translation=fit["translation"]
    def transform(v):
        p=point(v)
        return [scale*sum(p[i]*rotation[i][j] for i in range(3))+translation[j] for j in range(3)]
    motion=[{"time":f["time"],"targets":{limb:transform(f["landmarks"][limb]) for limb in limbs}} for f in frames]
    result=attach_motion(scene,name,motion)
    return result,fit

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    c=sub.add_parser("capture");c.add_argument("video");c.add_argument("model");c.add_argument("output");c.add_argument("--minimum",type=float,default=.5)
    a=sub.add_parser("apply");a.add_argument("scene");a.add_argument("name");a.add_argument("report");a.add_argument("anchors");a.add_argument("output");a.add_argument("--limbs",nargs="+",choices=tuple(LIMBS),default=["left_wrist","right_wrist"])
    args=p.parse_args()
    load=lambda path:json.loads(Path(path).read_text())
    if args.command=="capture":result=capture(args.video,args.model,args.minimum)
    else:
        if Path(args.scene).resolve().parent!=Path(args.output).resolve().parent:raise ValueError("Keep output beside source")
        result,fit=apply(load(args.scene),args.name,load(args.report),load(args.anchors),args.limbs)
        print(json.dumps(fit))
    with Path(args.output).open("x") as f:json.dump(result,f,indent=2,allow_nan=False)
if __name__=="__main__":main()
