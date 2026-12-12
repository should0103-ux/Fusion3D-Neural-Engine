"""Fusion3D end-to-end local project render and video export."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
def integer(obj,key,lo,hi):
    value=obj.get(key)
    if type(value) is not int or not lo<=value<=hi:raise ValueError("Invalid "+key)
    return value

def settings(doc,backend,quality):
    if backend not in ("cpu","vulkan","cycles") or quality not in ("source","quick"):raise ValueError("Invalid backend or quality")
    r=doc["render"]
    for k,lo,hi in (("width",16,4096),("height",16,4096),("fps",1,120),("frames",1,10000),("samples",1,1024)):
        integer(r,k,lo,hi)
    if quality=="quick":
        factor=min(1,320/r["width"],320/r["height"])
        for k in ("width","height"):r[k]=max(16,int(r[k]*factor)//2*2)
        r["samples"]=min(r["samples"],8)
        r["temporalSteps"]=min(r.get("temporalSteps",1),r["samples"])
        r["computeSamples"]=min(r.get("computeSamples",4),8)
        r["computeBounces"]=min(r.get("computeBounces",2),2)
    if r["width"]%2 or r["height"]%2:raise ValueError("MP4 dimensions must be even")
    if backend in ("vulkan","cycles") and r["frames"]>240:raise ValueError("Selected backend currently supports at most 240 frames")
    if backend=="cycles" and r.get("shutter",0)>0 and r.get("temporalSteps",1)>1:raise ValueError("Cycles bridge does not yet support temporal motion blur; select CPU or author a sharp scene")
    return r

def hash_file(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def storage_budget(r,backend):
    # Raw frame storage plus a conservative allowance for encoded output.
    # Cycles retains its evaluated scene package; this estimate is not a hard quota.
    pixels=r["width"]*r["height"]*r["frames"]
    frame_bytes=pixels*(4 if backend=="cycles" else 3)+r["frames"]*4096
    if backend=="cycles":frame_bytes*=2
    return frame_bytes+max(16*1024*1024,pixels)+64*1024*1024

def require_storage(r,backend,directory):
    needed=storage_budget(r,backend)
    available=shutil.disk_usage(directory).free
    if available<needed:
        raise OSError(f"Insufficient render storage: estimated {needed} bytes, {available} available")
    return needed

def command(args,timeout):
    subprocess.run([str(x) for x in args],check=True,timeout=timeout)

def export_project(scene,output,build=ROOT/"build",backend="cpu",quality="source",timeout=900,cycles=None):
    scene=Path(scene).resolve(strict=True);output=Path(output).resolve();build=Path(build).resolve()
    if output.exists():raise FileExistsError("Choose a new output directory")
    if scene.stat().st_size>32*1024*1024:raise ValueError("Scene document too large")
    source_hash=hash_file(scene)
    doc=json.loads(scene.read_text())
    r=settings(doc,backend,quality)
    executable=build/("FusionDocumentRender" if backend in ("cpu","cycles") else "FusionComputePreview")
    shader=build/"preview.comp.spv"
    if not executable.is_file() or (backend=="vulkan" and not shader.is_file()):raise RuntimeError("Build the selected native renderer first")
    if backend=="cycles":
        if cycles is None:raise ValueError("Provide the standalone Cycles executable with --cycles")
        cycles=Path(cycles).resolve(strict=True)
        if not cycles.is_file():raise ValueError("Invalid Cycles executable")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):raise RuntimeError("FFmpeg and FFprobe required")
    output.parent.mkdir(parents=True,exist_ok=True)
    estimated_storage=require_storage(r,backend,output.parent)
    # Keep temporary document beside original so all relative assets still resolve.
    temp_scene=None
    try:
        with tempfile.NamedTemporaryFile(mode="w",suffix=".json",prefix=".fusion-render-",dir=scene.parent,delete=False) as f:
            temp_scene=Path(f.name);json.dump(doc,f,allow_nan=False)
        with tempfile.TemporaryDirectory(prefix="fusion-export-",dir=output.parent) as directory:
            work=Path(directory);frames=work/"frames"
            start=time.monotonic()
            if backend=="cycles":
                from cycles_render import run
                run(temp_scene,frames,executable,cycles,0,r["frames"]-1)
                suffix="png"
            else:
                frames.mkdir()
                args=[executable,temp_scene,frames] if backend=="cpu" else [executable,temp_scene,shader,frames]
                command(args,timeout)
                suffix="ppm"
            expected={f"frame{i:05d}.{suffix}" for i in range(r["frames"])}
            if {p.name for p in frames.glob(f"frame*.{suffix}")}!=expected:raise RuntimeError("Unexpected rendered frame sequence")
            video=work/"video.mp4"
            command(["ffmpeg","-hide_banner","-loglevel","error","-nostdin","-framerate",r["fps"],"-i",frames/f"frame%05d.{suffix}","-c:v","libx264","-pix_fmt","yuv420p","-movflags","+faststart",video],timeout)
            command(["ffmpeg","-v","error","-i",video,"-f","null","-"],timeout)
            result=subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=width,height,nb_frames,codec_name","-of","json",str(video)],check=True,capture_output=True,text=True,timeout=30)
            stream=json.loads(result.stdout)["streams"][0]
            if stream["width"]!=r["width"] or stream["height"]!=r["height"] or int(stream["nb_frames"])!=r["frames"]:raise RuntimeError("Encoded video does not match scene")
            if hash_file(scene)!=source_hash:raise RuntimeError("Source scene changed")
            delivery=work/"delivery";delivery.mkdir()
            if backend=="cycles":
                shutil.copytree(frames,delivery/"cycles-scene")
            shutil.move(video,delivery/"video.mp4")
            (delivery/"render-settings.json").write_text(json.dumps(r,indent=2))
            (delivery/"report.json").write_text(json.dumps({"backend":backend,"quality":quality,"source_scene":str(scene),"source_sha256":source_hash,"video":stream,"estimated_storage_bytes":estimated_storage,"elapsed_seconds":round(time.monotonic()-start,3),"editable_source_preserved":True},indent=2))
            if output.exists():raise FileExistsError("Output already exists")
            delivery.rename(output)
    finally:
        if temp_scene is not None:temp_scene.unlink(missing_ok=True)
    return output/"video.mp4"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("scene");p.add_argument("output");p.add_argument("--build",default=str(ROOT/"build"))
    p.add_argument("--backend",choices=("cpu","vulkan","cycles"),default="cpu");p.add_argument("--quality",choices=("source","quick"),default="source")
    p.add_argument("--timeout",type=int,default=900)
    p.add_argument("--cycles",help="Local standalone Cycles executable")
    a=p.parse_args()
    if not 1<=a.timeout<=7200:p.error("Invalid timeout")
    print(export_project(a.scene,a.output,a.build,a.backend,a.quality,a.timeout,a.cycles))
if __name__=="__main__":main()
