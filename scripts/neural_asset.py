"""Optional local TripoSR adapter. Generates an editable Fusion3D asset project."""
import argparse
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

def mesh_bounds(path):
    lo=[math.inf]*3;hi=[-math.inf]*3
    vertices=faces=uvs=0
    if path.stat().st_size>256*1024*1024:raise ValueError("Mesh too large")
    with path.open(encoding="utf-8") as f:
        for line in f:
            fields=line.split()
            if not fields:continue
            if fields[0]=="v":
                if len(fields)<4:raise ValueError("Invalid vertex")
                p=list(map(float,fields[1:4]))
                if not all(math.isfinite(v) and abs(v)<1e6 for v in p):raise ValueError("Invalid geometry")
                for j,v in enumerate(p):lo[j]=min(lo[j],v);hi[j]=max(hi[j],v)
                vertices+=1
            elif fields[0]=="vt":uvs+=1
            elif fields[0]=="f":
                if len(fields)!=4:raise ValueError("Expected triangles")
                for token in fields[1:]:
                    parts=token.split("/")
                    index=int(parts[0])
                    if not 1<=index<=vertices or len(parts)<2 or not parts[1] or not 1<=int(parts[1])<=uvs:
                        raise ValueError("Invalid textured face")
                faces+=1
    if not vertices or not faces or max(b-a for a,b in zip(lo,hi))<1e-6:raise ValueError("Empty or degenerate mesh")
    if vertices>2_000_000 or faces>4_000_000:raise ValueError("Mesh budget exceeded")
    return lo,hi

def scene_for_mesh(lo,hi):
    scale=1.8/max(b-a for a,b in zip(lo,hi))
    center=[(a+b)/2 for a,b in zip(lo,hi)]
    pos=[-v*scale for v in center]
    ground=(lo[1]-center[1])*scale-.03
    return {"render":{"width":480,"height":360,"fps":24,"frames":48,"samples":16,"denoiseRadius":1},
        "camera":{"position":{"keys":[{"time":0,"value":[2.5,1.2,-4]},{"time":1,"value":[0,1.1,-4.7]},{"time":2,"value":[-2.5,1.2,-4]}]},"target":[0,0,0],"fov":38},
        "objects":[{"type":"mesh","name":"Generated asset","asset":"mesh.obj","scale":[scale]*3,"position":pos,
        "material":{"albedo":[1,1,1],"colorMap":"texture.png","smooth":True,"roughness":.55}},
        {"type":"quad","vertices":[[-8,ground,-8],[8,ground,-8],[8,ground,8],[-8,ground,8]],"material":{"albedo":[.38,.38,.38]}}]}

def generate(image, checkout, model, output, python=sys.executable, device="cpu", resolution=128, texture_size=1024, timeout=1800, prepared=False):
    image=Path(image).resolve(strict=True);checkout=Path(checkout).resolve(strict=True);model=Path(model).resolve(strict=True)
    output=Path(output).resolve()
    if output.exists():raise FileExistsError("Choose a new output directory")
    if not image.is_file() or image.stat().st_size>32*1024*1024:raise ValueError("Input image size")
    if not (checkout/"run.py").is_file() or not (model/"config.yaml").is_file() or not (model/"model.ckpt").is_file():
        raise ValueError("Local TripoSR checkout and model weights required")
    if not re.fullmatch(r"cpu|cuda(?::[0-9]+)?",device) or not 32<=resolution<=256 or texture_size not in (256,512,1024,2048):
        raise ValueError("Invalid inference settings")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="fusion-triposr-",dir=output.parent) as tmp:
        root=Path(tmp);raw=root/"raw";project=root/"project";project.mkdir()
        cmd=[python,str(checkout/"run.py"),str(image),"--device",device,"--pretrained-model-name-or-path",str(model),
             "--mc-resolution",str(resolution),"--output-dir",str(raw),"--model-save-format","obj",
             "--bake-texture","--texture-resolution",str(texture_size),"--chunk-size","4096"]
        # Upstream creates numbered folders only during background removal.
        if prepared:
            (raw/'0').mkdir(parents=True)
            cmd.append('--no-remove-bg')
        subprocess.run(cmd,cwd=checkout,check=True,timeout=timeout)
        mesh=raw/"0"/"mesh.obj";texture=raw/"0"/"texture.png"
        lo,hi=mesh_bounds(mesh)
        if not texture.is_file() or texture.stat().st_size>64*1024*1024:raise ValueError("Texture output missing or too large")
        with texture.open("rb") as f:
            if f.read(8)!=b"\x89PNG\r\n\x1a\n":raise ValueError("Expected PNG texture")
        # Keep geometry and UVs; do not propagate external material-file references.
        with mesh.open(encoding="utf-8") as src,(project/"mesh.obj").open("w",encoding="utf-8") as dst:
            for line in src:
                fields=line.split()
                if fields and fields[0] in ("v","vt","vn","f"):dst.write(line)
        shutil.copyfile(texture,project/"texture.png")
        (project/"scene.json").write_text(json.dumps(scene_for_mesh(lo,hi),indent=2))
        (project/"provenance.json").write_text(json.dumps({"backend":"TripoSR","device_requested":device,"resolution":resolution,"texture_size":texture_size,"prepared_input":prepared},indent=2))
        if output.exists():raise FileExistsError("Output already exists")
        project.rename(output)
    return output/"scene.json"

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("image");p.add_argument("output");p.add_argument("--checkout",required=True);p.add_argument("--model",required=True)
    p.add_argument("--python",default=sys.executable);p.add_argument("--device",default="cpu")
    p.add_argument("--resolution",type=int,default=128);p.add_argument("--texture-size",type=int,default=1024)
    p.add_argument("--prepared",action="store_true",help="Input already has centered foreground on gray background")
    a=p.parse_args()
    print(generate(a.image,a.checkout,a.model,a.output,a.python,a.device,a.resolution,a.texture_size,prepared=a.prepared))
