"""Actual pretrained image inference + synthetic morph geometry binding smoke test."""
import json
from pathlib import Path
import sys
from face_capture import capture,apply_capture
def main():
    source,model,out=map(Path,sys.argv[1:])
    out.mkdir()
    report=capture(source,model)
    scores=report["frames"][0]["scores"]
    assert report["actual_model_execution"] and len(scores)==52 and "jawOpen" in scores
    # Map real inferred score to known test morph, not generated human geometry.
    target=max((k for k in scores if k!="_neutral"),key=scores.get)
    if scores[target]<=0:raise RuntimeError("No positive non-neutral expression")
    doc={"render":{"width":160,"height":120,"fps":24,"frames":1,"samples":8},
         "camera":{"position":[0,0,-5],"target":[0,0,0],"fov":35},
         "objects":[{"type":"sphere","name":"Head","position":[0,0,0],"radius":.9,"material":{"albedo":[.2,.45,.65]}},
         {"name":"Face","type":"mesh","position":[0,-.25,-.9],"vertices":[[-.3,-.035,0],[.3,-.035,0],[.3,.035,0],[-.3,.035,0]],"faces":[[0,1,2],[0,2,3]],"material":{"albedo":[.03,.02,.025]},"morphs":[{"name":"expression","weight":0,"delta":[[0,-.16,0],[0,-.16,0],[0,.16,0],[0,.16,0]]}]}]}
    result=apply_capture(doc,"Face",report,{target:"expression"})
    assert result["objects"][1]["morphs"][0]["weight"]["keys"][0]["value"]==scores[target]
    (out/"report.json").write_text(json.dumps(report,indent=2))
    (out/"scene.json").write_text(json.dumps(result,indent=2))
    print("Actual face model scores:",len(scores),"mapped channel:",target)
if __name__=="__main__":main()
