"""Technical acceptance, not subjective realism or reference superiority."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from PIL import Image,ImageChops,ImageStat
root=Path(sys.argv[1]);r=json.loads((root/"report.json").read_text())
if "--parametric" in sys.argv:
    assert r["parametric_character_generated"] and not r["source_asset_based"]
    assert len(r["projected_character_bounds"])==r["frame_count"]
    assert all(.02<=b[0]<b[2]<=.98 and .02<=b[1]<b[3]<=.98 for b in r["projected_character_bounds"])
else:assert r["source_asset_based"]
assert not r["human_generated_from_prompt"]
assert r["vertex_count"]>1000 and r["bone_count"]>=15 and r["action_count"]>=1 and r["packed_images"]>=1
assert r["bone_motion_max"]>1e-5
if "--require-cinematic" in sys.argv:
    assert r["cinematic_camera_motion"]
    frames=r["projected_character_bounds"]
    assert len(frames)==r["frame_count"]
    for i,fr in enumerate(frames,1):
        assert fr["frame"]==i and fr["camera"]==("Wide" if i<r["shot_cut"] else "Three-quarter")
        x0,y0,x1,y1=fr["normalized_bounds"]
        assert .02<=x0<x1<=.98 and .02<=y0<y1<=.98,fr
        assert .25<=fr["height_fraction"]<=.96,fr
    fit=r["auto_framing"]
    assert [v["camera"] for v in fit]==["Wide","Three-quarter"]
    assert all(0<v["lens_scale"]<=1 and 1<=v["attempts"]<=9 for v in fit)
    states=r["camera_states"]
    assert [v["camera"] for v in states]==["Wide","Wide","Three-quarter","Three-quarter"]
    for x,y in ((states[0],states[1]),(states[2],states[3])):
        assert x["dof"] and y["dof"] and min(x["focus_distance"],y["focus_distance"])>0
        assert y["lens"]>x["lens"] and sum((a-b)**2 for a,b in zip(x["location"],y["location"]))>1e-6
assert hashlib.sha256((root/"character.blend").read_bytes()).hexdigest()==r["blend_sha256"]
paths=[root/"frames"/f"frame{i:05d}.png" for i in range(1,r["frame_count"]+1)]
assert len(list((root/"frames").glob("*.png")))==len(paths)
images=[Image.open(p).convert("RGB") for p in paths]
assert all(im.size==(192,256) and max(ImageStat.Stat(im).stddev)>8 for im in images)
cut=r["shot_cut"]-1
difference=sum(ImageStat.Stat(ImageChops.difference(images[cut-1],images[cut])).mean)/3
assert difference>1, difference
if "--require-cinematic" in sys.argv:
    for x,y in ((images[0],images[cut-1]),(images[cut],images[-1])):
        assert sum(ImageStat.Stat(ImageChops.difference(x,y)).mean)/3>1
subprocess.run(["ffmpeg","-v","error","-framerate",str(r["fps"]),"-start_number","1","-i",str(root/"frames/frame%05d.png"),"-c:v","libx264","-pix_fmt","yuv420p","-movflags","+faststart",str(root/"video.mp4")],check=True)
subprocess.run(["ffmpeg","-v","error","-i",str(root/"video.mp4"),"-f","null","-"],check=True)
probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=nb_frames,width,height","-of","json",str(root/"video.mp4")]))
assert int(probe["streams"][0]["nb_frames"])==r["frame_count"]
print("Real clothed character rig, animation, two cameras, packed editable blend and video verified")
