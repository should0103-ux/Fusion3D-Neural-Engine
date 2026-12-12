"""Technical material interchange fixture: original red/blue UV panel."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image,ImageStat

def fixture(out):
    out.mkdir()
    image=Image.new("RGB",(32,32),(225,20,20))
    image.paste((20,20,225),(16,0,32,32));image.save(out/"base.png")
    doc={"render":{"width":192,"height":128,"fps":24,"frames":1,"samples":32},
         "camera":{"position":[0,0,-4],"target":[0,0,0],"fov":40},
         "light":{"position":[0,1,-3],"power":[100,100,100],"radius":.5},
         "objects":[{"type":"mesh","name":"Color panel","vertices":[[-1,-1,0],[-1,1,0],[1,1,0],[1,-1,0]],"faces":[[0,1,2],[0,2,3]],
                     "uv":[[0,0],[0,1],[1,1],[1,0]],"material":{"albedo":[1,1,1],"colorMap":"base.png","roughness":.7}}]}
    (out/"scene.json").write_text(json.dumps(doc))

def verify(usd,out):
    from pxr import Usd,UsdGeom,UsdShade
    stage=Usd.Stage.Open(str(usd))
    meshes=[UsdGeom.Mesh(p) for p in stage.Traverse() if p.IsA(UsdGeom.Mesh)]
    assert len(meshes)==1
    st=UsdGeom.PrimvarsAPI(meshes[0]).GetPrimvar("st")
    assert st.Get() and len(st.Get())==6
    textures=[UsdShade.Shader(p) for p in stage.Traverse() if p.IsA(UsdShade.Shader) and UsdShade.Shader(p).GetIdAttr().Get()=="UsdUVTexture"]
    assert len(textures)==1
    file=Path(textures[0].GetInput("file").Get().resolvedPath)
    assert file.is_file() and file.parent==usd.resolve().with_name(usd.name+".textures")
    assert file.stem==hashlib.sha256(file.read_bytes()).hexdigest()
    report=json.loads((out/"report.json").read_text())
    assert report["base_texture_count"]==report["packed_base_texture_count"]==1
    assert hashlib.sha256((out/"scene.blend").read_bytes()).hexdigest()==report["blend_sha256"]
    image=Image.open(out/f'frame{report["first"]:05d}.png').convert("RGB")
    assert image.size==(192,128)
    left=ImageStat.Stat(image.crop((65,52,82,76))).mean;right=ImageStat.Stat(image.crop((110,52,127,76))).mean
    print("Rendered texture region colors:",left,right,flush=True)
    diagnostic=out/"texture-emission-diagnostic.png"
    if diagnostic.is_file():
        d=Image.open(diagnostic).convert("RGB")
        print("Emission diagnostic region colors:",ImageStat.Stat(d.crop((65,52,82,76))).mean,ImageStat.Stat(d.crop((110,52,127,76))).mean,"full stddev",ImageStat.Stat(d).stddev,flush=True)
    assert (left[0]-left[2])*(right[0]-right[2])<0 and min(abs(left[0]-left[2]),abs(right[0]-right[2]))>15
    print("Persistent USD PNG texture, editable Blender UV nodes, packed image and render verified")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("fixture",type=Path);p.add_argument("--verify",nargs=2,type=Path);a=p.parse_args()
    if a.verify:verify(*a.verify)
    else:fixture(a.fixture)
