"""Native UV material export; optional real standalone Cycles render."""
import argparse
import json
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET
from PIL import Image,ImageStat

def main(renderer,out,cycles=None):
    renderer=Path(renderer).resolve();out=Path(out).resolve();out.mkdir()
    base=Image.new("RGB",(16,16),(225,20,20));base.paste((20,20,225),(8,0,16,16));base.save(out/"base.png")
    Image.new("RGB",(8,8),(140,17,80)).save(out/"rough.png")
    Image.new("RGB",(8,8),(40,170,20)).save(out/"metal.png")
    scene={"render":{"width":192,"height":128,"fps":24,"frames":1,"samples":32},"camera":{"position":[0,0,-4],"target":[0,0,0],"fov":40},
           "environment":{"horizon":[.4,.4,.4],"zenith":[.4,.4,.4]},"light":{"position":[0,2,-3],"power":[60,60,60]},
           "objects":[{"type":"mesh","name":"Panel","vertices":[[-1,-1,0],[-1,1,0],[1,1,0],[1,-1,0]],"faces":[[0,1,2],[0,2,3]],"uv":[[0,0],[0,1],[1,1],[1,0]],
                       "material":{"albedo":[1,1,1],"roughness":.8,"metallic":.2,"colorMap":"base.png","roughnessMap":"rough.png","metallicMap":"metal.png"}}]}
    path=out/"scene.json";path.write_text(json.dumps(scene))
    xml_dir=out/"xml"
    subprocess.run([str(renderer),"--cycles-xml",str(path),str(xml_dir)],check=True,timeout=120)
    root=ET.parse(xml_dir/"frame00000.xml").getroot()
    textures=root.findall("shader/image_texture")
    assert len(textures)==3 and {n.get("colorspace") for n in textures}=={"__builtin_srgb","data"}
    assert len(root.findall("shader/math"))==2
    assert len(root.find("state/mesh").get("UV").split())==12
    for node,original in zip(textures,("base.png","rough.png","metal.png")):
        with Image.open(xml_dir/node.get("filename")) as a,Image.open(out/original) as b:
            assert a.convert("RGB").tobytes()==b.convert("RGB").tobytes()
    if cycles:
        from cycles_render import run
        delivery=out/"render"
        run(path,delivery,renderer,cycles)
        with Image.open(delivery/"frame00000.png") as im:
            rgb=im.convert("RGB")
            left=ImageStat.Stat(rgb.crop((67,55,83,73))).mean
            right=ImageStat.Stat(rgb.crop((109,55,125,73))).mean
            assert (left[0]-left[2])*(right[0]-right[2])<0 and abs(left[0]-left[2])>15 and abs(right[0]-right[2])>15,(left,right)
        print("Actual Cycles color texture spatial variation verified",left,right)
    else:print("UV and three material texture sidecar contracts verified")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("renderer");p.add_argument("output");p.add_argument("--cycles")
    a=p.parse_args();main(a.renderer,a.output,a.cycles)
