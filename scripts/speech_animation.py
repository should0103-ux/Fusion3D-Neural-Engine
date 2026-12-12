"""Actual speech audio -> Rhubarb mouth cues -> editable morphs -> native MP4."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import tempfile
import wave
from dialogue import analyze_audio,apply_cues,SHAPES
from fusion_render import export_project

def speech_scene(audio, executable, output, build, recognizer="phonetic"):
    audio=Path(audio).resolve(strict=True);output=Path(output).resolve()
    executable=Path(executable).resolve(strict=True)
    if output.exists():raise FileExistsError("Choose new output directory")
    if audio.stat().st_size>32*1024*1024:raise ValueError("Audio too large")
    with wave.open(str(audio),"rb") as f:
        duration=f.getnframes()/f.getframerate()
    if not .2<=duration<=10:raise ValueError("Smoke fixture requires .2 to 10 seconds of WAV")
    audio_sha=hashlib.sha256(audio.read_bytes()).hexdigest()
    cues=analyze_audio(str(executable),audio,recognizer)
    active={c["value"] for c in cues["mouthCues"] if c["value"] not in ("A","X")}
    if len(active)<2:raise RuntimeError("Expected distinct non-rest mouth shapes")
    fps=24
    # Explicitly synthetic 3D head: viseme control test, not a realistic character rig.
    shape_dimensions={"B":(.19,.065),"C":(.27,.125),"D":(.30,.22),"E":(.23,.13),"F":(.115,.14),"G":(.22,.05),"H":(.28,.08)}
    base=[[-.25,-.035,0],[.25,-.035,0],[.25,.035,0],[-.25,.035,0]]
    morphs=[]
    for name,(w,h) in shape_dimensions.items():
        target=[[-w,-h,0],[w,-h,0],[w,h,0],[-w,h,0]]
        morphs.append({"name":name,"weight":0,"delta":[[a-b for a,b in zip(t,v)] for t,v in zip(target,base)]})
    doc={"render":{"width":160,"height":120,"fps":fps,"frames":math.ceil(duration*fps),"samples":8},
         "camera":{"position":[0,0,-5],"target":[0,0,0],"fov":35},
         "objects":[{"type":"sphere","name":"Head","position":[0,0,0],"radius":.9,"material":{"albedo":[.2,.45,.65]}},
           {"type":"mesh","name":"Face","position":[0,-.25,-.9],"vertices":base,"faces":[[0,1,2],[0,2,3]],"material":{"albedo":[.03,.02,.025]},"morphs":morphs},
           {"type":"sphere","position":[-.29,.25,-.83],"radius":.085,"material":{"albedo":[.03,.03,.03]}},
           {"type":"sphere","position":[.29,.25,-.83],"radius":.085,"material":{"albedo":[.03,.03,.03]}}]}
    scene=apply_cues(doc,"Face",cues,{k:k for k in shape_dimensions})
    if not any(key["value"]>0 for m in scene["objects"][1]["morphs"] for key in m["weight"]["keys"]):raise RuntimeError("Empty morph animation")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="fusion-speech-",dir=output.parent) as tmp:
        root=Path(tmp)/"delivery";root.mkdir()
        scene_path=root/"scene.json";scene_path.write_text(json.dumps(scene,indent=2))
        (root/"cues.json").write_text(json.dumps(cues,indent=2))
        export_project(scene_path,root/"render",Path(build).resolve(),"cpu","source",timeout=600)
        video=root/"video.mp4"
        subprocess.run(["ffmpeg","-v","error","-i",str(root/"render"/"video.mp4"),"-i",str(audio),"-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-af","apad","-shortest","-movflags","+faststart",str(video)],check=True,timeout=120)
        info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(video)]))
        if {s["codec_type"] for s in info["streams"]}!={"audio","video"}:raise RuntimeError("Missing AV stream")
        vs=next(s for s in info["streams"] if s["codec_type"]=="video")
        if int(vs["nb_frames"])!=doc["render"]["frames"]:raise RuntimeError("Frame count mismatch")
        subprocess.run(["ffmpeg","-v","error","-i",str(video),"-f","null","-"],check=True,timeout=120)
        if hashlib.sha256(audio.read_bytes()).hexdigest()!=audio_sha:raise RuntimeError("Input audio modified")
        (root/"speech-report.json").write_text(json.dumps({"actual_recognizer_execution":True,"recognizer":recognizer,"audio_sha256":audio_sha,"duration_seconds":duration,"cue_count":len(cues["mouthCues"]),"active_shapes":sorted(active),"frames":doc["render"]["frames"],"quality_limit":"synthetic character, no measured phoneme accuracy"},indent=2))
        root.rename(output)
    return output/"video.mp4"

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("audio");p.add_argument("output");p.add_argument("--rhubarb",required=True);p.add_argument("--build",default="build")
    p.add_argument("--recognizer",choices=["phonetic","pocketSphinx"],default="phonetic")
    a=p.parse_args();print(speech_scene(a.audio,a.rhubarb,a.output,a.build,a.recognizer))
