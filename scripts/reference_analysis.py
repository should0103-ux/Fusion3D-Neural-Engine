"""Analyze authorized reference footage: hard cuts and approximate image-plane motion.

No identity tracking, 3D camera recovery, or reconstruction of hidden geometry.
"""
import argparse
import json
import math
from pathlib import Path
import cv2
import numpy as np

def thumbnail(frame):
    h,w=frame.shape[:2]
    scale=min(1.,480/max(h,w))
    if scale<1:frame=cv2.resize(frame,(max(1,round(w*scale)),max(1,round(h*scale))),interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)

def compare(previous,current):
    if previous.shape!=current.shape:raise ValueError("Frame dimensions changed")
    h,w=previous.shape
    change=float(np.mean(cv2.absdiff(previous,current)))/255
    old_hist=cv2.calcHist([previous],[0],None,[32],[0,256])
    new_hist=cv2.calcHist([current],[0],None,[32],[0,256])
    cv2.normalize(old_hist,old_hist,1,0,cv2.NORM_L1)
    cv2.normalize(new_hist,new_hist,1,0,cv2.NORM_L1)
    histogram=float(cv2.compareHist(old_hist,new_hist,cv2.HISTCMP_BHATTACHARYYA))
    result={"difference":round(change,6),"histogram":round(histogram,6),"motion":None}
    points=cv2.goodFeaturesToTrack(previous,maxCorners=240,qualityLevel=.01,minDistance=6)
    if points is None or len(points)<8:return result
    tracked,status,_=cv2.calcOpticalFlowPyrLK(previous,current,points,None)
    if tracked is None or status is None:return result
    back,reverse,_=cv2.calcOpticalFlowPyrLK(current,previous,tracked,None)
    if back is None or reverse is None:return result
    valid=(status.ravel()==1)&(reverse.ravel()==1)&(np.linalg.norm(back.reshape(-1,2)-points.reshape(-1,2),axis=1)<1.5)
    a,b=points.reshape(-1,2)[valid],tracked.reshape(-1,2)[valid]
    if len(a)<8:return result
    matrix,inliers=cv2.estimateAffinePartial2D(a,b,method=cv2.RANSAC,ransacReprojThreshold=2,maxIters=1000)
    if matrix is None or inliers is None or not np.isfinite(matrix).all():return result
    confidence=float(inliers.mean())*min(1.,len(a)/40)
    scale=math.hypot(matrix[0,0],matrix[1,0])
    if confidence<.25 or not .6<scale<1.6:return result
    center=np.array([w/2,h/2])
    shift=matrix[:,:2]@center+matrix[:,2]-center
    result["motion"]={"dx_fraction":round(float(shift[0]/w),6),"dy_fraction":round(float(shift[1]/h),6),
                      "scale_ratio":round(scale,6),"roll_degrees":round(math.degrees(math.atan2(matrix[1,0],matrix[0,0])),6),
                      "confidence":round(confidence,6),"tracked_points":int(len(a))}
    return result

def is_cut(metrics,threshold=.35):
    # Hard-cut heuristic. Coherent motion suppresses moderate brightness changes.
    confidence=(metrics["motion"] or {}).get("confidence",0)
    return metrics["difference"]>=threshold and (metrics["histogram"]>=.3 or confidence<.3)

def analyze(path,threshold=.35,min_shot=.25,max_frames=18000):
    if not .05<=threshold<=1 or not .05<=min_shot<=10 or not 2<=max_frames<=18000:
        raise ValueError("Analysis settings outside supported range")
    cap=cv2.VideoCapture(str(path))
    if not cap.isOpened():raise ValueError("Cannot open video")
    try:
        fps=float(cap.get(cv2.CAP_PROP_FPS))
        if not math.isfinite(fps) or not 1<=fps<=240:raise ValueError("Unsupported FPS")
        cuts=[0];records=[];previous=None;index=0
        while index<max_frames:
            ok,frame=cap.read()
            if not ok:break
            gray=thumbnail(frame)
            if previous is not None:
                m=compare(previous,gray)
                cut=is_cut(m,threshold) and (index-cuts[-1])/fps>=min_shot
                if cut:cuts.append(index);m["motion"]=None
                records.append({"frame":index,"time":round(index/fps,8),"cut":cut,**m})
            previous=gray;index+=1
        if index==0:raise ValueError("No decoded frames")
        truncated=False
        if index==max_frames:truncated=bool(cap.grab())
        shots=[{"start_frame":a,"end_frame_exclusive":b,"start":round(a/fps,8),"end":round(b/fps,8)}
               for a,b in zip(cuts,cuts[1:]+[index])]
        return {"schema":"fusion3d.reference.v1","fps":fps,"frames":index,"duration":index/fps,
                "truncated":truncated,"timing":"nominal CFR frame index; VFR timestamps not recovered",
                "motion_space":"2D image plane, not a recovered 3D camera","shots":shots,"transitions":records}
    finally:cap.release()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("video");p.add_argument("output")
    p.add_argument("--threshold",type=float,default=.35);p.add_argument("--min-shot",type=float,default=.25)
    p.add_argument("--max-frames",type=int,default=18000)
    a=p.parse_args()
    if Path(a.output).resolve()==Path(a.video).resolve():p.error("Output must differ from input")
    report=analyze(a.video,a.threshold,a.min_shot,a.max_frames)
    with open(a.output,"x",encoding="utf-8") as f:json.dump(report,f,indent=2,allow_nan=False)
    print(f"{len(report['shots'])} candidate shots; {report['frames']} frames analyzed")

if __name__=="__main__":main()
