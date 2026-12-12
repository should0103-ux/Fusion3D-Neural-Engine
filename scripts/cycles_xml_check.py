import sys
from pathlib import Path
import xml.etree.ElementTree as ET
p=Path(sys.argv[1]);a,b=[ET.parse(p/f"frame{i:05d}.xml").getroot() for i in (0,11)]
for root in (a,b):
    assert root.tag=="cycles"
    camera=root.find("transform/camera")
    assert camera.get("width")=="192"
    assert camera.get("height")=="128"
    for mesh in root.findall("state/mesh"):
        p=mesh.get("P").split();v=mesh.get("verts").split()
        assert len(p)==len(v)*3 and len(v)%3==0
    assert len(root.findall("state/mesh"))==2
assert a.find("transform").get("matrix")!=b.find("transform").get("matrix")
