"""Prepare object-targeted video refinement inputs from the authoritative native scene."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from video_refine import prepare

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def prepare_project(scene,output,object_name,renderer,first=0,count=17,coverage=False):
    scene=Path(scene).resolve(strict=True);output=Path(output).resolve()
    renderer=Path(renderer).resolve(strict=True)
    if output.exists():raise FileExistsError("Choose new output directory")
    if not isinstance(object_name,str) or not object_name.strip():raise ValueError("Unique object name required")
    settings=json.loads(scene.read_text())["render"]
    if type(first) is not int or type(count) is not int or first<0 or not 5<=count<=81 or (count-1)%4 or first+count>settings["frames"]:raise ValueError("Invalid refinement frame range")
    w,h=settings["width"],settings["height"]
    if not 128<=w<=832 or not 128<=h<=832 or w%16 or h%16 or w*h>832*480:raise ValueError("Refinement dimensions unsupported")
    if not 1<=settings["fps"]<=60:raise ValueError("Refinement frame rate unsupported")
    source_hash=digest(scene)
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="fusion-selected-",dir=output.parent) as tmp:
        work=Path(tmp)/"delivery";work.mkdir()
        native=work/"frames";masks=work/"masks"
        last=first+count-1
        subprocess.run([str(renderer),"--mask-coverage" if coverage else "--mask-object",object_name,str(scene),str(masks),str(first),str(last)],check=True,timeout=600)
        subprocess.run([str(renderer),str(scene),str(native),str(first),str(last)],check=True,timeout=600)
        # Normalize local segment numbering without overwriting original scene or external frames.
        for directory,prefix,suffix in ((native,"frame","ppm"),(masks,"mask","png")):
            if len(list(directory.glob(f"{prefix}*.{suffix}")))!=count:raise RuntimeError("Incomplete render")
            if first:
                for i in range(count):
                    (directory/f"{prefix}{first+i:05d}.{suffix}").rename(directory/f"{prefix}{i:05d}.{suffix}")
        frames,mask_images=prepare(native,masks,count)
        if digest(scene)!=source_hash:raise RuntimeError("Scene changed during preparation")
        report={"schema":"fusion3d.selected_refinement.v1","source_sha256":source_hash,"selected_object":object_name,
                "first_source_frame":first,"count":count,"fps":settings["fps"],"width":w,"height":h,
                "frames":[{"local_frame":i,"source_frame":first+i,
                           "frame_sha256":digest(native/f"frame{i:05d}.ppm"),"mask_sha256":digest(masks/f"mask{i:05d}.png"),
                           "selected_pixels":int(m.histogram()[255])} for i,m in enumerate(mask_images)],
                "actual_diffusion_execution":False,"mask_mode":"sampled shutter and lens first-hit union" if coverage else "pixel-center first visible surface"}
        (work/"manifest.json").write_text(json.dumps(report,indent=2))
        if output.exists():raise FileExistsError("Output exists")
        work.rename(output)
    return output

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("scene");p.add_argument("object_name");p.add_argument("output")
    p.add_argument("--renderer",default="build/FusionDocumentRender");p.add_argument("--first",type=int,default=0);p.add_argument("--count",type=int,default=17);p.add_argument("--coverage",action="store_true")
    a=p.parse_args();print(prepare_project(a.scene,a.output,a.object_name,a.renderer,a.first,a.count,a.coverage))
