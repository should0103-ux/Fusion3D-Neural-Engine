"""Portable snapshot of a bounded, local native scene and supported asset dependencies."""
import hashlib
import json
from pathlib import Path
import re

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
        if kind=="asset" and ext!=".obj":raise ValueError("Native production currently packages self-contained OBJ only")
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
