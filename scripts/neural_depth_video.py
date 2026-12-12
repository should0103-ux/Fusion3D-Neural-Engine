"""Verify the actual neural mesh through both native render backends."""
import json
from pathlib import Path
import sys
from fusion_render import export_project
def main():
    root=Path(sys.argv[1]).resolve();build=Path(sys.argv[2]).resolve()
    scene=root/"project"/"scene.json"
    source=scene.read_bytes()
    report=json.loads((scene.parent/"report.json").read_text())
    if not report["provenance"].get("actual_pretrained_execution") or report["triangles"]<100:
        raise RuntimeError("Expected genuine neural fixture")
    for backend in ("cpu","vulkan"):
        output=root/("render-"+backend)
        video=export_project(scene,output,build,backend,"quick",timeout=600)
        if video.stat().st_size<1000:raise RuntimeError("Invalid video output")
        r=json.loads((output/"report.json").read_text())
        if int(r["video"]["nb_frames"])!=24:raise RuntimeError("Incorrect video length")
        r["source_scene"]="../project/scene.json"
        (output/"report.json").write_text(json.dumps(r,indent=2))
    if scene.read_bytes()!=source:raise RuntimeError("Editable source altered")
if __name__=="__main__":main()
