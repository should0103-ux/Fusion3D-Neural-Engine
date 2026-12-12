"""Local MediaPipe facial expression capture -> editable, explicitly mapped morph tracks."""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path

def number(v):
    if type(v) not in (float,int) or not math.isfinite(v):raise ValueError("Expected finite number")
    return float(v)

def scores_from_result(result):
    if len(result.face_landmarks)!=1 or len(result.face_blendshapes)!=1:raise ValueError("Expected exactly one detected face")
    scores={}
    for c in result.face_blendshapes[0]:
        name=c.category_name;score=number(c.score)
        if not name or name in scores or not 0<=score<=1:raise ValueError("Invalid blendshape")
        scores[name]=score
    if len(scores)!=52:raise ValueError("Expected 52 face blendshapes")
    return scores

def capture(source,model,video=False,max_frames=240):
    import mediapipe as mp
    from mediapipe.tasks import python
    from mediapipe.tasks.python import vision
    source=Path(source).resolve(strict=True);model=Path(model).resolve(strict=True)
    if not 1<=max_frames<=240 or model.stat().st_size>128*1024*1024 or source.stat().st_size>128*1024*1024:raise ValueError("Capture budget exceeded")
    options=vision.FaceLandmarkerOptions(base_options=python.BaseOptions(model_asset_path=str(model)),
        running_mode=vision.RunningMode.VIDEO if video else vision.RunningMode.IMAGE,
        num_faces=2,output_face_blendshapes=True,min_face_detection_confidence=.5,min_face_presence_confidence=.5,min_tracking_confidence=.5)
    frames=[]
    with vision.FaceLandmarker.create_from_options(options) as detector:
        if not video:
            image=mp.Image.create_from_file(str(source))
            if max(image.width,image.height)>4096:raise ValueError("Image too large")
            scores=scores_from_result(detector.detect(image))
            frames.append({"time":0.,"scores":scores})
        else:
            import cv2
            cap=cv2.VideoCapture(str(source))
            try:
                fps=number(cap.get(cv2.CAP_PROP_FPS))
                if not cap.isOpened() or not 1<=fps<=120:raise ValueError("Invalid video or frame rate")
                for i in range(max_frames+1):
                    ok,bgr=cap.read()
                    if not ok:break
                    if i==max_frames:raise ValueError("Video exceeds frame budget; trim source first")
                    if max(bgr.shape[:2])>4096:raise ValueError("Frame too large")
                    rgb=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
                    image=mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb)
                    # Constant-frame-rate input required; no identity tracking across people.
                    result=detector.detect_for_video(image,round(i*1000/fps))
                    frames.append({"time":i/fps,"scores":scores_from_result(result)})
            finally:cap.release()
    if not frames:raise ValueError("No detected frames")
    return {"schema":"fusion3d.face_capture.v1","actual_model_execution":True,"model_sha256":hashlib.sha256(model.read_bytes()).hexdigest(),"timing":"nominal CFR" if video else "still","frames":frames}

def apply_capture(scene,character,report,mapping,offset=0,gain=1):
    offset=number(offset);gain=number(gain)
    if not 0<=offset<=3600 or not 0<=gain<=4:raise ValueError("Invalid timing or gain")
    if report.get("schema")!="fusion3d.face_capture.v1":raise ValueError("Unsupported capture schema")
    doc=copy.deepcopy(scene)
    objects=[o for o in doc["objects"] if o.get("name")==character]
    if len(objects)!=1:raise ValueError("Expected one named character")
    morphs=objects[0].get("morphs",[])
    names=[m.get("name") for m in morphs]
    if not isinstance(mapping,dict) or not mapping or len(set(mapping.values()))!=len(mapping) or any(not isinstance(k,str) or names.count(v)!=1 for k,v in mapping.items()):raise ValueError("Map each expression to a unique existing morph")
    if "_neutral" in mapping:raise ValueError("Neutral is not a deformation target")
    frames=report["frames"]
    if not 1<=len(frames)<=240:raise ValueError("Invalid capture length")
    tracks={v:[] for v in mapping.values()}
    prev=-1.
    for frame in frames:
        t=number(frame["time"])
        if not 0<=t<=3600 or t<=prev:raise ValueError("Invalid frame times")
        prev=t
        for src,dst in mapping.items():
            v=number(frame["scores"][src])
            if not 0<=v<=1:raise ValueError("Invalid score")
            tracks[dst].append({"time":t+offset,"value":min(1.,v*gain),"interpolation":"linear"})
    for m in morphs:
        if m.get("name") in tracks:
            keys=tracks[m["name"]]
            # Never silently overwrite a previously animated target.
            if isinstance(m.get("weight"),dict):raise ValueError("Existing animated morph; use a separate target or explicitly clear the track")
            m["weight"]={"keys":([{"time":0.,"value":0.,"interpolation":"step"}] if keys[0]["time"]>0 else [])+keys}
    return doc

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    c=sub.add_parser("capture");c.add_argument("source");c.add_argument("model");c.add_argument("output");c.add_argument("--video",action="store_true");c.add_argument("--max-frames",type=int,default=240)
    a=sub.add_parser("apply");a.add_argument("scene");a.add_argument("character");a.add_argument("report");a.add_argument("mapping");a.add_argument("output");a.add_argument("--offset",type=float,default=0);a.add_argument("--gain",type=float,default=1)
    args=p.parse_args()
    load=lambda path:json.loads(Path(path).read_text())
    result=capture(args.source,args.model,args.video,args.max_frames) if args.action=="capture" else apply_capture(load(args.scene),args.character,load(args.report),load(args.mapping),args.offset,args.gain)
    with Path(args.output).open("x") as f:json.dump(result,f,indent=2,allow_nan=False)
if __name__=="__main__":main()
