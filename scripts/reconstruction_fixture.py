"""Generate original calibrated silhouettes and verify image-to-mesh-to-video pipeline."""
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import zlib

def png(path, size, predicate):
    def chunk(kind, data):
        return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data))
    rows=b"".join(b"\0"+bytes(255 if predicate((x+.5)/size*2-1,1-(y+.5)/size*2) else 0 for x in range(size)) for y in range(size))
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",size,size,8,0,0,0,0))+chunk(b"IDAT",zlib.compress(rows))+chunk(b"IEND",b""))

def main():
    hull,renderer=map(lambda p:str(Path(p).resolve()),sys.argv[1:3])
    out=Path(sys.argv[3]);out.mkdir(parents=True,exist_ok=True)
    views=[]
    for i in range(6):
        angle=math.pi*i/6
        name=f"mask{i}.png"
        png(out/name,96,lambda x,y:x*x/.55**2+y*y/.78**2<=1)
        views.append({"mask":name,"center":[0,0,0],"right":[math.cos(angle),0,math.sin(angle)],"up":[0,1,0],"spanX":2,"spanY":2})
    manifest=out/"manifest.json"
    manifest.write_text(json.dumps({"min":[-1,-1,-1],"max":[1,1,1],"resolution":32,"views":views}))
    mesh=out/"reconstructed.obj"
    if mesh.exists():mesh.unlink()
    subprocess.run([hull,str(manifest),str(mesh)],check=True,timeout=60)
    assert mesh.stat().st_size>1000
    scene={"render":{"width":240,"height":180,"fps":24,"frames":24,"samples":8},
           "camera":{"position":[1.8,1,-4],"target":[0,0,0],"fov":37},
           "objects":[{"type":"mesh","asset":mesh.name,"material":{"albedo":[.18,.56,.65],"roughness":.4,"smooth":True},
           "rotation":{"keys":[{"time":0,"value":[0,0,0]},{"time":1,"value":[0,6.2831853,0]}]}},
           {"type":"quad","vertices":[[-5,-.85,-5],[5,-.85,-5],[5,-.85,5],[-5,-.85,5]],"material":{"albedo":[.42,.42,.42]}}]}
    path=out/"scene.json";path.write_text(json.dumps(scene))
    frames=out/"frames"
    subprocess.run([renderer,str(path),str(frames)],check=True,timeout=120)
    assert (frames/"frame00023.ppm").stat().st_size>1000
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-framerate","24","-i",str(frames/"frame%05d.ppm"),"-c:v","libx264","-pix_fmt","yuv420p",str(out/"reconstruction.mp4")],check=True)

if __name__=="__main__":main()
