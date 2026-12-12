"""Exercise real rendered masks, occlusion, animation, and diffusion mask contract."""
import hashlib
from pathlib import Path
import subprocess
import sys
from PIL import Image,ImageChops
from video_refine import prepare,composite

def main():
    renderer,scene,out=map(Path,sys.argv[1:])
    renderer=renderer.resolve();scene=scene.resolve();out.mkdir(parents=True,exist_ok=False)
    digest=hashlib.sha256(scene.read_bytes()).hexdigest()
    subprocess.run([str(renderer),str(scene),str(out)],check=True,timeout=120)
    subprocess.run([str(renderer),"--mask-object","Subject",str(scene),str(out)],check=True,timeout=120)
    frames,masks=prepare(out,out,5)
    assert masks[0].getpixel((33,64))==255 and masks[0].getpixel((95,64))==0
    assert masks[-1].getpixel((95,64))==255 and masks[-1].getpixel((33,64))==0
    assert masks[2].getpixel((64,64))==0 # foreground sphere occludes the selected sphere
    assert all(set(m.getdata())=={0,255} for m in masks)
    generated=[Image.new("RGB",f.size,(255,0,255)) for f in frames]
    final=composite(frames,generated,masks)
    for i,(source,mask,result) in enumerate(zip(frames,masks,final)):
        assert ImageChops.multiply(ImageChops.difference(source,result),Image.merge("RGB",tuple(ImageChops.invert(mask) for _ in range(3)))).getbbox() is None
        result.save(out/f"composite{i:05d}.png")
    assert hashlib.sha256(scene.read_bytes()).hexdigest()==digest
    # Frame-range selection must produce identical output to full sequence.
    subprocess.run([str(renderer),"--mask-object","Subject",str(scene),str(out/"single"),"2","2"],check=True,timeout=120)
    assert (out/"single/mask00002.png").read_bytes()==(out/"mask00002.png").read_bytes()
    missing=subprocess.run([str(renderer),"--mask-object","NotPresent",str(scene),str(out/"missing")],timeout=120)
    assert missing.returncode!=0
    print("Native selected-object masks, occlusion, frame-range equality and exact protected pixel composite passed")
if __name__=="__main__":main()
