import json
from pathlib import Path
import sys
from production import assemble,hash_file

def main():
    source,output,build=map(Path,sys.argv[1:])
    shots=json.loads(source.read_text())
    result=assemble(shots,output,build,width=160,height=128,fps=24,samples=4)
    report=json.loads((output/"production-report.json").read_text())
    assert result.is_file() and report["total_frames"]==16
    assert report["video"]["nb_frames"]=="16"
    assert report["video_sha256"]==hash_file(result)
    assert [r["first_frame"] for r in report["shots"]]==[0,8]
    for r in report["shots"]:
        scene=output/r["scene"];assert hash_file(scene)==r["scene_sha256"]
    assert report["actual_model_inference_verified"] is False
    print("Two-shot editable production package and final video verified")
if __name__=="__main__":main()
