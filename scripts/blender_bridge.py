"""Run inside Blender: import evaluated Fusion3D USD, save an editable blend and render."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import bpy

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source");p.add_argument("output")
    p.add_argument("--width",type=int,default=192);p.add_argument("--height",type=int,default=128)
    p.add_argument("--samples",type=int,default=16)
    p.add_argument("--require-lights",action="store_true")
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    source=Path(a.source).resolve(strict=True);out=Path(a.output).resolve()
    if source.suffix not in (".usd",".usda",".usdc") or out.exists():raise ValueError("Expected USD and new output directory")
    if not 16<=a.width<=4096 or not 16<=a.height<=4096 or not 1<=a.samples<=128:raise ValueError("Invalid render settings")
    original=sha(source)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=bpy.ops.wm.usd_import(filepath=str(source),set_frame_range=True,import_cameras=True,import_meshes=True,import_materials=True,import_lights=True)
    if "FINISHED" not in result:raise RuntimeError("Blender USD import failed")
    scene=bpy.context.scene
    meshes=[o for o in scene.objects if o.type=="MESH"]
    cameras=[o for o in scene.objects if o.type=="CAMERA"]
    if not meshes or len(cameras)!=1 or not any(o.data.materials for o in meshes):raise RuntimeError("Expected imported editable geometry, camera and material")
    scene.camera=cameras[0]
    first,last=scene.frame_start,scene.frame_end
    scene.frame_set(first);start=list(scene.camera.matrix_world.translation)
    scene.frame_set(last);end=list(scene.camera.matrix_world.translation)
    imported_lights=[o for o in scene.objects if o.type=="LIGHT"]
    if a.require_lights and not imported_lights:raise RuntimeError("Expected imported native lighting")
    # Older USD files may contain no lights; retain the documented preview fallback.
    if not imported_lights:
        lamp=bpy.data.lights.new("Fusion preview light","AREA");lamp.energy=700;lamp.shape="DISK";lamp.size=4
        obj=bpy.data.objects.new("Fusion preview light",lamp);scene.collection.objects.link(obj);obj.location=(0,-3,5)
        from mathutils import Vector
        obj.rotation_euler=(Vector((0,0,0))-obj.location).to_track_quat("-Z","Y").to_euler()
    if not scene.world:scene.world=bpy.data.worlds.new("Fusion preview world")
    scene.world.use_nodes=True
    scene.world.node_tree.nodes.get("Background").inputs["Color"].default_value=(.15,.15,.15,1)
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value=.4
    scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=a.samples
    scene.render.resolution_x=a.width;scene.render.resolution_y=a.height;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    out.mkdir(parents=True)
    scene.frame_set(first)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"scene.blend"))
    for i in sorted({first,last}):
        scene.frame_set(i);scene.render.filepath=str(out/f"frame{i:05d}.png")
        bpy.ops.render.render(write_still=True)
    if sha(source)!=original:raise RuntimeError("USD source modified")
    report={"schema":"fusion3d.blender_bridge.v1","blender_version":bpy.app.version_string,
            "source_sha256":original,"blend_sha256":sha(out/"scene.blend"),
            "mesh_count":len(meshes),"vertices":sum(len(o.data.vertices) for o in meshes),
            "material_count":len(bpy.data.materials),"camera_count":len(cameras),
            "first":first,"last":last,"camera_start":start,"camera_end":end,
            "preview_lighting_added":not bool(imported_lights),"original_native_light_transfer":bool(imported_lights),
            "imported_light_count":len(imported_lights),"imported_light_names":[o.name for o in imported_lights],
            "radiometric_parity_verified":False,
            "evaluated_geometry_not_native_rig":True}
    (out/"report.json").write_text(json.dumps(report,indent=2))
if __name__=="__main__":main()
