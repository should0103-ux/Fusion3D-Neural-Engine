"""Local narration and exact-duration PCM timeline; no cloud service required."""
import shutil
import sys
import hashlib
import subprocess
import wave
from pathlib import Path

RATE=48000

def sample_boundary(frame,fps):
    return (frame*RATE+fps//2)//fps

def piper_identity(model):
    p=Path(model).resolve(strict=True);cfg=Path(str(p)+".json").resolve(strict=True)
    if p.suffix!=".onnx" or not p.is_file() or not cfg.is_file() or p.stat().st_size>256*1024*1024 or cfg.stat().st_size>1024*1024:
        raise ValueError("Expected a bounded local Piper ONNX model and adjacent JSON config")
    return {"model_sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"config_sha256":hashlib.sha256(cfg.read_bytes()).hexdigest(),"model_name":p.name}

def narration_clip(text,path,samples,voice="en-us",rate=160,piper_model=None):
    if not isinstance(text,str) or len(text)>1000 or "\x00" in text:raise ValueError("Invalid narration text")
    if not isinstance(voice,str) or not voice or len(voice)>30 or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for c in voice):raise ValueError("Invalid narration voice")
    if type(rate) is not int or not 100<=rate<=220:raise ValueError("Invalid narration speed")
    path=Path(path)
    if samples<1:raise ValueError("Invalid audio duration")
    if text.strip():
        original=path.with_name("narration-source.wav")
        if piper_model is not None:
            before=piper_identity(piper_model)
            subprocess.run([sys.executable,"-m","piper","-m",str(Path(piper_model).resolve()),"-f",str(original)],input=(text+"\n").encode("utf-8"),check=True,timeout=120)
            if piper_identity(piper_model)!=before:raise RuntimeError("Narration model changed during inference")
        else:
            tts=shutil.which("espeak-ng")
            if not tts:raise RuntimeError("Install espeak-ng for local narration")
            subprocess.run([tts,"-v",voice,"-s",str(rate),"-w",str(original),"--stdin"],input=text.encode("utf-8"),check=True,timeout=60)
        with wave.open(str(original),"rb") as audio:
            seconds=audio.getnframes()/audio.getframerate()
            if seconds<=0:raise ValueError("Empty narration output")
        if seconds>samples/RATE+.01:raise ValueError(f"Narration ({seconds:.2f}s) exceeds shot duration ({samples/RATE:.2f}s); extend the shot or shorten text")
        subprocess.run(["ffmpeg","-nostdin","-v","error","-i",str(original),"-af","apad", "-ac","1","-ar",str(RATE),"-c:a","pcm_s16le","-t",f"{samples/RATE:.9f}",str(path)],check=True,timeout=60)
        with wave.open(str(path),"rb") as audio:
            data=audio.readframes(samples)
        # Ensure exact sample count even if container timestamps rounded.
        if len(data)!=samples*2:
            data=data.ljust(samples*2,b"\x00")
        with wave.open(str(path),"wb") as audio:
            audio.setparams((1,2,RATE,0,"NONE","not compressed"));audio.writeframes(data)
    else:
        with wave.open(str(path),"wb") as audio:
            audio.setparams((1,2,RATE,0,"NONE","not compressed"));audio.writeframes(b"\x00"*(samples*2))
    with wave.open(str(path),"rb") as audio:
        if audio.getnframes()!=samples or audio.getframerate()!=RATE:raise RuntimeError("Narration sample count mismatch")
    return samples

def concatenate(clips,output,expected):
    with wave.open(str(output),"wb") as dst:
        dst.setparams((1,2,RATE,0,"NONE","not compressed"))
        for clip in clips:
            with wave.open(str(clip),"rb") as src:
                if (src.getnchannels(),src.getsampwidth(),src.getframerate())!=(1,2,RATE):raise ValueError("PCM clip format mismatch")
                dst.writeframes(src.readframes(src.getnframes()))
    with wave.open(str(output),"rb") as src:
        if src.getnframes()!=expected:raise RuntimeError("Final narration sample count mismatch")
