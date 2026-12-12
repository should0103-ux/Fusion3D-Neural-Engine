"""Attach exact shot-timed local narration and editable captions to an accepted Blender studio video."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from production_audio import narration_clip, concatenate, sample_boundary, piper_identity
from production_captions import write_captions

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def probe(path,kind):
    streams=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams",kind,"-show_entries","stream=codec_name,nb_frames,duration,width,height","-of","json",str(path)],timeout=60))["streams"]
    if len(streams)!=1:raise ValueError("Expected exactly one selected stream")
    return streams[0]

def deliver(studio,script,output,piper=None):
    studio=Path(studio).resolve(strict=True);out=Path(output).resolve()
    if out.exists():raise FileExistsError("Choose new output directory")
    report=json.loads((studio/"report.json").read_text())
    if report["schema"]!="fusion3d.character_studio.v1":raise ValueError("Invalid studio report")
    fps=report["fps"];count=report["frame_count"];cut=report["shot_cut"]-1
    if type(fps) is not int or not 1<=fps<=60 or type(count) is not int or not 8<=count<=120 or type(cut) is not int or not 0<cut<count:raise ValueError("Invalid timeline")
    if not isinstance(script,list) or len(script)!=2 or any(not isinstance(s,dict) or set(s)-{"narration","caption"} for s in script):raise ValueError("Expected two narration/caption shot records")
    video=studio/"video.mp4";blend=studio/"character.blend"
    source_video=digest(video);source_blend=digest(blend)
    if source_blend!=report["blend_sha256"] or int(probe(video,"v:0")["nb_frames"])!=count:raise ValueError("Studio source mismatch")
    records=[{"first_frame":0,"frames":cut},{"first_frame":cut,"frames":count-cut}]
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="studio-delivery-",dir=out.parent) as tmp:
        stage=Path(tmp)/"delivery";stage.mkdir()
        cues=write_captions(script,records,fps,stage/"captions.srt")
        clips=[]
        for i,(shot,r) in enumerate(zip(script,records)):
            folder=stage/f"shot-{i:03d}";folder.mkdir()
            clip=folder/"narration.wav"
            narration_clip(shot.get("narration",""),clip,sample_boundary(r["first_frame"]+r["frames"],fps)-sample_boundary(r["first_frame"],fps),piper_model=piper)
            clips.append(clip)
        audio=stage/"narration.wav";concatenate(clips,audio,sample_boundary(count,fps))
        result=stage/"video.mp4"
        args=["ffmpeg","-nostdin","-v","error","-i",str(video),"-i",str(audio)]
        if cues:args+=["-i",str(stage/"captions.srt")]
        args+=["-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac"]
        if cues:args+=["-map","2:s:0","-c:s","mov_text","-disposition:s:0","default"]
        subprocess.run(args+["-movflags","+faststart",str(result)],check=True,timeout=120)
        final_video=probe(result,"v:0");final_audio=probe(result,"a:0")
        if int(final_video["nb_frames"])!=count or final_audio["codec_name"]!="aac" or abs(float(final_audio["duration"])-count/fps)>.05:raise RuntimeError("Final stream mismatch")
        if cues:
            if probe(result,"s:0")["codec_name"]!="mov_text":raise RuntimeError("Missing captions")
            decoded=subprocess.check_output(["ffmpeg","-v","error","-i",str(result),"-map","0:s:0","-f","srt","-"],timeout=60).decode()
            if any(c["text"] not in decoded for c in cues):raise RuntimeError("Caption text mismatch")
        # Compare decoded video frame hashes, not only duration: no image alteration in mux.
        def framehash(path):
            return subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-map","0:v:0","-f","framemd5","-"],timeout=120)
        if framehash(video)!=framehash(result):raise RuntimeError("Video frames changed in audio mux")
        if digest(video)!=source_video or digest(blend)!=source_blend:raise RuntimeError("Studio source modified")
        (stage/"script.json").write_text(json.dumps(script,indent=2,ensure_ascii=False))
        (stage/"delivery-report.json").write_text(json.dumps({"schema":"fusion3d.studio_delivery.v1","source_video_sha256":source_video,"source_blend_sha256":source_blend,"video_sha256":digest(result),"frames":count,"fps":fps,"shot_cut_frame":cut,"audio_samples":sample_boundary(count,fps),"caption_count":len(cues),"narration_backend":"piper" if piper else "espeak-ng","narration_model":piper_identity(piper) if piper else None,"decoded_video_frames_unchanged":True},indent=2))
        if out.exists():raise FileExistsError("Output exists")
        stage.rename(out)
    return out/"video.mp4"

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("studio");p.add_argument("script");p.add_argument("output");p.add_argument("--piper-model");a=p.parse_args()
    print(deliver(a.studio,json.loads(Path(a.script).read_text()),a.output,a.piper_model))
