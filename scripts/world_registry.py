"""Persistent, content-addressed native scene snapshots for repeatable productions."""
import argparse
import json
from pathlib import Path
import re
import tempfile
from production_assets import snapshot,digest,relative_file

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode("utf-8")

def identifier(name,version=None):
    if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}",name):
        raise ValueError("Invalid world name")
    if version is not None and (not isinstance(version,str) or not re.fullmatch(r"[0-9a-f]{64}",version)):
        raise ValueError("Expected full SHA256 world version")

def identity(scene_hash,assets):
    return {"scene_sha256":scene_hash,"assets":[{k:a[k] for k in ("packaged","sha256","bytes")} for a in assets]}

def verify(root,name,version):
    identifier(name,version)
    root=Path(root).resolve(strict=True)
    folder=(root/name/version).resolve(strict=True)
    if not folder.is_relative_to(root) or folder!=root/name/version:raise ValueError("World path escaped registry")
    m=json.loads(relative_file(folder,"manifest.json").read_text(encoding="utf-8"))
    if m.get("schema")!="fusion3d.world.v1" or m.get("name")!=name or m.get("version")!=version:
        raise ValueError("World manifest identity mismatch")
    scene=relative_file(folder,"scene.json")
    assets=m["assets"]
    if not isinstance(assets,list) or len(assets)>64 or len({a["packaged"] for a in assets})!=len(assets):
        raise ValueError("Invalid world assets")
    for a in assets:
        if not re.fullmatch(r"assets/asset-[0-9]{3}\.(obj|glb|png)",a["packaged"]):raise ValueError("Invalid packaged asset path")
        p=relative_file(folder,a["packaged"])
        if p.stat().st_size!=a["bytes"] or p.stat().st_size>64*1024*1024 or digest(p.read_bytes())!=a["sha256"]:
            raise ValueError("World asset hash mismatch")
    if scene.stat().st_size>32*1024*1024:raise ValueError("World scene exceeds budget")
    h=digest(scene.read_bytes())
    if h!=m["scene_sha256"] or digest(canonical(identity(h,assets)))!=version:raise ValueError("World content hash mismatch")
    return folder,m

def publish(root,name,source):
    identifier(name)
    source=Path(source).resolve(strict=True)
    root=Path(root).resolve();root.mkdir(parents=True,exist_ok=True)
    destination=root/name;destination.mkdir(exist_ok=True)
    if destination.resolve()!=destination:raise ValueError("World name points outside registry")
    with tempfile.TemporaryDirectory(prefix=".world-",dir=destination) as tmp:
        staged=Path(tmp)/"version";staged.mkdir()
        scene,meta=snapshot(source.name,source.parent,staged)
        data=canonical(scene)
        (staged/"scene.json").write_bytes(data)
        core=identity(digest(data),meta["assets"])
        version=digest(canonical(core))
        manifest={"schema":"fusion3d.world.v1","name":name,"version":version,**core}
        (staged/"manifest.json").write_bytes(canonical(manifest))
        target=destination/version
        if not target.exists():
            try:staged.rename(target)
            except FileExistsError:pass
        verify(root,name,version)
    return version

def materialize(root,reference,folder):
    if not isinstance(reference,dict) or set(reference)!={"name","version"}:raise ValueError("Expected world name and pinned version")
    source,m=verify(root,reference["name"],reference["version"])
    scene,meta=snapshot("scene.json",source,folder)
    if identity(meta["source_sha256"],meta["assets"])!=identity(m["scene_sha256"],m["assets"]):
        raise RuntimeError("World snapshot differs from pinned content")
    verify(root,reference["name"],reference["version"])
    meta["world"]={"name":m["name"],"version":m["version"]}
    return scene,meta

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    add=sub.add_parser("publish");add.add_argument("registry");add.add_argument("name");add.add_argument("scene")
    check=sub.add_parser("verify");check.add_argument("registry");check.add_argument("name");check.add_argument("version")
    a=p.parse_args()
    if a.command=="publish":print(publish(a.registry,a.name,a.scene))
    else:print(json.dumps(verify(a.registry,a.name,a.version)[1],indent=2))
