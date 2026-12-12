"""Turn an already verified dressed MPFB character into an editable two-shot studio.
Run in Blender on the generated blend. Retains the original geometry and actions.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import bpy
from mathutils import Vector,Matrix
from bpy_extras.object_utils import world_to_camera_view

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("output");a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    source=Path(bpy.data.filepath).resolve(strict=True);out=Path(a.output).resolve()
    if out.exists():raise FileExistsError("Choose a new output folder")
    report=json.loads((source.parent/"report.json").read_text())
    if report["schema"]!="fusion3d.mpfb_character.v1" or not report["adult_clothed"] or not report["parametric_creation"]:raise ValueError("Expected verified dressed character source")
    scene=bpy.context.scene;meshes=[o for o in scene.objects if o.type=="MESH"];rigs=[o for o in scene.objects if o.type=="ARMATURE"]
    if len(rigs)!=1 or not meshes or not scene.camera or not bpy.data.actions:raise RuntimeError("Incomplete generated character")
    if not all(bpy.data.objects.get(n) for role in ("clothes","hair","eyes") for n in report["components"][role]):raise RuntimeError("Required generated components missing")
    original=sha(source)
    scene.frame_start=1;scene.frame_end=24;scene.render.fps=12
    scene.render.resolution_x=192;scene.render.resolution_y=256;scene.render.resolution_percentage=100
    scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=12
    scene.frame_set(1)
    def bounds():
        graph=bpy.context.evaluated_depsgraph_get()
        return [o.evaluated_get(graph).matrix_world@Vector(v) for o in meshes for v in o.evaluated_get(graph).bound_box]
    points=bounds()
    center=Vector(tuple((min(v[i] for v in points)+max(v[i] for v in points))/2 for i in range(3)))
    wide=scene.camera;wide.name="Wide"
    other=wide.copy();other.data=wide.data.copy();scene.collection.objects.link(other);other.name="Three-quarter"
    other.location=center+Matrix.Rotation(math.radians(25),3,"Z")@(wide.location-center)
    other.rotation_euler=(center-other.location).to_track_quat("-Z","Y").to_euler()
    scene.timeline_markers.clear()
    scene.timeline_markers.new("Wide",frame=1).camera=wide
    scene.timeline_markers.new("Three-quarter",frame=13).camera=other
    def projection(frame):
        scene.frame_set(frame);points=bounds()
        p=[world_to_camera_view(scene,scene.camera,v) for v in points]
        if not p or min(v.z for v in p)<=0:raise RuntimeError("Invalid camera depth")
        return [min(v.x for v in p),min(v.y for v in p),max(v.x for v in p),max(v.y for v in p)]
    for cam,begin,end in ((wide,1,12),(other,13,24)):
        initial=cam.data.lens
        for attempt in range(9):
            cam.data.lens=initial*.92**attempt
            if all(min(b[:2])>=.03 and max(b[2:])<=.97 for b in (projection(i) for i in range(begin,end+1))):break
        else:raise RuntimeError("Unable to frame generated character")
    framing=[projection(i) for i in range(1,25)]
    def pose(i):
        scene.frame_set(i)
        return [v for rig in rigs for bone in rig.pose.bones for row in bone.matrix for v in row]
    first=pose(1);mid=pose(12);motion=max(abs(x-y) for x,y in zip(first,mid))
    if motion<1e-5:raise RuntimeError("Generated character action is not moving")
    out.mkdir(parents=True);(out/"frames").mkdir()
    scene.frame_set(1);bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"character.blend"))
    for i in range(1,25):
        scene.frame_set(i);scene.render.filepath=str(out/"frames"/f"frame{i:05d}.png")
        bpy.ops.render.render(write_still=True)
    if sha(source)!=original:raise RuntimeError("Generated source modified")
    r={"schema":"fusion3d.character_studio.v1","source_sha256":original,"source_asset_based":False,"parametric_character_generated":True,"human_generated_from_prompt":False,
       "blend_sha256":sha(out/"character.blend"),"mesh_count":len(meshes),"vertex_count":sum(len(o.data.vertices) for o in meshes),
       "bone_count":sum(len(o.data.bones) for o in rigs),"action_count":len(bpy.data.actions),"packed_images":sum(bool(i.packed_file) for i in bpy.data.images),
       "fps":12,"frame_count":24,"shot_cut":13,"bone_motion_max":motion,"projected_character_bounds":framing,"visual_quality_human_reviewed":False}
    (out/"report.json").write_text(json.dumps(r,indent=2))
if __name__=="__main__":main()
