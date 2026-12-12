"""Export evaluated native geometry and camera via OpenUSD (initial limited interchange)."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

def floats(s,n=None):
    result=[float(v) for v in s.split()]
    if (n is not None and len(result)!=n) or not all(math.isfinite(v) for v in result):raise ValueError("Invalid numeric data")
    return result

def read_frame(path,include_base_textures=False):
    root=ET.parse(path).getroot()
    if root.tag!="cycles":raise ValueError("Unexpected XML")
    camera=root.find("transform/camera")
    matrix=floats(root.find("transform").get("matrix"),16)
    groups={}
    shaders={}
    for shader in root.findall("shader"):
        bsdf=shader.find("principled_bsdf")
        if bsdf is None:continue
        mat=dict(bsdf.attrib)
        textures=shader.findall("image_texture")
        if textures:
            if not include_base_textures:raise ValueError("USD texture transfer requires --include-base-textures")
            if len(textures)!=1 or textures[0].get("name")!="tex0" or textures[0].get("colorspace")!="__builtin_srgb" or floats(mat["base_color"],3)!=[1.,1.,1.]:
                raise ValueError("USD texture subset supports untinted sRGB base color only")
            filename=Path(textures[0].get("filename",""))
            if filename.is_absolute() or filename.suffix.lower()!=".png" or len(filename.parts)!=1:
                raise ValueError("Expected local native PNG texture sidecar")
            source=(path.parent/filename).resolve(strict=True)
            if source.parent!=path.parent.resolve() or not source.is_file() or source.stat().st_size>64*1024*1024:
                raise ValueError("Invalid texture sidecar")
            raw=source.read_bytes()
            if not raw.startswith(bytes.fromhex("89504e470d0a1a0a")):raise ValueError("Invalid PNG texture")
            mat["_base_texture"]=str(source);mat["_base_sha"]=hashlib.sha256(raw).hexdigest()
        shaders[shader.get("name")]=mat
    if any(float(s.get("subsurface_weight",0))>0 for s in shaders.values()):raise ValueError("USD preview subsurface transfer not supported yet")
    for item in root.findall("state"):
        name=item.get("shader");mesh=item.find("mesh")
        if name in groups or name not in shaders or mesh is None:raise ValueError("Unsupported group")
        points=floats(mesh.get("P"));indices=list(map(int,mesh.get("verts").split()))
        counts=list(map(int,mesh.get("nverts").split()))
        if len(points)%3 or sum(counts)!=len(indices) or not counts or any(n!=3 for n in counts) or min(indices)<0 or max(indices)>=len(points)//3:raise ValueError("Invalid geometry")
        # Native +Z-forward coordinate convention -> USD right-handed world.
        p=[(points[i],points[i+1],-points[i+2]) for i in range(0,len(points),3)]
        idx=[v for i in range(0,len(indices),3) for v in (indices[i],indices[i+2],indices[i+1])]
        normals=None
        if item.get('interpolation')=='smooth':
            n=floats(mesh.get('N'),len(points))
            normals=[(n[i],n[i+1],-n[i+2]) for i in range(0,len(n),3)]
        mat=dict(shaders[name])
        if "_base_texture" in mat:
            uv=floats(mesh.get("UV",""),len(p)*2)
            mat["_uv"]=[(uv[i],uv[i+1]) for i in range(0,len(uv),2)]
        groups[name]=(p,idx,counts,mat,normals)
    return camera.attrib,matrix,groups


def read_lights(path):
    root=ET.parse(path).getroot()
    lights=[]
    for transform in root.findall("transform"):
        node=transform.find("state/light")
        if node is None:continue
        if node.get("light_type")!="point":raise ValueError("Unsupported light type")
        p=floats(transform.get("translate"),3)
        power=floats(node.get("strength"),3)
        radius=float(node.get("radius"))
        if min(power)<0 or not math.isfinite(radius) or radius<0:raise ValueError("Invalid light")
        lights.append(((p[0],p[1],-p[2]),power,radius))
    return lights

def export(scene,output,renderer,first=0,last=0,include_lights=False,include_base_textures=False):
    from pxr import Usd,UsdGeom,UsdShade,UsdLux,Gf,Vt,Sdf
    scene=Path(scene).resolve(strict=True);output=Path(output).resolve()
    renderer=Path(renderer).resolve(strict=True)
    if output.exists() or output.suffix not in (".usd",".usda"):raise ValueError("Choose new .usd or .usda output")
    settings=json.loads(scene.read_text())["render"]
    if not 0<=first<=last<settings["frames"] or last-first>=120:raise ValueError("Invalid range")
    digest=hashlib.sha256(scene.read_bytes()).hexdigest()
    texture_dir=output.with_name(output.name+".textures")
    if include_base_textures and texture_dir.exists():raise FileExistsError("Texture directory already exists")
    texture_sources={}
    with tempfile.TemporaryDirectory(prefix="fusion-usd-") as t:
        tmp=Path(t)
        subprocess.run([str(renderer),"--cycles-xml",str(scene),str(tmp),str(first),str(last)],check=True,timeout=600)
        stage=Usd.Stage.CreateInMemory()
        UsdGeom.SetStageUpAxis(stage,UsdGeom.Tokens.y)
        UsdGeom.SetStageMetersPerUnit(stage,1.0)
        stage.SetStartTimeCode(first);stage.SetEndTimeCode(last)
        stage.SetTimeCodesPerSecond(settings["fps"]);stage.SetFramesPerSecond(settings["fps"])
        root=UsdGeom.Xform.Define(stage,"/Fusion3D");stage.SetDefaultPrim(root.GetPrim())
        cam=UsdGeom.Camera.Define(stage,"/Fusion3D/Camera")
        camera_op=cam.AddTransformOp()
        # Explicit clipping range in stage units: avoid importer-dependent defaults.
        cam.GetClippingRangeAttr().Set(Gf.Vec2f(.001,10000))
        reference=None
        objects={}
        light_objects=[]
        def set_sample(attr,value,time):
            # Single-frame USD importers may read the default rather than time samples.
            if time.GetValue()==first:attr.Set(value)
            if last>first:attr.Set(value,time)
        for frame in range(first,last+1):
            c,m,groups=read_frame(tmp/f"frame{frame:05d}.xml",include_base_textures)
            time=Usd.TimeCode(frame)
            if include_lights:
                evaluated=read_lights(tmp/f"frame{frame:05d}.xml")
                if frame==first:
                    for i in range(len(evaluated)):
                        lamp=UsdLux.SphereLight.Define(stage,f"/Fusion3D/Lights/Point_{i:03d}")
                        lamp.CreateNormalizeAttr(True)
                        light_objects.append((lamp,lamp.AddTranslateOp()))
                if len(evaluated)!=len(light_objects):raise ValueError("Changing light count not supported")
                for (lamp,op),(position,power,radius) in zip(light_objects,evaluated):
                    level=max(power)
                    color=[v/level for v in power] if level else [1.,1.,1.]
                    set_sample(op,Gf.Vec3d(*position),time)
                    set_sample(lamp.CreateColorAttr(),Gf.Vec3f(*color),time)
                    set_sample(lamp.CreateIntensityAttr(),level,time)
                    set_sample(lamp.CreateRadiusAttr(),radius,time)
                    set_sample(lamp.CreateTreatAsPointAttr(),radius==0,time)
            signatures={name:(tuple(idx),tuple(counts),len(p),mat.get("_base_sha"),tuple(mat.get("_uv",[]))) for name,(p,idx,counts,mat,normals) in groups.items()}
            if reference is None:reference=signatures
            elif signatures!=reference:raise ValueError("Changing topology or group structure not supported")
            # Matrix rows are local right, up, forward, position; USD camera faces -Z.
            rows=[(m[0],m[1],-m[2],0),(m[4],m[5],-m[6],0),(-m[8],-m[9],m[10],0),(m[12],m[13],-m[14],1)]
            set_sample(camera_op,Gf.Matrix4d(*[v for row in rows for v in row]),time)
            w,h=int(c["width"]),int(c["height"])
            aspect=w/h
            focal=36/(2*math.tan(float(c["fov"])/2))
            set_sample(cam.GetFocalLengthAttr(),focal,time)
            set_sample(cam.GetHorizontalApertureAttr(),36 if aspect>=1 else 36*aspect,time)
            set_sample(cam.GetVerticalApertureAttr(),36/aspect if aspect>=1 else 36,time)
            set_sample(cam.GetFocusDistanceAttr(),float(c["focaldistance"]),time)
            for name,(points,idx,counts,mat,normals) in groups.items():
                if name not in objects:
                    mesh=UsdGeom.Mesh.Define(stage,"/Fusion3D/"+name)
                    mesh.GetSubdivisionSchemeAttr().Set(UsdGeom.Tokens.none)
                    mesh.GetFaceVertexIndicesAttr().Set(Vt.IntArray(idx))
                    mesh.GetFaceVertexCountsAttr().Set(Vt.IntArray(counts))
                    material=UsdShade.Material.Define(stage,"/Fusion3D/Materials/"+name)
                    shader=UsdShade.Shader.Define(stage,str(material.GetPath())+"/Surface")
                    shader.CreateIdAttr("UsdPreviewSurface")
                    shader.CreateOutput("surface",Sdf.ValueTypeNames.Token)
                    material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(),"surface")
                    UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(material)
                    if "_base_texture" in mat:
                        digest_name=mat["_base_sha"]+".png"
                        texture_sources[digest_name]=Path(mat["_base_texture"])
                        if len(texture_sources)>32 or sum(p.stat().st_size for p in texture_sources.values())>256*1024*1024:
                            raise ValueError("USD texture package budget exceeded")
                        primvar=UsdGeom.PrimvarsAPI(mesh).CreatePrimvar("st",Sdf.ValueTypeNames.TexCoord2fArray,UsdGeom.Tokens.vertex)
                        primvar.Set(Vt.Vec2fArray([Gf.Vec2f(*v) for v in mat["_uv"]]))
                        reader=UsdShade.Shader.Define(stage,str(material.GetPath())+"/UV")
                        reader.CreateIdAttr("UsdPrimvarReader_float2")
                        reader.CreateInput("varname",Sdf.ValueTypeNames.Token).Set("st")
                        reader.CreateOutput("result",Sdf.ValueTypeNames.Float2)
                        texture=UsdShade.Shader.Define(stage,str(material.GetPath())+"/BaseTexture")
                        texture.CreateIdAttr("UsdUVTexture")
                        texture.CreateInput("file",Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath("./"+texture_dir.name+"/"+digest_name))
                        texture.CreateInput("sourceColorSpace",Sdf.ValueTypeNames.Token).Set("sRGB")
                        texture.CreateInput("wrapS",Sdf.ValueTypeNames.Token).Set("repeat")
                        texture.CreateInput("wrapT",Sdf.ValueTypeNames.Token).Set("repeat")
                        texture.CreateInput("st",Sdf.ValueTypeNames.Float2).ConnectToSource(reader.ConnectableAPI(),"result")
                        texture.CreateOutput("rgb",Sdf.ValueTypeNames.Float3)
                        shader.CreateInput("diffuseColor",Sdf.ValueTypeNames.Color3f).ConnectToSource(texture.ConnectableAPI(),"rgb")
                    objects[name]=(mesh,shader)
                mesh,shader=objects[name]
                data=Vt.Vec3fArray([Gf.Vec3f(*v) for v in points])
                set_sample(mesh.GetPointsAttr(),data,time)
                set_sample(mesh.GetExtentAttr(),UsdGeom.PointBased.ComputeExtent(data),time)
                if normals is not None:
                    mesh.SetNormalsInterpolation(UsdGeom.Tokens.vertex)
                    set_sample(mesh.GetNormalsAttr(),Vt.Vec3fArray([Gf.Vec3f(*v) for v in normals]),time)
                for target,source in (("diffuseColor","base_color"),("emissiveColor","emission_color")):
                    if target=="diffuseColor" and "_base_texture" in mat:continue
                    set_sample(shader.CreateInput(target,Sdf.ValueTypeNames.Color3f),Gf.Vec3f(*floats(mat[source],3)),time)
                for key in ("metallic","roughness","ior"):
                    set_sample(shader.CreateInput(key,Sdf.ValueTypeNames.Float),float(mat[key]),time)
                if float(mat["transmission_weight"])!=0:raise ValueError("USD preview transmission is not equivalent")
        if hashlib.sha256(scene.read_bytes()).hexdigest()!=digest:raise RuntimeError("Source changed")
        output.parent.mkdir(parents=True,exist_ok=True)
        if not texture_sources:
            if not stage.GetRootLayer().Export(str(output)):raise RuntimeError("USD write failed")
        else:
            import shutil
            with tempfile.TemporaryDirectory(prefix="usd-package-",dir=output.parent) as package:
                package=Path(package);staged=package/texture_dir.name;staged.mkdir()
                for name,source in texture_sources.items():
                    data=source.read_bytes()
                    if hashlib.sha256(data).hexdigest()+".png"!=name:raise RuntimeError("Texture changed")
                    (staged/name).write_bytes(data)
                if not stage.GetRootLayer().Export(str(package/output.name)):raise RuntimeError("USD write failed")
                if output.exists() or texture_dir.exists():raise FileExistsError("Output package exists")
                staged.rename(texture_dir)
                try:(package/output.name).rename(output)
                except OSError:
                    shutil.rmtree(texture_dir)
                    raise
    return output

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("scene");p.add_argument("output");p.add_argument("--renderer",default="build/FusionDocumentRender")
    p.add_argument("--first",type=int,default=0);p.add_argument("--last",type=int,default=0)
    p.add_argument("--include-lights",action="store_true")
    p.add_argument("--include-base-textures",action="store_true",help="Export untinted sRGB PNG base color and UVs")
    a=p.parse_args();print(export(a.scene,a.output,a.renderer,a.first,a.last,a.include_lights,a.include_base_textures))
