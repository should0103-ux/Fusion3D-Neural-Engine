"""Compare native camera XML before and after actual editor animated split."""
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

renderer=Path(sys.argv[1]).resolve(strict=True)
out=Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=False)
subprocess.run(["node",str(Path(__file__).with_name("camera_split_fixture.mjs")),str(out)],check=True,timeout=60)
for label in ("before","after"):
    subprocess.run([str(renderer),"--cycles-xml",str(out/f"{label}.json"),str(out/label),"0","15"],check=True,timeout=120)
errors=[]
for i in range(16):
    def camera(label):
        root=ET.parse(out/label/f"frame{i:05d}.xml").getroot()
        tr=root.find("transform[camera]")
        return list(map(float,tr.get("matrix").split())),tr.find("camera").attrib
    a,ac=camera("before");b,bc=camera("after")
    assert ac.keys()==bc.keys()
    error=max(abs(x-y) for x,y in zip(a,b))
    for k in ac:
        try:x,y=float(ac[k]),float(bc[k])
        except ValueError:assert ac[k]==bc[k];continue
        error=max(error,abs(x-y))
    assert error<1e-5,(i,error)
    errors.append(error)
(out/"report.json").write_text(json.dumps({"frames":16,"split_time":.375,"max_native_camera_error":max(errors),"native_evaluation_verified":True},indent=2))
print("Native camera matrix and lens parity verified before and after animated shot split")
