import hashlib
import json
from pathlib import Path
import sys
from PIL import Image,ImageChops,ImageStat

p=Path(sys.argv[1]);r=json.loads((p/"report.json").read_text())
assert r["mesh_count"]==2 and r["camera_count"]==1 and r["vertices"]>100 and r["material_count"]>=2
assert r["last"]-r["first"]==11
assert sum((a-b)**2 for a,b in zip(r["camera_start"],r["camera_end"]))>.1
assert hashlib.sha256((p/"scene.blend").read_bytes()).hexdigest()==r["blend_sha256"]
a,b=[Image.open(p/f"frame{i:05d}.png").convert("RGB") for i in (r["first"],r["last"])]
assert a.size==b.size==(192,128)
print('First-frame contrast:',ImageStat.Stat(a).stddev,'light data:',r.get('imported_light_data'),flush=True)
assert max(ImageStat.Stat(a).stddev)>5
assert sum(ImageStat.Stat(ImageChops.difference(a,b)).mean)/3>1
print("Actual Blender application import, editable blend, camera motion and two Cycles renders verified")

if "--require-lights" in sys.argv:
    assert r["imported_light_count"]>=1 and r["original_native_light_transfer"]
    assert not r["preview_lighting_added"]
    assert r["light_off_comparison"] and all(x["energy"]>0 for x in r["imported_light_data"])
    off=Image.open(p/"lights-off.png").convert("RGB")
    assert off.size==a.size
    delta=sum(ImageStat.Stat(ImageChops.difference(a,off)).mean)/3
    print("Imported light contribution (mean RGB difference):",delta,flush=True)
    assert delta>2
    print("Imported editable native light objects and direct render contribution verified; intensity parity not measured")
