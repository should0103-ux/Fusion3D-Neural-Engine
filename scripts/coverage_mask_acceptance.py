"""Native renderer: sampled coverage with camera lens and shutter animation."""
import json
from pathlib import Path
import subprocess
import sys
from PIL import Image,ImageChops

def run(renderer,scene,out,mode,first=2,last=2):
    subprocess.run([str(renderer),mode,"Subject",str(scene),str(out),str(first),str(last)],check=True,timeout=120)
    with Image.open(out/"mask00002.png") as im:return im.convert("L")

def main():
    renderer,fixture,out=map(Path,sys.argv[1:])
    renderer=renderer.resolve();out.mkdir()
    d=json.loads(fixture.read_text())
    sharp=out/"sharp.json";sharp.write_text(json.dumps(d))
    baseline=run(renderer,sharp,out/"sharp","--mask-object")
    smooth=run(renderer,sharp,out/"aa","--mask-coverage")
    # Center sample included: sharp selected pixels are a subset.
    assert ImageChops.subtract(baseline,smooth).getbbox() is None
    d["render"].update(shutter=1,temporalSteps=4,maskSamples=32)
    d["camera"].update(apertureRadius=.15,focusDistance=3)
    blur=out/"blur.json";blur.write_text(json.dumps(d))
    a=run(renderer,blur,out/"blur","--mask-coverage")
    b=run(renderer,blur,out/"all","--mask-coverage",0,4)
    assert a.tobytes()==b.tobytes()
    assert a.tobytes()!=baseline.tobytes()
    assert set(a.getdata())=={0,255}
    assert a.histogram()[255]>baseline.histogram()[255]
    assert subprocess.run([str(renderer),"--mask-object","Subject",str(blur),str(out/"reject"),"2","2"]).returncode!=0
    print("Sampled shutter/lens coverage mask, binary contract and deterministic isolated frame passed")
if __name__=="__main__":main()
