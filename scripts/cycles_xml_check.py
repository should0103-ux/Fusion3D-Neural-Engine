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
    # Sphere mesh is centered at the origin in this fixture; every face must wind outwards.
    sphere=max(root.findall("state/mesh"),key=lambda m:len(m.get("P").split()))
    coords=list(map(float,sphere.get("P").split()))
    for i in range(0,len(coords),9):
        a,b,c=[coords[i+j:i+j+3] for j in (0,3,6)]
        e=[b[k]-a[k] for k in range(3)];f=[c[k]-a[k] for k in range(3)]
        n=[e[1]*f[2]-e[2]*f[1],e[2]*f[0]-e[0]*f[2],e[0]*f[1]-e[1]*f[0]]
        assert sum(n[k]*a[k] for k in range(3))>0,"Inward or degenerate sphere triangle"
    assert all(light.get("radius") is not None for light in root.findall("transform/light"))
assert a.find("transform").get("matrix")!=b.find("transform").get("matrix")
