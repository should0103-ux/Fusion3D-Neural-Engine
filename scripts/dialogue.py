"""Convert timed Rhubarb mouth cues into editable Fusion3D morph tracks."""
import argparse
import copy
import json
import math
from pathlib import Path
import subprocess
import tempfile

SHAPES = set("ABCDEFGHX")

def finite(v):
    if type(v) not in (int,float) or not math.isfinite(v):
        raise ValueError("Expected finite number")
    return float(v)

def apply_cues(scene, object_name, cue_data, mapping, offset=0, fade=.04):
    offset, fade = finite(offset), finite(fade)
    if offset < 0 or not 0 <= fade <= .25:
        raise ValueError("Invalid offset or transition")
    doc=copy.deepcopy(scene)
    matches=[o for o in doc["objects"] if o.get("name")==object_name]
    if len(matches)!=1:
        raise ValueError("Expected one named character")
    morphs=matches[0].get("morphs",[])
    names=[m.get("name") for m in morphs]
    if not mapping or any(k not in SHAPES or not isinstance(v,str) or names.count(v)!=1 for k,v in mapping.items()):
        raise ValueError("Map shapes to unique existing morph names")
    cues=cue_data["mouthCues"]
    if not isinstance(cues,list) or not 1<=len(cues)<=10000:
        raise ValueError("Invalid mouth cues")
    segments=[]
    previous=0.
    for cue in cues:
        a,b=finite(cue["start"]),finite(cue["end"])
        shape=cue["value"]
        if a<previous or b<=a or b>3600 or shape not in SHAPES:
            raise ValueError("Invalid or overlapping mouth cue")
        if a>previous:segments.append((previous,a,None))
        segments.append((a,b,mapping.get(shape)))
        previous=b
    # Smooth transitions are confined to each cue; short cues never overlap.
    tracks={name:{} for name in set(mapping.values())}
    for a,b,name in segments:
        d=min(fade,(b-a)/2)
        for key,values in tracks.items():
            knots=[(a,float(key==name)),(b,0)] if fade==0 else [(a,0),(a+d,float(key==name)),(b-d,float(key==name)),(b,0)]
            for t,w in knots:
                values[round(offset+t,7)]=w
    if offset>0:
        for values in tracks.values():values[0.]=0.
    for m in morphs:
        if m.get("name") in tracks:
            m["weight"]={"keys":[{"time":t,"value":v,"interpolation":"step" if fade==0 else "smooth"} for t,v in sorted(tracks[m["name"]].items())]}
    return doc

def analyze_audio(executable,audio,recognizer,transcript=None):
    with tempfile.TemporaryDirectory() as tmp:
        output=Path(tmp)/"cues.json"
        cmd=[executable,"-f","json","-r",recognizer,"-o",str(output)]
        if transcript:cmd+=["-d",str(Path(transcript).resolve())]
        cmd.append(str(Path(audio).resolve()))
        subprocess.run(cmd,check=True,timeout=600)
        if output.stat().st_size>8*1024*1024:raise ValueError("Cue file too large")
        return json.loads(output.read_text())

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("scene");p.add_argument("character");p.add_argument("mapping");p.add_argument("output")
    src=p.add_mutually_exclusive_group(required=True)
    src.add_argument("--cues");src.add_argument("--audio")
    p.add_argument("--rhubarb",default="rhubarb")
    p.add_argument("--recognizer",choices=["pocketSphinx","phonetic"],default="phonetic")
    p.add_argument("--transcript");p.add_argument("--offset",type=float,default=0)
    p.add_argument("--fade",type=float,default=.04)
    a=p.parse_args()
    load=lambda path:json.loads(Path(path).read_text())
    if Path(a.output).resolve()==Path(a.scene).resolve():p.error("Choose a new output file")
    data=load(a.cues) if a.cues else analyze_audio(a.rhubarb,a.audio,a.recognizer,a.transcript)
    result=apply_cues(load(a.scene),a.character,data,load(a.mapping),a.offset,a.fade)
    with open(a.output,"x",encoding="utf-8") as f:json.dump(result,f,indent=2,allow_nan=False)

if __name__=="__main__":main()
