"""Fit a proper similarity transform from corresponding pose and mesh landmarks."""
import argparse
import json
from pathlib import Path
import numpy as np
from humanoid_bind import NAMES,point,bind_scene

def register(candidate,anchors,max_relative_error=.08):
    if set(candidate)!=set(NAMES) or not isinstance(anchors,dict) or not 4<=len(anchors)<=19 or not set(anchors)<=set(candidate):
        raise ValueError("Need four or more corresponding named landmarks")
    if not 0<max_relative_error<=.25:raise ValueError("Invalid fit tolerance")
    names=sorted(anchors)
    source=np.array([point(candidate[n]) for n in names],dtype=float)
    target=np.array([point(anchors[n]) for n in names],dtype=float)
    a=source-source.mean(axis=0);b=target-target.mean(axis=0)
    if np.linalg.matrix_rank(a,tol=1e-7)<3 or np.linalg.matrix_rank(b,tol=1e-7)<3:
        raise ValueError("Need noncoplanar anchor landmarks")
    u,s,vt=np.linalg.svd(a.T@b)
    correction=np.eye(3)
    if np.linalg.det(u@vt)<0:correction[-1,-1]=-1
    rotation=u@correction@vt
    scale=float(np.sum(s*np.diag(correction))/np.sum(a*a))
    if not np.isfinite(scale) or not 1e-4<=scale<=1e4:raise ValueError("Invalid alignment scale")
    translation=target.mean(axis=0)-scale*source.mean(axis=0)@rotation
    error=float(np.sqrt(np.mean(np.sum((scale*source@rotation+translation-target)**2,axis=1))))
    extent=float(np.linalg.norm(np.ptp(target,axis=0)))
    if error/extent>max_relative_error:raise ValueError("Pose and mesh anchors disagree")
    result={n:(scale*np.array(point(candidate[n]))@rotation+translation).tolist() for n in NAMES}
    return result,{"scale":scale,"rotation_row_vector":rotation.tolist(),"translation":translation.tolist(),"rmse":error,"relative_rmse":error/extent,"anchor_names":names}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("candidate");p.add_argument("anchors");p.add_argument("scene");p.add_argument("object");p.add_argument("output")
    a=p.parse_args()
    candidate=json.loads(Path(a.candidate).read_text())["anatomical_landmarks"]
    anchors=json.loads(Path(a.anchors).read_text())
    points,report=register(candidate,anchors)
    source=Path(a.scene).resolve(strict=True);output=Path(a.output).resolve()
    if source.parent!=output.parent:raise ValueError("Keep output beside source")
    doc=bind_scene(json.loads(source.read_text()),a.object,points)
    doc["poseRegistration"]=report
    with output.open("x") as f:json.dump(doc,f,indent=2,allow_nan=False)
    print(json.dumps(report))
if __name__=="__main__":main()
