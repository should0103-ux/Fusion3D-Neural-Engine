#!/usr/bin/env python3
"""Mux authorized dialogue audio with an already rendered Fusion3D MP4."""
import argparse
from pathlib import Path
import subprocess

def mux(video,audio,output):
    if Path(output).resolve() in (Path(video).resolve(),Path(audio).resolve()):
        raise ValueError("Output must differ from inputs")
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-nostdin","-n","-i",video,"-i",audio,"-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-af","apad","-shortest","-movflags","+faststart",output],check=True,timeout=600)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("video");p.add_argument("audio");p.add_argument("output")
    a=p.parse_args();mux(a.video,a.audio,a.output)
