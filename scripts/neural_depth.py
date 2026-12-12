"""Pretrained monocular relative depth -> editable view-dependent surface.
No metric depth, hidden geometry or full object reconstruction is claimed.
"""
import argparse
import hashlib
import json
import time
from pathlib import Path
import numpy as np
import cv2
from stereo_surface import surface_mesh,write_obj

MODEL="depth-anything/Depth-Anything-V2-Small-hf"
REVISION="5426e4f"

def proxy_depth(relative,near=2.,far=6.):
    a=np.asarray(relative,dtype=np.float32)
    if a.ndim!=2 or not np.isfinite(a).all() or not 0<near<far<=100:
        raise ValueError("Invalid relative depth or proxy bounds")
    lo,hi=np.percentile(a,[2,98])
    if hi-lo<=1e-6:raise ValueError("Degenerate predicted depth")
    disparity=np.clip((a-lo)/(hi-lo),0,1)
    return (1/(1/far+disparity*(1/near-1/far))).astype(np.float32)

def load_model(source=MODEL,device="cpu",local=False):
    import torch
    from transformers import AutoImageProcessor,AutoModelForDepthEstimation
    if device not in ("cpu","cuda"):raise ValueError("Expected cpu or cuda")
    if device=="cuda" and not torch.cuda.is_available():raise RuntimeError("CUDA unavailable")
    if device=="cpu":torch.set_num_threads(2)
    kw={"local_files_only":local,"trust_remote_code":False}
    if source==MODEL:kw["revision"]=REVISION
    processor=AutoImageProcessor.from_pretrained(source,**kw)
    model=AutoModelForDepthEstimation.from_pretrained(source,use_safetensors=True,**kw).to(device).eval()
    return processor,model

def infer(image,processor,model):
    import torch
    from PIL import Image
    rgb=Image.fromarray(cv2.cvtColor(image,cv2.COLOR_BGR2RGB))
    inputs=processor(images=rgb,return_tensors="pt").to(next(model.parameters()).device)
    with torch.inference_mode():
        raw=model(**inputs).predicted_depth
        depth=torch.nn.functional.interpolate(raw.unsqueeze(1),size=image.shape[:2],mode="bicubic",align_corners=False)[0,0]
    result=depth.cpu().numpy()
    if not np.isfinite(result).all():raise RuntimeError("Nonfinite neural output")
    return result

def export_surface(image,relative,out,near=2.,far=6.,focal=None,stride=3,provenance=None):
    out=Path(out)
    if out.exists():raise FileExistsError("Choose a new output directory")
    h,w=image.shape[:2]
    if relative.shape!=(h,w):raise ValueError("Prediction dimensions differ from image")
    focal=float(focal if focal is not None else max(w,h))
    spec={"width":w,"height":h,"focalPixels":focal}
    depth=proxy_depth(relative,near,far)
    points,uv,faces=surface_mesh(depth,spec,stride,.12)
    out.mkdir(parents=True)
    write_obj(out/"surface.obj",points,uv,faces)
    if not cv2.imwrite(str(out/"texture.png"),image):raise RuntimeError("Texture export failed")
    np.save(out/"relative-depth.npy",relative,allow_pickle=False)
    normalized=np.rint(65535*(far-depth)/(far-near)).astype(np.uint16)
    if not cv2.imwrite(str(out/"depth.png"),normalized):raise RuntimeError("Depth preview export failed")
    fov=float(np.degrees(2*np.arctan(h/(2*focal))))
    scene={"render":{"width":max(16,w//2*2),"height":max(16,h//2*2),"fps":24,"frames":24,"samples":8},
           "camera":{"position":{"keys":[{"time":0,"value":[0,0,0]},{"time":1,"value":[.12,0,0]}]},"target":{"keys":[{"time":0,"value":[0,0,1]},{"time":1,"value":[.12,0,1]}]},"fov":fov},
           "environment":{"horizon":[.5,.5,.5],"zenith":[.5,.5,.5],"strength":1},
           "light":{"position":[0,1,0],"power":[5,5,5]},
           "objects":[{"type":"mesh","name":"Neural depth surface","asset":"surface.obj","material":{"albedo":[1,1,1],"colorMap":"texture.png","smooth":True,"roughness":1}}]}
    (out/"scene.json").write_text(json.dumps(scene,indent=2,allow_nan=False))
    report={"representation":"relative-depth single-view surface","metric_depth":False,"hidden_geometry":False,"vertices":len(points),"triangles":len(faces),"proxy_near":near,"proxy_far":far,"focal_pixels_assumed":focal,"provenance":provenance or {}}
    (out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    return report

def read_image(path):
    p=Path(path)
    if p.stat().st_size>32*1024*1024:raise ValueError("Image too large")
    image=cv2.imread(str(p),cv2.IMREAD_COLOR)
    if image is None:raise ValueError("Cannot read image")
    h,w=image.shape[:2]
    if min(h,w)<32 or max(h,w)/min(h,w)>4:raise ValueError("Unsupported image dimensions")
    scale=min(1,640/max(h,w))
    return cv2.resize(image,(round(w*scale),round(h*scale)),interpolation=cv2.INTER_AREA) if scale<1 else image

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("image");p.add_argument("output")
    p.add_argument("--model",default=MODEL);p.add_argument("--device",choices=("cpu","cuda"),default="cpu")
    p.add_argument("--local-only",action="store_true");p.add_argument("--near",type=float,default=2);p.add_argument("--far",type=float,default=6)
    a=p.parse_args()
    image=read_image(a.image)
    start=time.monotonic()
    processor,model=load_model(a.model,a.device,a.local_only)
    prediction=infer(image,processor,model)
    print(export_surface(image,prediction,a.output,a.near,a.far,provenance={"model":a.model,"revision":REVISION if a.model==MODEL else None,"device":a.device,"input_sha256":hashlib.sha256(Path(a.image).read_bytes()).hexdigest(),"load_and_inference_seconds":round(time.monotonic()-start,3)}))
if __name__=="__main__":main()
