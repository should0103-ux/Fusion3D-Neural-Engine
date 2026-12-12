"""Synthetic alignment/track regression; actual model capture is tested separately."""
import copy
import json
from pathlib import Path
import sys
from humanoid_fixture import make_scene,landmarks
from pose_video import apply

base=make_scene();original=copy.deepcopy(base)
pts=landmarks()
# Introduce a non-coplanar reference point to make the alignment observable.
pts["head"][2]=.2
second=copy.deepcopy(pts);second["left_wrist"]=[-.7,1.9,0]
report={"schema":"fusion3d.pose_video.v1","frames":[{"time":0,"landmarks":pts},{"time":.5,"landmarks":second}]}
out,fit=apply(base,"Humanoid fixture",report,pts,["left_wrist"])
assert base==original and fit["relative_rmse"]<1e-6
track=out["objects"][0]["rig"]["ik"][0]["target"]["keys"]
assert len(track)==2 and max(abs(a-b) for a,b in zip(track[1]["value"],second["left_wrist"]))<1e-6
if len(sys.argv)>1:
    captured=json.loads(Path(sys.argv[1]).read_text())
    assert captured["actual_model_execution"] and len(captured["frames"])>=2
    assert all(len(f["landmarks"])==19 for f in captured["frames"])
    assert captured["frames"][0]["time"]==0 and captured["frames"][-1]["time"]>0
print("Pose video alignment and editable target tracks verified")
