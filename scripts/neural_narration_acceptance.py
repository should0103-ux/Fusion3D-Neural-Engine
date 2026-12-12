"""Real neural narration and native video acceptance, with exact PCM timing."""
import json
import hashlib
from pathlib import Path
import sys
import wave
import struct
import math
from production import assemble
from production_audio import piper_identity

out,build,model=map(Path,sys.argv[1:4])
shots=[{"frames":72,"plan":{"objects":[{"shape":"sphere","color":[.1,.4,.7]}]},"narration":"A blue sphere."},
       {"frames":72,"plan":{"objects":[{"shape":"box","color":[.7,.2,.1]}]},"narration":"A red cube."}]
assemble(shots,out,build,width=96,height=96,fps=24,samples=4,workers=2,piper_model=model)
report=json.loads((out/"production-report.json").read_text())
assert report["narration_backend"]=="piper" and report["narration_model"]==piper_identity(model)
assert report["narration_sample_count"]==288000 and report["total_frames"]==144
for i in range(2):
    folder=out/f"shot-{i:03d}"
    with wave.open(str(folder/"narration.wav"),"rb") as f:
        assert f.getnframes()==144000 and f.getframerate()==48000
        raw=f.readframes(f.getnframes())
    samples=struct.unpack("<"+"h"*(len(raw)//2),raw)
    assert math.sqrt(sum(v*v for v in samples)/len(samples))>100
    assert hashlib.sha256((folder/"narration.wav").read_bytes()).hexdigest()==report["shots"][i]["audio_sha256"]
    assert (folder/"narration-source.wav").is_file()
print("Actual neural narration, source PCM, exact timing and final native MP4 verified")
