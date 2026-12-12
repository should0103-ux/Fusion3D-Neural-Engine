"""Exercise the real official TripoSR checkpoint and export an editable object."""
import hashlib
import json
import sys
from pathlib import Path
import time
from PIL import Image,ImageDraw
from neural_asset import generate,mesh_bounds

def sha256(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()

def main():
    checkout,model,root=map(lambda p:Path(p).resolve(),sys.argv[1:4])
    root.mkdir(parents=True,exist_ok=False)
    # Original shaded decorative ceramic vase on a neutral gray background.
    image=Image.new("RGB",(384,384),(128,128,128))
    draw=ImageDraw.Draw(image)
    for y in range(58,325):
        t=(y-58)/267
        radius=int(43+54*__import__("math").sin(__import__("math").pi*t)**2)
        if t<.18:radius=42
        for x in range(192-radius,193+radius):
            u=(x-192)/max(1,radius)
            light=max(.18, .67+.28*(1-u*u)**.5-.23*u)
            band=1 if y%48>5 else .72
            draw.point((x,y),fill=tuple(int(c*light*band) for c in (70,175,205)))
    draw.ellipse((150,48,234,68),fill=(45,100,115),outline=(100,205,225),width=3)
    draw.ellipse((155,317,229,331),fill=(43,110,135))
    image.save(root/"input.png")
    start=time.monotonic()
    scene=generate(root/"input.png",checkout,model,root/"project",device="cpu",resolution=64,texture_size=256,timeout=1800,prepared=True)
    mesh=scene.parent/"mesh.obj"
    lo,hi=mesh_bounds(mesh)
    count=sum(line.startswith("f ") for line in mesh.open())
    if count<100 or min(b-a for a,b in zip(lo,hi))<1e-4:
        raise RuntimeError("Expected nonplanar generated mesh")
    with Image.open(scene.parent/"texture.png") as texture:
        texture.load()
        if texture.width!=256 or texture.height!=256:raise RuntimeError("Unexpected texture size")
    report={"backend":"TripoSR","actual_pretrained_execution":True,"device":"cpu","triangles":count,
            "bounds":[lo,hi],"checkpoint_sha256":sha256(model/"model.ckpt"),"elapsed_seconds":round(time.monotonic()-start,3),
            "quality_claim":"nonplanar generated object; fidelity and hidden-side accuracy unverified"}
    (root/"report.json").write_text(json.dumps(report,indent=2))
    print(report)
if __name__=="__main__":main()
