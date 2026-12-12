"""Native UV material export; optional real standalone Cycles render."""
import argparse
import json
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET
from PIL import Image,ImageStat,ImageChops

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
    # Separate normal and sphere fixture to retain the prior RGB texture acceptance.
    Image.new("RGB",(8,8),(230,128,203)).save(out/"normal.png")
    normal_scene=json.loads(json.dumps(scene))
    normal_scene["environment"]={"horizon":[.02,.02,.02],"zenith":[.02,.02,.02]}
    normal_scene["light"]={"position":[2,0,-3],"power":[300,300,300]}
    normal_scene["objects"][0]["material"]={"albedo":[.65,.65,.65],"roughness":.65,"normalMap":"normal.png","normalStrength":1.0}
    normal_path=out/"normal-scene.json";normal_path.write_text(json.dumps(normal_scene))
    normal_dir=out/"normal-xml"
    subprocess.run([str(renderer),"--cycles-xml",str(normal_path),str(normal_dir)],check=True,timeout=120)
    normal_root=ET.parse(normal_dir/"frame00000.xml").getroot()
    node=normal_root.find("shader/normal_map")
    assert node.get("space")=="tangent" and node.get("convention")=="opengl" and node.get("strength")=="1"
    assert normal_root.find("shader/image_texture").get("colorspace")=="data"
    assert any(c.get("to")=="p normal" for c in normal_root.findall("shader/connect"))
    assert normal_root.find("shader[@name='fusion_lamp']/emission") is not None
    assert normal_root.find("transform/state/light") is not None
    sphere_scene=json.loads(json.dumps(scene))
    sphere_scene["objects"]=[{"type":"sphere","name":"Textured sphere","position":[0,0,0],"radius":1,"material":{"albedo":[1,1,1],"colorMap":"base.png"}}]
    sphere_path=out/"sphere-scene.json";sphere_path.write_text(json.dumps(sphere_scene))
    sphere_dir=out/"sphere-xml"
    subprocess.run([str(renderer),"--cycles-xml",str(sphere_path),str(sphere_dir)],check=True,timeout=120)
    mesh=ET.parse(sphere_dir/"frame00000.xml").getroot().find("state/mesh")
    uv=list(map(float,mesh.get("UV").split()))
    assert len(uv)*3==len(mesh.get("P").split())*2
    assert min(uv)==0 and max(uv)==1
    for i in range(0,len(uv),6):
        assert max(uv[i:i+6:2])-min(uv[i:i+6:2])<.04
    # Closed, original wax-like sphere fixture for actual random-walk scattering.
    scattering={"render":{"width":192,"height":128,"fps":24,"frames":1,"samples":64},
                "camera":{"position":[0,0,-4],"target":[0,0,0],"fov":40},
                "light":{"position":[.65,.4,1.8],"power":[80,65,50],"radius":.15},
                "environment":{"strength":.02,"horizon":[.2,.2,.2],"zenith":[.2,.2,.2]},
                "objects":[{"type":"sphere","name":"Wax","position":[0,0,0],"radius":.9,
                            "material":{"albedo":[.75,.32,.12],"roughness":.75,"subsurface":.9,"scatterDistance":.35,"scatterColor":[1,.45,.2]}}]}
    scatter_path=out/"scatter-scene.json";scatter_path.write_text(json.dumps(scattering))
    scatter_dir=out/"scatter-xml"
    subprocess.run([str(renderer),"--cycles-xml",str(scatter_path),str(scatter_dir)],check=True,timeout=120)
    ss=ET.parse(scatter_dir/"frame00000.xml").getroot().find("shader/principled_bsdf")
    assert ss.get("subsurface_method")=="random_walk"
    assert abs(float(ss.get("subsurface_weight"))-.9)<1e-6
    assert abs(float(ss.get("subsurface_scale"))-.35)<1e-6
    assert all(abs(a-b)<1e-6 for a,b in zip(map(float,ss.get("subsurface_radius").split()),[1,.45,.2]))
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
        normal_scene["objects"][0]["material"]["normalStrength"]=0.0
        neutral_path=out/"neutral-scene.json";neutral_path.write_text(json.dumps(normal_scene))
        run(normal_path,out/"normal-render",renderer,cycles)
        run(neutral_path,out/"neutral-render",renderer,cycles)
        # Isolate the point-light contribution from the environment.
        dark_scene=json.loads(json.dumps(normal_scene))
        dark_scene["light"]["power"]=[0,0,0]
        dark_path=out/"dark-scene.json";dark_path.write_text(json.dumps(dark_scene))
        run(dark_path,out/"dark-render",renderer,cycles)
        with Image.open(out/"neutral-render/frame00000.png") as lit,Image.open(out/"dark-render/frame00000.png") as dark:
            lit_mean=ImageStat.Stat(lit.convert("RGB").crop((70,48,122,80))).mean
            dark_mean=ImageStat.Stat(dark.convert("RGB").crop((70,48,122,80))).mean
            assert sum(lit_mean)/3>sum(dark_mean)/3+5,(lit_mean,dark_mean)
            print("Actual point light contribution",lit_mean,dark_mean)
        with Image.open(out/"normal-render/frame00000.png") as a,Image.open(out/"neutral-render/frame00000.png") as b:
            delta=ImageStat.Stat(ImageChops.difference(a.convert("RGB").crop((70,48,122,80)),b.convert("RGB").crop((70,48,122,80)))).mean
            assert max(delta)>2,delta
        run(sphere_path,out/"sphere-render",renderer,cycles)
        print("Normal-strength visual difference and textured sphere render verified")
        scattering["objects"][0]["material"]["subsurface"]=0
        diffuse_path=out/"diffuse-scene.json";diffuse_path.write_text(json.dumps(scattering))
        run(scatter_path,out/"scatter-render",renderer,cycles)
        run(diffuse_path,out/"diffuse-render",renderer,cycles)
        with Image.open(out/"scatter-render/frame00000.png") as a,Image.open(out/"diffuse-render/frame00000.png") as b:
            delta=ImageStat.Stat(ImageChops.difference(a.convert("RGB").crop((65,37,127,91)),b.convert("RGB").crop((65,37,127,91)))).mean
            assert max(delta)>.5,delta
        print("Random-walk scattering image difference measured",delta)
    else:print("UV and three material texture sidecar contracts verified")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("renderer");p.add_argument("output");p.add_argument("--cycles")
    a=p.parse_args();main(a.renderer,a.output,a.cycles)
