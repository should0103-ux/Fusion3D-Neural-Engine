from pathlib import Path
import sys
from pxr import Usd,UsdGeom,UsdShade
stage=Usd.Stage.Open(sys.argv[1])
if not stage or stage.GetStartTimeCode()!=0 or stage.GetEndTimeCode()!=11:raise RuntimeError("Missing timeline")
camera=UsdGeom.Camera.Get(stage,"/Fusion3D/Camera")
if not camera:raise RuntimeError("Missing camera")
a=camera.ComputeLocalToWorldTransform(Usd.TimeCode(0))
b=camera.ComputeLocalToWorldTransform(Usd.TimeCode(11))
if a==b:raise RuntimeError("Camera did not move")
meshes=[UsdGeom.Mesh(p) for p in stage.Traverse() if p.IsA(UsdGeom.Mesh)]
if len(meshes)!=2:raise RuntimeError("Missing geometry")
for mesh in meshes:
    points=mesh.GetPointsAttr()
    if len(points.GetTimeSamples())!=12 or len(points.Get(0))<3:raise RuntimeError("Missing samples")
    material,_=UsdShade.MaterialBindingAPI(mesh).ComputeBoundMaterial()
    if not material:raise RuntimeError("Missing material")
print("USD stage reopened; geometry, material binding and animated camera verified")
