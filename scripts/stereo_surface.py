"""Build an editable textured surface from calibrated rectified stereo images."""
import argparse
import json
import math
from pathlib import Path
import cv2
import numpy as np
from camera_recovery import calibration

def stereo_depth(left,right,spec,baseline,num_disparities=64,block=5):
    K,_=calibration(spec)
    if left.shape!=right.shape or left.ndim!=3 or left.shape!=(spec["height"],spec["width"],3) or left.dtype!=np.uint8 or right.dtype!=np.uint8:
        raise ValueError("Expected matching calibrated BGR images")
    if not math.isfinite(baseline) or baseline<=0 or baseline>10000:
        raise ValueError("Positive known stereo baseline required")
    if type(num_disparities) is not int or num_disparities%16 or not 16<=num_disparities<=256 or left.shape[1]<=num_disparities+block:
        raise ValueError("Invalid disparity range")
    if block not in (3,5,7,9,11):raise ValueError("Invalid block size")
    a,b=[cv2.cvtColor(im,cv2.COLOR_BGR2GRAY) for im in (left,right)]
    settings=dict(numDisparities=num_disparities,blockSize=block,P1=8*block**2,P2=32*block**2,
                  disp12MaxDiff=1,uniquenessRatio=10,speckleWindowSize=50,speckleRange=2,mode=cv2.STEREO_SGBM_MODE_SGBM)
    dl=cv2.StereoSGBM_create(minDisparity=0,**settings).compute(a,b).astype(np.float32)/16
    dr=cv2.StereoSGBM_create(minDisparity=-num_disparities,**settings).compute(b,a).astype(np.float32)/16
    h,w=dl.shape
    yy,xx=np.indices((h,w))
    xr=np.rint(xx-dl).astype(np.int32)
    reverse=dr[yy,np.clip(xr,0,w-1)]
    valid=(dl>=1)&(xr>=0)&(xr<w)&(reverse<0)&(np.abs(dl+reverse)<=1.5)
    depth=np.full(dl.shape,np.nan,dtype=np.float32)
    depth[valid]=float(K[0,0])*baseline/dl[valid]
    return depth

def surface_mesh(depth,spec,stride=2,max_jump=.08):
    K,_=calibration(spec)
    h,w=depth.shape
    if (h,w)!=(spec["height"],spec["width"]) or type(stride) is not int or not 1<=stride<=16 or not math.isfinite(max_jump) or not .001<=max_jump<=.5:
        raise ValueError("Invalid mesh settings")
    ys=np.arange(0,h,stride);xs=np.arange(0,w,stride)
    z=depth[np.ix_(ys,xs)]
    yy,xx=np.meshgrid(ys,xs,indexing="ij")
    good=np.isfinite(z)&(z>.001)&(z<1e5)
    if np.count_nonzero(good)>500000:raise ValueError("Mesh budget exceeded; increase stride")
    indices=np.full(z.shape,-1,dtype=np.int32)
    indices[good]=np.arange(np.count_nonzero(good))
    points=np.column_stack(((xx[good]-K[0,2])*z[good]/K[0,0],-(yy[good]-K[1,2])*z[good]/K[1,1],z[good]))
    uv=np.column_stack(((xx[good]+.5)/w,1-(yy[good]+.5)/h))
    faces=[]
    def emit(i,j,k):
        ids=[indices[p] for p in (i,j,k)]
        if min(ids)<0:return
        ds=[float(z[p]) for p in (i,j,k)]
        if max(ds)-min(ds)>min(ds)*max_jump:return
        faces.append(tuple(int(v) for v in ids))
    for y in range(len(ys)-1):
        for x in range(len(xs)-1):
            # Image rows grow downward: this winding faces toward the left camera.
            emit((y,x),(y,x+1),(y+1,x))
            emit((y,x+1),(y+1,x+1),(y+1,x))
    if not faces:raise ValueError("No supported surface triangles")
    faces=np.asarray(faces,dtype=np.int32)
    used=np.unique(faces);remap=np.full(len(points),-1,dtype=np.int32)
    remap[used]=np.arange(len(used))
    return points[used],uv[used],remap[faces]

def write_obj(path,points,uv,faces):
    with open(path,"x",encoding="ascii") as f:
        for p in points:f.write("v "+" ".join(format(v,".9g") for v in p)+"\n")
        for p in uv:f.write("vt "+" ".join(format(v,".9g") for v in p)+"\n")
        for face in faces:f.write("f "+" ".join(f"{int(i)+1}/{int(i)+1}" for i in face)+"\n")

def build_project(left,right,spec,baseline,out,num_disparities=64,stride=2,max_jump=.08):
    depth=stereo_depth(left,right,spec,baseline,num_disparities)
    points,uv,faces=surface_mesh(depth,spec,stride,max_jump)
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    write_obj(out/"surface.obj",points,uv,faces)
    if not cv2.imwrite(str(out/"texture.png"),left):raise RuntimeError("Cannot save texture")
    _,fov=calibration(spec)
    width,height=spec["width"],spec["height"]
    if width>4096 or height>4096:raise ValueError("Native render size exceeds limit")
    scene={"render":{"width":width,"height":height,"fps":24,"frames":24,"samples":8,"denoiseRadius":1},
           "camera":{"position":[0,0,0],"target":[0,0,1],"fov":fov},
           "environment":{"horizon":[.6,.6,.6],"zenith":[.6,.6,.6],"strength":1},"light":{"position":[0,1,0],"power":[3,3,3]},
           "objects":[{"type":"mesh","asset":"surface.obj","material":{"albedo":[1,1,1],"colorMap":"texture.png","roughness":1,"smooth":True}}]}
    (out/"scene.json").write_text(json.dumps(scene,indent=2,allow_nan=False))
    report={"vertices":len(points),"triangles":len(faces),"valid_depth_fraction":float(np.isfinite(depth).mean()),"baseline":baseline,"median_depth":float(np.median(points[:,2])),"units":"same units as supplied baseline"}
    (out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("calibration");p.add_argument("left");p.add_argument("right");p.add_argument("output")
    p.add_argument("--baseline",required=True,type=float);p.add_argument("--disparities",type=int,default=64)
    p.add_argument("--stride",type=int,default=2);p.add_argument("--max-jump",type=float,default=.08)
    a=p.parse_args();spec=json.loads(Path(a.calibration).read_text())
    left,right=[cv2.imread(x,cv2.IMREAD_COLOR) for x in (a.left,a.right)]
    if left is None or right is None:raise ValueError("Cannot read stereo image")
    print(build_project(left,right,spec,a.baseline,a.output,a.disparities,a.stride,a.max_jump))
if __name__=="__main__":main()
