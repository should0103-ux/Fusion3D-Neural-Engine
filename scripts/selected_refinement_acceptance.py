"""Real native rendering and selection masks with nonzero source segment numbering."""
import json
from pathlib import Path
import sys
from PIL import Image
from selected_refinement import prepare_project,digest
def main():
    renderer,source,out=map(Path,sys.argv[1:])
    out.mkdir()
    doc=json.loads(source.read_text())
    doc["render"]["frames"]=7
    scene=out/"scene.json";scene.write_text(json.dumps(doc))
    path=prepare_project(scene,out/"inputs","Subject",renderer,first=2,count=5)
    m=json.loads((path/"manifest.json").read_text())
    assert m["source_sha256"]==digest(scene) and m["first_source_frame"]==2 and m["count"]==5
    assert [f["source_frame"] for f in m["frames"]]==[2,3,4,5,6]
    assert not m["actual_diffusion_execution"] and any(f["selected_pixels"]>0 for f in m["frames"])
    for f in m["frames"]:
        i=f["local_frame"]
        assert f["frame_sha256"]==digest(path/"frames"/f"frame{i:05d}.ppm")
        assert f["mask_sha256"]==digest(path/"masks"/f"mask{i:05d}.png")
        with Image.open(path/"masks"/f"mask{i:05d}.png") as im:assert set(im.convert("L").getdata())<={0,255}
    print("Selected refinement native input package verified")
if __name__=="__main__":main()
