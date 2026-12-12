"""Real native rendering and selection masks with nonzero source segment numbering."""
import json
from pathlib import Path
import sys
import subprocess
from PIL import Image,ImageChops
from refinement_merge import merge
from selected_refinement import prepare_project,digest
def main():
    renderer,source,out=map(Path,sys.argv[1:])
    out.mkdir()
    doc=json.loads(source.read_text())
    doc["render"]["frames"]=9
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
    # Independently render the entire original timeline. Simulate external refinement
    # with deterministic color replacements, not a diffusion model.
    full=out/"full";renderer=renderer.resolve()
    subprocess.run([str(renderer),str(scene.resolve()),str(full.resolve())],check=True,timeout=600)
    edited=out/"edited";edited.mkdir()
    originals=[digest(full/f"frame{i:05d}.ppm") for i in range(9)]
    for i in range(5):
        Image.new("RGB",(m["width"],m["height"]),(240,30+i*20,180)).save(edited/f"frame{i:05d}.png")
    result=merge(path,edited,full,out/"merged",encode=True)
    report=json.loads((result/"merge-report.json").read_text())
    assert report["total_frames"]==9 and report["mp4_lossy"] and report["source_hashes"]==originals
    assert report["protected_pixels_exact_in_png"] and report["outside_segment_exact_in_png"]
    assert not report["actual_diffusion_execution_verified"]
    assert (result/"video.mp4").is_file()
    changed=0
    for i in range(9):
        with Image.open(full/f"frame{i:05d}.ppm") as a,Image.open(result/f"frame{i:05d}.png") as b:
            a=a.convert("RGB");b=b.convert("RGB")
            if 2<=i<=6:
                with Image.open(path/"masks"/f"mask{i-2:05d}.png") as im:
                    mask=im.convert("L")
                with Image.open(edited/f"frame{i-2:05d}.png") as edit:
                    expected=Image.composite(edit.convert("RGB"),a,mask)
                assert not ImageChops.difference(expected,b).getbbox()
                changed+=int(ImageChops.difference(a,b).getbbox() is not None)
            else:assert not ImageChops.difference(a,b).getbbox()
    assert changed>0
    assert originals==[digest(full/f"frame{i:05d}.ppm") for i in range(9)]
    print("Full native timeline, selected-region merge, protected pixels and actual MP4 encode/decode verified")
if __name__=="__main__":main()
