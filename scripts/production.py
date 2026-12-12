"""Compile an authored storyboard or local model scene into editable shots and one video."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
import time
from fusion_render import ROOT, export_project, integer
from production_audio import narration_clip, concatenate, sample_boundary, RATE, piper_identity
from production_assets import snapshot
from character_identity import check_shot
from world_registry import materialize as materialize_world
from production_captions import caption_text,write_captions
sys.path.insert(0,str(ROOT/"editor"))
from ai_scene import compile_plan, generate_scene

def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def assemble(shots, output, build=ROOT/"build", backend="cpu", quality="source", cycles=None,
             width=320,height=240,fps=24,samples=8,model_endpoint=None,model_name="local",narration_voice="en-us",narration_rate=160,workers=1,scene_root=None,world_registry=None,pretrained_planner=False,piper_model=None):
    if pretrained_planner and model_endpoint:raise ValueError("Choose only one AI planner backend")
    planner=None
    if piper_model is not None and (narration_voice!="en-us" or narration_rate!=160):raise ValueError("Piper model selects its own voice and default speed; do not set eSpeak-specific options")
    narration_model=piper_identity(piper_model) if piper_model is not None else None
    if type(workers) is not int or not 1<=workers<=4:raise ValueError("Workers must be 1–4")
    if workers>1 and backend!="cpu":raise ValueError("Parallel shot rendering currently supports CPU only; use one worker for GPU/Cycles")
    output=Path(output).resolve()
    if output.exists():raise FileExistsError("Choose new output directory")
    cfg={"width":width,"height":height,"fps":fps,"samples":samples}
    for k,lo,hi in (("width",16,4096),("height",16,4096),("fps",1,60),("samples",1,1024)):
        integer(cfg,k,lo,hi)
    if width%2 or height%2:raise ValueError("Even dimensions required")
    if not isinstance(shots,list) or not 1<=len(shots)<=24:raise ValueError("Expected 1 to 24 shots")
    audio_enabled=any(isinstance(s,dict) and "narration" in s for s in shots)
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="fusion-production-",dir=output.parent) as tmp:
        project=Path(tmp)/"project";project.mkdir()
        records=[];total=0;concat=[];audio_clips=[];jobs=[];identity_ledger={}
        for i,shot in enumerate(shots):
            if not isinstance(shot,dict):raise ValueError("Invalid shot")
            caption_text(shot)
            frames=integer(shot,"frames",1,240)
            if total+frames>2400:raise ValueError("Storyboard exceeds frame budget")
            if sum(k in shot for k in ("plan","prompt","nativeScene","worldScene"))!=1:raise ValueError("Use exactly one plan, prompt, nativeScene or worldScene")
            folder=project/f"shot-{i:03d}";folder.mkdir()
            native=None;model_record=None
            if "plan" in shot:
                scene=compile_plan(shot["plan"]);origin="authored_plan"
            elif "nativeScene" in shot or "worldScene" in shot:
                if "worldScene" in shot:
                    if world_registry is None:raise ValueError("World registry required")
                    scene,native=materialize_world(world_registry,shot["worldScene"],folder);origin="world_scene"
                    if "cameraOverride" in shot:
                        if not isinstance(shot["cameraOverride"],dict):raise ValueError("Expected native camera object")
                        scene["camera"]=shot["cameraOverride"]
                        scene.pop("shots",None)
                        native["camera_override"]=True
                else:
                    if scene_root is None:raise ValueError("Native scene root required")
                    scene,native=snapshot(shot["nativeScene"],scene_root,folder);origin="native_scene"
                if integer(scene["render"],"fps",1,120)!=fps:raise ValueError("Native scene FPS must match production FPS")
                if frames>integer(scene["render"],"frames",1,10000):raise ValueError("Shot exceeds native timeline")
                if scene["render"].get("temporalSteps",1)>samples:raise ValueError("Production samples must cover native temporal steps")
            else:
                if pretrained_planner:
                    if planner is None:
                        from local_scene_model import LocalPlanner
                        planner=LocalPlanner()
                    scene=planner.infer(shot["prompt"],folder/"model")
                    model_record=json.loads((folder/"model/report.json").read_text())
                    model_record["raw_response"]="model/raw-response.txt"
                    model_record["original_scene"]="model/scene.json"
                    origin="pretrained_local_model"
                else:
                    if not model_endpoint:raise ValueError("Local model endpoint or pretrained planner required for prompts")
                    scene=generate_scene(shot["prompt"],model_endpoint,model_name);origin="local_model_response"
            scene["render"].update(cfg,frames=frames)
            # Original planner uses a one-second motion track; retime to visible shot duration.
            duration=max(1,frames-1)/fps
            def retime(value):
                if isinstance(value,dict):
                    if "keys" in value:
                        for key in value["keys"]:key["time"]*=duration
                    else:
                        for child in value.values():retime(child)
                elif isinstance(value,list):
                    for child in value:retime(child)
            if native is None:retime(scene)
            if audio_enabled:
                clip=folder/"narration.wav"
                narration_clip(shot.get("narration",""),clip,sample_boundary(total+frames,fps)-sample_boundary(total,fps),narration_voice,narration_rate,piper_model=piper_model)
                audio_clips.append(clip)
            identities=check_shot(shot.get("characterIds",{}),scene,folder,identity_ledger,i)
            path=folder/"scene.json";path.write_text(json.dumps(scene,indent=2,allow_nan=False))
            jobs.append((i,path,folder))
            concat.append(f"file 'shot-{i:03d}/render/video.mp4'")
            records.append({"shot":i,"origin":origin,"first_frame":total,"frames":frames,
                            "scene":f"shot-{i:03d}/scene.json","scene_sha256":hash_file(path)})
            if model_record is not None:records[-1]["model_inference"]=model_record
            if identities:records[-1]["character_identities"]=identities
            if native is not None:records[-1]["native_source"]=native
            if audio_enabled:
                records[-1]["audio_sha256"]=hash_file(audio_clips[-1])
            total+=frames

        # Planning and TTS stay ordered. Only isolated shot rendering runs concurrently.
        # Each task owns its scene folder; final concatenation follows original storyboard order.
        def render_shot(job):
            i,path,folder=job
            started=time.monotonic()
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
            return i,hash_file(video),started,time.monotonic()

        active_workers=min(workers,len(jobs))
        clock=time.monotonic()
        if active_workers==1:
            completed=[render_shot(job) for job in jobs]
        else:
            with ThreadPoolExecutor(max_workers=active_workers,thread_name_prefix="fusion-shot") as pool:
                completed=list(pool.map(render_shot,jobs))
        elapsed=time.monotonic()-clock
        for i,digest,started,finished in completed:
            records[i]["video_sha256"]=digest
            records[i]["render_started_seconds"]=round(started-clock,6)
            records[i]["render_finished_seconds"]=round(finished-clock,6)
            if hash_file(project/records[i]["scene"])!=records[i]["scene_sha256"]:raise RuntimeError("Shot source changed")
            for asset in records[i].get("native_source",{}).get("assets",[]):
                if hash_file(jobs[i][2]/asset["packaged"])!=asset["sha256"]:raise RuntimeError("Packaged asset changed")
        overlap=any(max(a[2],b[2])<min(a[3],b[3]) for i,a in enumerate(completed) for b in completed[i+1:])
        listing=project/"concat.txt";listing.write_text("\n".join(concat)+"\n")
        final=project/"video.mp4"
        subprocess.run(["ffmpeg","-nostdin","-v","error","-f","concat","-safe","1","-i",str(listing),"-c","copy","-movflags","+faststart",str(final)],check=True,timeout=300)
        if audio_enabled:
            pcm=project/"narration.wav";concatenate(audio_clips,pcm,sample_boundary(total,fps))
            silent=project/"silent.mp4";final.rename(silent)
            subprocess.run(["ffmpeg","-nostdin","-v","error","-i",str(silent),"-i",str(pcm),"-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-movflags","+faststart",str(final)],check=True,timeout=300)
            silent.unlink()
            audio=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","a:0","-show_entries","stream=codec_name,duration,sample_rate","-of","json",str(final)]))["streams"]
            if len(audio)!=1 or audio[0]["codec_name"]!="aac" or abs(float(audio[0]["duration"])-total/fps)>.05:raise RuntimeError("Narration stream duration mismatch")
        captions=project/"captions.srt"
        cues=write_captions(shots,records,fps,captions)
        if cues:
            uncaptioned=project/"uncaptioned.mp4";final.rename(uncaptioned)
            subprocess.run(["ffmpeg","-nostdin","-v","error","-i",str(uncaptioned),"-i",str(captions),
                "-map","0:v:0","-map","0:a:0?","-map","1:s:0","-c:v","copy","-c:a","copy","-c:s","mov_text",
                "-metadata:s:s:0","title=Captions","-disposition:s:0","default","-movflags","+faststart",str(final)],check=True,timeout=300)
            uncaptioned.unlink()
            subs=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","s:0","-show_entries","stream=codec_name","-of","json",str(final)]))["streams"]
            if len(subs)!=1 or subs[0]["codec_name"]!="mov_text":raise RuntimeError("Missing subtitle track")
            decoded=subprocess.check_output(["ffmpeg","-v","error","-i",str(final),"-map","0:s:0","-f","srt","-"]).decode("utf-8")
            if any(c["text"] not in decoded for c in cues):raise RuntimeError("Subtitle text changed")
        if audio_enabled:
            audio_after=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","a:0","-show_entries","stream=codec_name,duration","-of","json",str(final)]))["streams"]
            if len(audio_after)!=1 or audio_after[0]["codec_name"]!="aac" or abs(float(audio_after[0]["duration"])-total/fps)>.05:raise RuntimeError("Final audio stream mismatch")
        subprocess.run(["ffmpeg","-v","error","-i",str(final),"-f","null","-"],check=True,timeout=300)
        streams=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=nb_frames,width,height,codec_name","-of","json",str(final)]))["streams"]
        expected=json.loads((project/"shot-000/render/report.json").read_text())["video"]
        if len(streams)!=1 or int(streams[0]["nb_frames"])!=total or any(streams[0][k]!=expected[k] for k in ("width","height","codec_name")):raise RuntimeError("Final video stream mismatch")
        (project/"storyboard.json").write_text(json.dumps(shots,indent=2,allow_nan=False))
        (project/"production-report.json").write_text(json.dumps({"schema":"fusion3d.production.v1","backend":backend,"quality":quality,"fps":fps,
          "shots":records,"render_workers":active_workers,"render_tasks_overlapped":overlap,"render_elapsed_seconds":round(elapsed,3),"total_frames":total,"video":streams[0],"video_sha256":hash_file(final),
          "editable_scenes_preserved":True,"character_identity_ledger":identity_ledger,"caption_count":len(cues),"captions_included":bool(cues),"caption_timing":"shot_boundaries","captions_sha256":hash_file(captions) if cues else None,"actual_model_inference_verified":any(s["origin"]=="pretrained_local_model" for s in records),"audio_included":audio_enabled,"narration_backend":("piper" if piper_model is not None else "espeak-ng") if audio_enabled else None,"narration_model":narration_model if audio_enabled else None,"narration_sample_count":sample_boundary(total,fps) if audio_enabled else 0},indent=2))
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
    p.add_argument("--pretrained-planner",action="store_true",help="Run pinned local CPU model for prompt shots")
    p.add_argument("--model-endpoint");p.add_argument("--model-name",default="local")
    p.add_argument("--piper-model",help="Optional local Piper ONNX voice model with adjacent config")
    p.add_argument("--narration-voice",default="en-us");p.add_argument("--narration-rate",type=int,default=160)
    p.add_argument("--workers",type=int,default=1,help="Independent CPU shot renders, 1–4")
    p.add_argument("--world-registry",help="Local content-addressed scene library")
    a=p.parse_args()
    source=Path(a.storyboard)
    if source.stat().st_size>1024*1024:raise ValueError("Storyboard too large")
    print(assemble(json.loads(source.read_text()),a.output,a.build,a.backend,a.quality,a.cycles,a.width,a.height,a.fps,a.samples,a.model_endpoint,a.model_name,a.narration_voice,a.narration_rate,a.workers,source.resolve().parent,a.world_registry,a.pretrained_planner,a.piper_model))
