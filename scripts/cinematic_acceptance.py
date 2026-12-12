"""Compare a multi-shot native sequence to isolated frame renders."""
import subprocess
import sys
from pathlib import Path
def run(args):
    subprocess.run([str(a) for a in args],check=True,timeout=180)
def main():
    cpu,gpu,shader,scene,out=map(Path,sys.argv[1:])
    out.mkdir(parents=True,exist_ok=True)
    run([cpu,scene,out/"cpu"])
    run([gpu,scene,shader,out/"compute"])
    for frame in (17,18,35,36):
        exact=out/f"exact-{frame}"
        run([cpu,scene,exact,frame,frame])
        name=f"frame{frame:05d}.ppm"
        if (exact/name).read_bytes()!=(out/"cpu"/name).read_bytes():
            raise RuntimeError(f"Frame {frame} differs from full sequence")
    for backend in ("cpu","compute"):
        frames=out/backend
        if len(list(frames.glob("frame*.ppm")))!=48:
            raise RuntimeError(f"{backend}: frame count mismatch")
        for before,after in ((17,18),(35,36)):
            if (frames/f"frame{before:05d}.ppm").read_bytes()==(frames/f"frame{after:05d}.ppm").read_bytes():
                raise RuntimeError(f"{backend}: missing cut")
        video=out/f"{backend}.mp4"
        run(["ffmpeg","-hide_banner","-loglevel","error","-y","-framerate",24,"-i",frames/"frame%05d.ppm","-c:v","libx264","-pix_fmt","yuv420p",video])
        run(["ffmpeg","-v","error","-i",video,"-f","null","-"])
if __name__=="__main__":main()
