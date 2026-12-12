"""Portable snapshot of a bounded, local native scene and supported asset dependencies."""
import hashlib
import json
from pathlib import Path
import struct

def digest(data):
    return hashlib.sha256(data).hexdigest()

def relative_file(root,name):
    if not isinstance(name,str) or not name or "\\" in name or ":" in name:
        raise ValueError("Expected relative local file path")
    path=Path(name)
    if path.is_absolute() or any(p in ("..",".") for p in path.parts):
        raise ValueError("Path outside source directory")
    result=(root/path).resolve(strict=True)
    if not result.is_relative_to(root) or not result.is_file():
        raise ValueError("Asset outside source directory")
    return result

def validate_glb(data):
    if len(data)<20:raise ValueError("Truncated GLB")
    magic,version,total=struct.unpack_from("<4sII",data)
    if magic!=b"glTF" or version!=2 or total!=len(data):raise ValueError("Invalid GLB v2 header")
    chunks=[];pos=12
    while pos<len(data):
        if pos+8>len(data):raise ValueError("Truncated GLB chunk")
        length,kind=struct.unpack_from("<II",data,pos);pos+=8
        if length%4 or pos+length>len(data):raise ValueError("Invalid GLB chunk length")
        chunks.append((kind,data[pos:pos+length]));pos+=length
    if len(chunks)!=2 or [c[0] for c in chunks]!=[0x4e4f534a,0x004e4942]:
        raise ValueError("Expected GLB JSON and embedded BIN chunks")
    doc=json.loads(chunks[0][1].decode("utf-8"))
    if not isinstance(doc,dict) or doc.get("asset",{}).get("version")!="2.0":raise ValueError("Invalid glTF version")
    def inspect(v):
        if isinstance(v,dict):
            if "uri" in v or any(v.get(k) for k in ("extensions","extensionsUsed","extensionsRequired")):
                raise ValueError("External URIs and extension-dependent GLB are not supported")
            for child in v.values():inspect(child)
        elif isinstance(v,list):
            for child in v:inspect(child)
    inspect(doc)
    buffers=doc.get("buffers")
    if not isinstance(buffers,list) or len(buffers)!=1 or not isinstance(buffers[0],dict):
        raise ValueError("Expected a single embedded buffer")
    size=buffers[0].get("byteLength")
    if type(size) is not int or size<=0 or not size<=len(chunks[1][1])<=size+3:
        raise ValueError("Invalid embedded buffer length")
    views=doc.get("bufferViews",[])
    if not isinstance(views,list):raise ValueError("Invalid buffer views")
    for view in views:
        if not isinstance(view,dict) or view.get("buffer")!=0:raise ValueError("Invalid buffer view")
        offset,length=view.get("byteOffset",0),view.get("byteLength")
        if type(offset) is not int or type(length) is not int or offset<0 or length<1 or offset+length>size:
            raise ValueError("GLB view outside BIN")
    for image in doc.get("images",[]):
        if not isinstance(image,dict) or type(image.get("bufferView")) is not int or not 0<=image["bufferView"]<len(views) or image.get("mimeType") not in ("image/png","image/jpeg"):
            raise ValueError("GLB images must be embedded PNG/JPEG")
    return doc

def snapshot(scene_name,root,folder):
    root=Path(root).resolve(strict=True)
    source=relative_file(root,scene_name)
    if source.suffix.lower()!=".json" or source.stat().st_size>32*1024*1024:
        raise ValueError("Expected bounded native JSON scene")
    original=source.read_bytes()
    scene=json.loads(original)
    if not isinstance(scene,dict) or not isinstance(scene.get("render"),dict) or not isinstance(scene.get("objects"),list):
        raise ValueError("Invalid native scene")
    asset_root=source.parent
    records=[];copied={};size=0
    def copy(name,kind):
        nonlocal size
        p=relative_file(asset_root,name)
        ext=p.suffix.lower()
        if kind=="asset" and ext not in (".obj",".glb"):raise ValueError("Native production packages self-contained OBJ or GLB only")
        if kind=="texture" and ext!=".png":raise ValueError("Native production textures require PNG")
        if p in copied:return copied[p]
        if len(records)>=64 or p.stat().st_size>64*1024*1024 or size+p.stat().st_size>128*1024*1024:
            raise ValueError("Asset budget exceeded")
        data=p.read_bytes()
        if ext==".obj":
            # Restricted geometry-only OBJ: no MTL, external files or freeform directives.
            for line in data.decode("utf-8").splitlines():
                tokens=line.split("#",1)[0].split()
                if tokens and (tokens[0] not in ("v","vt","vn","f","o","g","s","usemtl") or line.rstrip().endswith("\\")):
                    raise ValueError("OBJ must contain self-contained polygon geometry")
        elif ext==".glb":
            validate_glb(data)
        elif not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("Invalid PNG signature")
        rel=f"assets/asset-{len(records):03d}{ext}"
        target=folder/rel;target.parent.mkdir(exist_ok=True)
        target.write_bytes(data);size+=len(data)
        copied[p]=rel
        records.append({"original":p.relative_to(asset_root).as_posix(),"packaged":rel,"sha256":digest(data),"bytes":len(data)})
        return rel
    for obj in scene["objects"]:
        if not isinstance(obj,dict):raise ValueError("Invalid native object")
        if "asset" in obj:obj["asset"]=copy(obj["asset"],"asset")
        material=obj.get("material",{})
        if not isinstance(material,dict):raise ValueError("Invalid material")
        for k in ("colorMap","roughnessMap","metallicMap","normalMap"):
            if k in material:material[k]=copy(material[k],"texture")
    env=scene.get("environment",{})
    if not isinstance(env,dict):raise ValueError("Invalid environment")
    if "map" in env:env["map"]=copy(env["map"],"texture")
    if digest(source.read_bytes())!=digest(original):raise RuntimeError("Source scene changed during snapshot")
    return scene,{"source":source.relative_to(root).as_posix(),"source_sha256":digest(original),"assets":records}
