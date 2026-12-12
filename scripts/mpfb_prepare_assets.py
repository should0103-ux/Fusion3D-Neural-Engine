"""Prepare installed MPFB assets and an empty scene in an isolated CI profile."""
import importlib
from pathlib import Path
import sys
import zipfile
import bpy

path=Path(sys.argv[sys.argv.index("--")+1]).resolve(strict=True)
with zipfile.ZipFile(path) as archive:
    entries=archive.infolist()
    if len(entries)>20000 or sum(e.file_size for e in entries)>2*1024**3:
        raise ValueError("Asset pack exceeds extraction budget")
    for e in entries:
        p=Path(e.filename)
        if p.is_absolute() or ".." in p.parts or "\\" in e.filename or (e.external_attr>>16)&0o170000==0o120000:
            raise ValueError("Unsafe asset pack entry")
def find(module,symbol):
    matches=[k for k in tuple(sys.modules) if k.endswith(".mpfb.services."+module) or k=="mpfb.services."+module]
    if len(matches)!=1:raise RuntimeError("MPFB must be installed and enabled")
    return getattr(importlib.import_module(matches[0]),symbol)
assets=find("assetservice","AssetService")
locations=find("locationservice","LocationService")
error=assets.fix_and_extract_asset_pack_zip(str(path),locations.get_user_data())
if error:raise RuntimeError(str(error))
for obj in list(bpy.context.scene.objects):bpy.data.objects.remove(obj,do_unlink=True)
print("Installed system asset pack in isolated Blender profile")
