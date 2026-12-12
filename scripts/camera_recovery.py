"""Recover editable cameras from calibrated views of known, static 3D landmarks.

Coordinates: Fusion3D world (+Y up); image pixels (+Y down). Rectified,
centered pinhole camera with square pixels. No unknown-scale SfM claims.
"""
import argparse
import copy
import json
import math
from pathlib import Path
import cv2
import numpy as np

FLIP=np.diag([1.,-1.,1.])

def calibration(spec):
    w,h=spec["width"],spec["height"]
    f=float(spec["focalPixels"])
    if type(w) is not int or type(h) is not int or not 16<=w<=8192 or not 16<=h<=8192 or not math.isfinite(f) or not 1<f<1e6:
        raise ValueError("Invalid centered camera calibration")
    fov=math.degrees(2*math.atan(h/(2*f)))
    if not 1<fov<179:raise ValueError("Field of view outside renderer limits")
    return np.array([[f,0,w/2],[0,f,h/2],[0,0,1.]],dtype=np.float64),fov

def correspondences(world,pixels):
    a=np.asarray(world,dtype=np.float64);b=np.asarray(pixels,dtype=np.float64)
    if a.ndim!=2 or a.shape[1]!=3 or not 8<=len(a)<=4096 or b.shape!=(len(a),2):
        raise ValueError("Need 8–4096 matching 3D and 2D landmarks")
    if not np.isfinite(a).all() or not np.isfinite(b).all() or np.max(np.abs(a))>1e5 or np.max(np.abs(b))>1e5:
        raise ValueError("Invalid landmarks")
    # Avoid planar or collinear pose ambiguities.
    singular=np.linalg.svd(a-a.mean(axis=0),compute_uv=False)
    if singular[-1]<max(1e-7,singular[0]*1e-4):raise ValueError("Landmarks must span 3D")
    return a,b

def recover_pose(world,pixels,spec,max_error=3.):
    K,fov=calibration(spec)
    a,b=correspondences(world,pixels)
    if not math.isfinite(max_error) or not .1<=max_error<=20:raise ValueError("Invalid error threshold")
    cv_world=np.ascontiguousarray(a@FLIP,dtype=np.float64)
    b=np.ascontiguousarray(b)
    cv2.setRNGSeed(2041)
    ok,rvec,tvec,inliers=cv2.solvePnPRansac(cv_world,b,K,None,iterationsCount=2000,
                                          reprojectionError=max_error,confidence=.999,flags=cv2.SOLVEPNP_EPNP)
    if not ok or inliers is None or len(inliers)<8 or len(inliers)/len(a)<.55:
        raise ValueError("Insufficient pose inliers")
    ids=inliers.ravel()
    subset,_=correspondences(a[ids],b[ids])
    ok,rvec,tvec=cv2.solvePnP(np.ascontiguousarray(subset@FLIP),b[ids],K,None,rvec,tvec,True,flags=cv2.SOLVEPNP_ITERATIVE)
    if not ok:raise ValueError("Pose refinement failed")
    R,_=cv2.Rodrigues(rvec);t=tvec.reshape(3)
    depths=(cv_world[ids]@R.T+t)[:,2]
    if np.any(depths<=.01):raise ValueError("Landmarks behind camera")
    projected,_=cv2.projectPoints(cv_world[ids],rvec,tvec,K,None)
    errors=np.linalg.norm(projected.reshape(-1,2)-b[ids],axis=1)
    rmse=float(np.sqrt(np.mean(errors**2)))
    if not math.isfinite(rmse) or rmse>max_error:raise ValueError("Excessive reprojection error")
    center=FLIP@(-R.T@t)
    forward=FLIP@R.T@np.array([0.,0.,1.])
    up=FLIP@R.T@np.array([0.,-1.,0.])
    return {"position":center.tolist(),"target":(center+forward).tolist(),"up":up.tolist(),"fov":fov,
            "inliers":int(len(ids)),"landmarks":int(len(a)),"rmse_pixels":rmse}

def track_video(video,spec,world,pixels,frame_count,max_error=3.):
    """Track initially identified static landmarks, fail rather than extrapolate lost poses."""
    calibration(spec)
    a,b=correspondences(world,pixels)
    if type(frame_count) is not int or not 1<=frame_count<=10000:raise ValueError("Invalid frame count")
    cap=cv2.VideoCapture(str(video))
    if not cap.isOpened():raise ValueError("Cannot open video")
    try:
        fps=float(cap.get(cv2.CAP_PROP_FPS))
        if not math.isfinite(fps) or not 1<=fps<=120 or abs(fps-round(fps))>1e-6:raise ValueError("Conform video to integer CFR FPS first")
        poses=[];previous=None;points=b.astype(np.float32).reshape(-1,1,2)
        for i in range(frame_count):
            ok,frame=cap.read()
            if not ok:raise ValueError(f"Missing video frame {i}")
            if frame.shape[:2]!=(spec["height"],spec["width"]):raise ValueError("Video resolution differs from calibration")
            gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
            if previous is not None:
                new,status,_=cv2.calcOpticalFlowPyrLK(previous,gray,points,None)
                if new is None or status is None:raise ValueError(f"Tracking failed at frame {i}")
                back,reverse,_=cv2.calcOpticalFlowPyrLK(gray,previous,new,None)
                if back is None or reverse is None:raise ValueError(f"Tracking failed at frame {i}")
                q=new.reshape(-1,2)
                valid=(status.ravel()==1)&(reverse.ravel()==1)&(np.linalg.norm(back.reshape(-1,2)-points.reshape(-1,2),axis=1)<1.25)
                valid &= (q[:,0]>=0)&(q[:,0]<spec["width"])&(q[:,1]>=0)&(q[:,1]<spec["height"])
                a=a[valid];points=new[valid]
                if len(a)<8:raise ValueError(f"Too few landmarks at frame {i}")
            try:pose=recover_pose(a,points.reshape(-1,2),spec,max_error)
            except (ValueError,cv2.error) as e:raise ValueError(f"Pose failed at frame {i}: {e}") from e
            poses.append({"frame":i,**pose});previous=gray
        return {"fps":round(fps),"poses":poses,"width":spec["width"],"height":spec["height"]}
    finally:cap.release()

def solve_manifest(manifest,max_error=3.):
    spec=manifest["calibration"];calibration(spec)
    fps=manifest["fps"];frames=manifest["frames"]
    if type(fps) is not int or not 1<=fps<=120 or not isinstance(frames,list) or not 1<=len(frames)<=10000:
        raise ValueError("Invalid camera timeline")
    poses=[]
    for i,frame in enumerate(frames):
        if frame["frame"]!=i:raise ValueError("Frames must be contiguous from zero")
        try:pose=recover_pose(frame.get("world",manifest.get("world")),frame["pixels"],spec,max_error)
        except (ValueError,cv2.error) as e:raise ValueError(f"Pose failed at frame {i}: {e}") from e
        poses.append({"frame":i,**pose})
    return {"fps":fps,"poses":poses,"width":spec["width"],"height":spec["height"]}

def apply_camera(scene,report):
    if scene.get("shots"):raise ValueError("Apply a recovered trajectory to one shot at a time")
    out=copy.deepcopy(scene);poses=report["poses"];fps=report["fps"]
    if type(fps) is not int or not 1<=fps<=120 or not 1<=len(poses)<=10000:raise ValueError("Invalid pose timeline")
    if not 16<=report["width"]<=4096 or not 16<=report["height"]<=4096:
        raise ValueError("Native renderer supports dimensions up to 4096")
    if any(p["frame"]!=i for i,p in enumerate(poses)):raise ValueError("Pose frames must be contiguous")
    camera={}
    for field in ("position","target","up","fov"):
        camera[field]={"keys":[{"time":p["frame"]/fps,"value":p[field]} for p in poses]}
    # Preserve only independent lens settings, not conflicting tracking/roll controls.
    for field in ("apertureRadius","focusDistance"):
        if field in scene.get("camera",{}):camera[field]=copy.deepcopy(scene["camera"][field])
    out["camera"]=camera
    out["render"].update({"fps":fps,"frames":len(poses),"width":report["width"],"height":report["height"],"motionSpeed":1})
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest");p.add_argument("output");p.add_argument("--video")
    p.add_argument("--scene");p.add_argument("--scene-output");p.add_argument("--max-error",type=float,default=3.)
    a=p.parse_args();manifest=json.loads(Path(a.manifest).read_text())
    if bool(a.scene)!=bool(a.scene_output):p.error("Provide both --scene and --scene-output")
    if a.video:
        report=track_video(a.video,manifest["calibration"],manifest["world"],manifest["initialPixels"],manifest["frameCount"],a.max_error)
    else:report=solve_manifest(manifest,a.max_error)
    result=apply_camera(json.loads(Path(a.scene).read_text()),report) if a.scene else None
    if Path(a.output).exists() or (a.scene_output and Path(a.scene_output).exists()):p.error("Choose new output files")
    with open(a.output,"x") as f:json.dump(report,f,indent=2,allow_nan=False)
    if result is not None:
        with open(a.scene_output,"x") as f:json.dump(result,f,indent=2,allow_nan=False)

if __name__=="__main__":main()
