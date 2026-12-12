"""Optional standalone Cycles backend; native timeline remains authoritative."""
import argparse
import json
import hashlib
from pathlib import Path
import subprocess
import struct
import tempfile
import xml.etree.ElementTree as ET
def run(scene,output,renderer,cycles,first=0,last=0):
    scene=Path(scene).resolve(strict=True);output=Path(output).resolve()
    renderer=Path(renderer).resolve(strict=True);cycles=Path(cycles).resolve(strict=True)
    if output.exists():raise FileExistsError("Choose a new directory")
    source_hash=hashlib.sha256(scene.read_bytes()).hexdigest()
    settings=json.loads(scene.read_text())["render"]
    w,h=settings['width'],settings['height']
    if type(w) is not int or type(h) is not int or not 16<=w<=4096 or not 16<=h<=4096:raise ValueError('Invalid image dimensions')
    if not 1<=settings['samples']<=1024:raise ValueError('Invalid sample count')
    if not 0<=first<=last<settings["frames"] or last-first>=240:raise ValueError("Invalid frame range")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="fusion-cycles-",dir=output.parent) as t:
        work=Path(t)/"delivery";work.mkdir()
        subprocess.run([str(renderer),"--cycles-xml",str(scene),str(work),str(first),str(last)],check=True,timeout=600)
        for i in range(first,last+1):
            xml=work/f"frame{i:05d}.xml";png=work/f"frame{i:05d}.png"
            if ET.parse(xml).getroot().tag!="cycles":raise ValueError("Invalid scene XML")
            subprocess.run([str(cycles),"--width",str(w),"--height",str(h),"--samples",str(settings["samples"]),"--output",str(png),str(xml)],check=True,timeout=600)
            if not png.is_file() or png.stat().st_size<100:raise RuntimeError("Cycles produced no image")
            with png.open("rb") as f:
                if f.read(8)!=b"\x89PNG\r\n\x1a\n":raise RuntimeError("Invalid PNG")
                if f.read(8)!=b"\x00\x00\x00\rIHDR" or struct.unpack(">II",f.read(8))!=(w,h):raise RuntimeError("Cycles output dimensions do not match scene")
        if hashlib.sha256(scene.read_bytes()).hexdigest()!=source_hash:raise RuntimeError("Source scene changed")
        (work/"report.json").write_text(json.dumps({"backend":"standalone Cycles","first":first,"last":last,"source_sha256":source_hash,"samples":settings["samples"],"width":w,"height":h},indent=2))
        work.rename(output)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("scene");p.add_argument("output")
    p.add_argument("--renderer",default="build/FusionDocumentRender");p.add_argument("--cycles",required=True)
    p.add_argument("--first",type=int,default=0);p.add_argument("--last",type=int,default=0)
    a=p.parse_args();run(a.scene,a.output,a.renderer,a.cycles,a.first,a.last)
