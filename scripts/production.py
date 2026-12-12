"""Compile an authored storyboard or local model scene into editable shots and one video."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from fusion_render import ROOT, export_project, integer
sys.path.insert(0,str(ROOT/"editor"))
from ai_scene import compile_plan, generate_scene

def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def assemble(shots, output, build=ROOT/"build", backend="cpu", quality="source", cycles=None,
             width=320,height=240,fps=24,samples=8,model_endpoint=None,model_name="local"):
    output=Path(output).resolve()
    if output.exists():raise FileExistsError("Choose new output directory")
    cfg={"width":width,"height":height,"fps":fps,"samples":samples}
    for k,lo,hi in (("width",16,4096),("height",16,4096),("fps",1,60),("samples",1,1024)):
        integer(cfg,k,lo,hi)
    if width%2 or height%2:raise ValueError("Even dimensions required")
    if not isinstance(shots,list) or not 1<=len(shots)<=24:raise ValueError("Expected 1 to 24 shots")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="fusion-production-",dir=output.parent) as tmp:
        project=Path(tmp)/"project";project.mkdir()
        records=[];total=0;concat=[]
        for i,shot in enumerate(shots):
            if not isinstance(shot,dict):raise ValueError("Invalid shot")
            frames=integer(shot,"frames",1,240)
            if total+frames>2400:raise ValueError("Storyboard exceeds frame budget")
            if ("plan" in shot)==("prompt" in shot):raise ValueError("Use exactly one plan or prompt")
            if "plan" in shot:
                scene=compile_plan(shot["plan"]);origin="authored_plan"
            else:
                if not model_endpoint:raise ValueError("Local model endpoint required for prompts")
                scene=generate_scene(shot["prompt"],model_endpoint,model_name);origin="local_model_response"
            scene["render"].update(cfg,frames=frames)
            # Original planner uses a one-second motion track; retime to visible shot duration.
            duration=max(1,frames-1)/fps
            for obj in scene["objects"]:
                for field in ("position","rotation"):
                    track=obj.get(field)
                    if isinstance(track,dict):
                        for key in track["keys"]:key["time"]*=duration
            folder=project/f"shot-{i:03d}";folder.mkdir()
            path=folder/"scene.json";path.write_text(json.dumps(scene,indent=2,allow_nan=False))
            export_project(path,folder/"render",build,backend,quality,cycles=cycles)
            report_path=folder/"render/report.json"
            report=json.loads(report_path.read_text())
            video=folder/"render/video.mp4"
            report["source_scene"]="../scene.json";report_path.write_text(json.dumps(report,indent=2))
            if backend=="cycles":
                meta=folder/"render/cycles-scene/report.json"
                if meta.is_file():
                    data=json.loads(meta.read_text())
                    data["source_description"]="Evaluated temporary render-settings variant"
                    meta.write_text(json.dumps(data,indent=2))
            concat.append(f"file 'shot-{i:03d}/render/video.mp4'")
            records.append({"shot":i,"origin":origin,"first_frame":total,"frames":frames,
                            "scene":f"shot-{i:03d}/scene.json","scene_sha256":hash_file(path),
                            "video_sha256":hash_file(video)})
            total+=frames
        listing=project/"concat.txt";listing.write_text("\n".join(concat)+"\n")
        final=project/"video.mp4"
        subprocess.run(["ffmpeg","-nostdin","-v","error","-f","concat","-safe","1","-i",str(listing),"-c","copy","-movflags","+faststart",str(final)],check=True,timeout=300)
        subprocess.run(["ffmpeg","-v","error","-i",str(final),"-f","null","-"],check=True,timeout=300)
        streams=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=nb_frames,width,height,codec_name","-of","json",str(final)]))["streams"]
        expected=json.loads((project/"shot-000/render/report.json").read_text())["video"]
        if len(streams)!=1 or int(streams[0]["nb_frames"])!=total or any(streams[0][k]!=expected[k] for k in ("width","height","codec_name")):raise RuntimeError("Final video stream mismatch")
        (project/"storyboard.json").write_text(json.dumps(shots,indent=2,allow_nan=False))
        (project/"production-report.json").write_text(json.dumps({"schema":"fusion3d.production.v1","backend":backend,"quality":quality,"fps":fps,
          "shots":records,"total_frames":total,"video":streams[0],"video_sha256":hash_file(final),
          "editable_scenes_preserved":True,"actual_model_inference_verified":False,"audio_included":False},indent=2))
        if output.exists():raise FileExistsError("Output exists")
        project.rename(output)
    return output/"video.mp4"

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("storyboard");p.add_argument("output")
    p.add_argument("--build",default=str(ROOT/"build"))
    p.add_argument("--backend",choices=("cpu","vulkan","cycles"),default="cpu")
    p.add_argument("--quality",choices=("source","quick"),default="source")
    p.add_argument("--cycles")
    p.add_argument("--width",type=int,default=320);p.add_argument("--height",type=int,default=240)
    p.add_argument("--fps",type=int,default=24);p.add_argument("--samples",type=int,default=8)
    p.add_argument("--model-endpoint");p.add_argument("--model-name",default="local")
    a=p.parse_args()
    source=Path(a.storyboard)
    if source.stat().st_size>1024*1024:raise ValueError("Storyboard too large")
    print(assemble(json.loads(source.read_text()),a.output,a.build,a.backend,a.quality,a.cycles,a.width,a.height,a.fps,a.samples,a.model_endpoint,a.model_name))
