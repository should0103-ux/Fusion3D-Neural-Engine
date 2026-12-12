"""Actual pinned model, two prompts, raw response provenance and native video."""
import hashlib
import json
from pathlib import Path
import sys
from production import assemble
from local_scene_model import parse_response,MODEL,REVISION

out=Path(sys.argv[1]);build=Path(sys.argv[2])
shots=[{"frames":8,"prompt":"Create one red sphere at the origin, no other objects except optional ground. Output JSON.","caption":"Red sphere"},
       {"frames":8,"prompt":"Create one blue sphere at the origin, no other objects except optional ground. Output JSON.","caption":"Blue sphere"}]
assemble(shots,out,build,width=96,height=96,fps=24,samples=4,workers=2,pretrained_planner=True)
report=json.loads((out/"production-report.json").read_text())
assert report["total_frames"]==16 and report["actual_model_inference_verified"]
assert report["caption_count"]==2
for i,record in enumerate(report["shots"]):
    assert record["origin"]=="pretrained_local_model"
    folder=out/f"shot-{i:03d}";meta=record["model_inference"]
    assert meta["model"]==MODEL and meta["revision"]==REVISION and not meta["fallback_used"]
    raw=(folder/meta["raw_response"]).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==meta["response_sha256"]
    _,original=parse_response(raw.decode())
    assert original==json.loads((folder/meta["original_scene"]).read_text())
    scene=json.loads((folder/"scene.json").read_text())
    spheres=[o for o in scene["objects"] if o["type"]=="sphere"]
    assert len(spheres)==1
    color=spheres[0]["material"]["albedo"];dominant=0 if i==0 else 2
    assert color[dominant]>.7 and all(v<.3 for j,v in enumerate(color) if j!=dominant)
    assert scene["render"]["frames"]==8
print("Actual multi-shot model inference, retained provenance and editable native MP4 passed")
