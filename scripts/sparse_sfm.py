"""Calibrated two-view sparse structure from motion for static scenes.

Outputs arbitrary-scale points and two camera poses, not a dense mesh.
"""
import argparse
import json
import math
from pathlib import Path
import cv2
import numpy as np
from camera_recovery import calibration, FLIP

def match_images(first,second,spec):
    calibration(spec)
    images=[cv2.imread(str(p),cv2.IMREAD_GRAYSCALE) for p in (first,second)]
    if any(im is None or im.shape!=(spec["height"],spec["width"]) for im in images):
        raise ValueError("Images must match calibration")
    orb=cv2.ORB_create(nfeatures=4000)
    (ka,da),(kb,db)=[orb.detectAndCompute(im,None) for im in images]
    if da is None or db is None:raise ValueError("Insufficient image features")
    matcher=cv2.BFMatcher(cv2.NORM_HAMMING)
    def ratios(a,b):
        return {m.queryIdx:m.trainIdx for pair in matcher.knnMatch(a,b,k=2)
                if len(pair)==2 for m,n in [pair] if m.distance<.75*n.distance}
    ab,ba=ratios(da,db),ratios(db,da)
    pairs=[(i,j) for i,j in ab.items() if ba.get(j)==i]
    if len(pairs)<20:raise ValueError("Insufficient mutual matches")
    return np.array([ka[i].pt for i,j in pairs]),np.array([kb[j].pt for i,j in pairs])

def camera_record(R,t,fov):
    center=FLIP@(-R.T@t)
    forward=FLIP@R.T@np.array([0.,0.,1.])
    up=FLIP@R.T@np.array([0.,-1.,0.])
    return {"position":center.tolist(),"target":(center+forward).tolist(),"up":up.tolist(),"fov":fov}

def reconstruct(first,second,spec,max_error=2.,min_parallax=1.):
    K,fov=calibration(spec)
    a,b=np.asarray(first,dtype=np.float64),np.asarray(second,dtype=np.float64)
    if a.ndim!=2 or a.shape[1]!=2 or a.shape!=b.shape or not 20<=len(a)<=10000:
        raise ValueError("Need 20–10000 matched image points")
    if not np.isfinite(a).all() or not np.isfinite(b).all():raise ValueError("Nonfinite match")
    if not math.isfinite(max_error) or not .1<=max_error<=10 or not math.isfinite(min_parallax) or not .25<=min_parallax<=15:
        raise ValueError("Invalid reconstruction thresholds")
    cv2.setRNGSeed(712)
    E,mask=cv2.findEssentialMat(a,b,K,method=cv2.RANSAC,prob=.999,threshold=max_error)
    if E is None or E.shape!=(3,3) or mask is None:raise ValueError("Essential matrix unavailable or ambiguous")
    count,R,t,valid=cv2.recoverPose(E,a,b,K,mask=mask.copy())
    if count<20 or count/len(a)<.35:raise ValueError("Insufficient consistent camera motion")
    ids=np.flatnonzero(valid.ravel())
    a,b=a[ids],b[ids];t=t.ravel()
    P0=K@np.column_stack((np.eye(3),np.zeros(3)))
    P1=K@np.column_stack((R,t))
    homogeneous=cv2.triangulatePoints(P0,P1,a.T,b.T).T
    good=np.abs(homogeneous[:,3])>1e-9
    a,b,ids,homogeneous=a[good],b[good],ids[good],homogeneous[good]
    X=homogeneous[:,:3]/homogeneous[:,3,None]
    X2=X@R.T+t
    good=np.isfinite(X).all(axis=1)&(X[:,2]>.001)&(X2[:,2]>.001)
    X,X2,a,b,ids=X[good],X2[good],a[good],b[good],ids[good]
    if len(X)<20:raise ValueError("Insufficient positive-depth points")
    center=-R.T@t
    v=X-center
    cosine=np.sum(X*v,axis=1)/(np.linalg.norm(X,axis=1)*np.linalg.norm(v,axis=1))
    angle=np.degrees(np.arccos(np.clip(cosine,-1,1)))
    pa=X@K.T;pb=X2@K.T
    ea=np.linalg.norm(pa[:,:2]/pa[:,2,None]-a,axis=1)
    eb=np.linalg.norm(pb[:,:2]/pb[:,2,None]-b,axis=1)
    good=(angle>=min_parallax)&(ea<=max_error)&(eb<=max_error)
    if np.count_nonzero(good)<20:raise ValueError("Insufficient parallax or excessive reprojection error")
    # Planar geometry or pure rotation cannot reliably initialize general SfM.
    X=X[good];ids=ids[good]
    singular=np.linalg.svd(X-X.mean(axis=0),compute_uv=False)
    if singular[-1]<max(1e-7,singular[0]*.005):raise ValueError("Reconstruction is nearly planar")
    return {"schema":"fusion3d.sparse_sfm.v1","scale":"arbitrary; baseline normalized to one",
            "cameras":[camera_record(np.eye(3),np.zeros(3),fov),camera_record(R,t,fov)],
            "points":(X@FLIP).tolist(),"match_indices":ids.tolist(),
            "median_parallax_degrees":float(np.median(angle[good])),
            "rmse_pixels":float(np.sqrt(np.mean((ea[good]**2+eb[good]**2)/2)))}

def write_ply(path,points):
    with open(path,"x",encoding="ascii") as f:
        f.write(f"ply\nformat ascii 1.0\nelement vertex {len(points)}\nproperty float x\nproperty float y\nproperty float z\nend_header\n")
        for p in points:f.write(" ".join(format(v,".9g") for v in p)+"\n")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("calibration");p.add_argument("first");p.add_argument("second");p.add_argument("output")
    args=p.parse_args()
    spec=json.loads(Path(args.calibration).read_text())
    a,b=match_images(args.first,args.second,spec)
    report=reconstruct(a,b,spec)
    out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    (out/"reconstruction.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    write_ply(out/"points.ply",report["points"])
    print(f"{len(report['points'])} sparse points, reprojection RMSE {report['rmse_pixels']:.3f} pixels")

if __name__=="__main__":main()
