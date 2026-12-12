"""Verify native refinement package and insert an edited segment into a lossless timeline."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from PIL import Image,ImageChops
from video_refine import prepare,composite

def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def verify_package(package):
    package=Path(package).resolve(strict=True)
    m=json.loads((package/"manifest.json").read_text())
    if m.get("schema")!="fusion3d.selected_refinement.v1":raise ValueError("Invalid manifest")
    count=m["count"];first=m["first_source_frame"];fps=m["fps"]
    if type(first) is not int or first<0 or type(count) is not int or not 5<=count<=81 or (count-1)%4 or type(fps) is not int or not 1<=fps<=60:raise ValueError("Invalid clip metadata")
    frames,masks=prepare(package/"frames",package/"masks",count)
    if len(m["frames"])!=count or frames[0].size!=(m["width"],m["height"]):raise ValueError("Manifest mismatch")
    for i,r in enumerate(m["frames"]):
        if r["local_frame"]!=i or r["source_frame"]!=first+i:raise ValueError("Frame index mismatch")
        if digest(package/"frames"/f"frame{i:05d}.ppm")!=r["frame_sha256"] or digest(package/"masks"/f"mask{i:05d}.png")!=r["mask_sha256"]:raise ValueError("Input hash mismatch")
        if masks[i].histogram()[255]!=r["selected_pixels"]:raise ValueError("Mask coverage mismatch")
    return m,frames,masks

def merge(package,edited,full,output,encode=True):
    package=Path(package).resolve(strict=True);edited=Path(edited).resolve(strict=True)
    full=Path(full).resolve(strict=True);output=Path(output).resolve()
    if output.exists():raise FileExistsError("Choose new output")
    m,source,masks=verify_package(package)
    first,count=m["first_source_frame"],m["count"]
    all_frames=sorted(full.glob("frame*.ppm"))
    if not first+count<=len(all_frames)<=10000:raise ValueError("Invalid full timeline")
    if [p.name for p in all_frames]!=[f"frame{i:05d}.ppm" for i in range(len(all_frames))]:raise ValueError("Full timeline must be contiguous from zero")
    hashes=[digest(p) for p in all_frames]
    if hashes[first:first+count]!=[r["frame_sha256"] for r in m["frames"]]:raise ValueError("Segment not from this native sequence")
    replacements=[]
    for i in range(count):
        with Image.open(edited/f"frame{i:05d}.png") as im:replacements.append(im.convert("RGB"))
    final=composite(source,replacements,masks)
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="fusion-merge-",dir=output.parent) as t:
        delivery=Path(t)/"delivery";delivery.mkdir()
        for i,p in enumerate(all_frames):
            with Image.open(p) as im:original=im.convert("RGB")
            if original.size!=source[0].size:raise ValueError("Full sequence dimensions differ")
            result=final[i-first] if first<=i<first+count else original
            if first<=i<first+count:
                protected=ImageChops.invert(masks[i-first])
                difference=ImageChops.difference(original,result)
                if any(ImageChops.multiply(c,protected).getbbox() for c in difference.split()):raise RuntimeError("Protected pixels changed")
            result.save(delivery/f"frame{i:05d}.png")
        if encode:
            video=delivery/"video.mp4"
            subprocess.run(["ffmpeg","-nostdin","-v","error","-framerate",str(m["fps"]),"-i",str(delivery/"frame%05d.png"),"-c:v","libx264","-pix_fmt","yuv420p","-movflags","+faststart",str(video)],check=True,timeout=600)
            info=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=nb_frames,width,height","-of","json",str(video)]))["streams"][0]
            if int(info["nb_frames"])!=len(all_frames) or (info["width"],info["height"])!=source[0].size:raise RuntimeError("Encoded frame count or dimensions mismatch")
            subprocess.run(["ffmpeg","-v","error","-i",str(video),"-f","null","-"],check=True,timeout=600)
        if hashes!=[digest(p) for p in all_frames]:raise RuntimeError("Native timeline changed")
        verify_package(package)
        (delivery/"merge-report.json").write_text(json.dumps({"schema":"fusion3d.refinement_merge.v1","source_scene_sha256":m["source_sha256"],"selected_object":m["selected_object"],"first_source_frame":first,"count":count,"total_frames":len(all_frames),"fps":m["fps"],"source_hashes":hashes,"protected_pixels_exact_in_png":True,"outside_segment_exact_in_png":True,"mp4_lossy":bool(encode),"actual_diffusion_execution_verified":False},indent=2))
        if output.exists():raise FileExistsError("Output exists")
        delivery.rename(output)
    return output

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("package");p.add_argument("edited");p.add_argument("full");p.add_argument("output")
    a=p.parse_args();print(merge(a.package,a.edited,a.full,a.output))
