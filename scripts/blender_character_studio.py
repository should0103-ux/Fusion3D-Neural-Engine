"""Build an editable, original two-shot studio sequence from a licensed clothed GLB.
This is asset-based animation, not automatic human synthesis.
Run inside Blender 4.5 with -- SOURCE OUTPUT.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def aim(obj,target):
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source");p.add_argument("output")
    p.add_argument("--frames",type=int,default=16)
    p.add_argument("--samples",type=int,default=12)
    p.add_argument("--cinematic",action="store_true",help="Animate camera dolly, focal length and optical focus")
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    source=Path(a.source).resolve(strict=True);out=Path(a.output).resolve()
    if source.suffix.lower()!=".glb" or source.stat().st_size>128*1024*1024 or out.exists():raise ValueError("Expected bounded local GLB and new output directory")
    if not 8<=a.frames<=120 or not 1<=a.samples<=128:raise ValueError("Invalid render budget")
    original=sha(source)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.fps=24
    if "FINISHED" not in bpy.ops.import_scene.gltf(filepath=str(source)):raise RuntimeError("GLB import failed")
    meshes=[o for o in scene.objects if o.type=="MESH"]
    rigs=[o for o in scene.objects if o.type=="ARMATURE"]
    if not meshes or not rigs or not bpy.data.actions or not any(o.data.materials for o in meshes):raise ValueError("Expected animated, rigged, material-bearing character")
    if not any(any(m.type=="ARMATURE" for m in o.modifiers) for o in meshes):raise ValueError("Missing editable skin binding")
    scene.frame_set(1)
    graph=bpy.context.evaluated_depsgraph_get()
    corners=[o.evaluated_get(graph).matrix_world @ Vector(v) for o in meshes for v in o.evaluated_get(graph).bound_box]
    low=Vector(tuple(min(v[i] for v in corners) for i in range(3)))
    high=Vector(tuple(max(v[i] for v in corners) for i in range(3)))
    height=high.z-low.z
    if not math.isfinite(height) or height<.001 or height>1000:raise ValueError("Invalid character bounds")
    center=(low+high)/2
    target=Vector((center.x,center.y,low.z+.56*height))
    # Keep original rig, weights, material nodes, textures and animation untouched.
    bpy.ops.mesh.primitive_plane_add(size=height*30,location=(center.x,center.y,low.z-.005*height))
    floor=bpy.context.object;floor.name="Studio floor"
    mat=bpy.data.materials.new("Studio slate");mat.diffuse_color=(.16,.19,.23,1);mat.use_nodes=True
    mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value=mat.diffuse_color
    floor.data.materials.append(mat)
    def camera(name,offset,lens,look):
        data=bpy.data.cameras.new(name);obj=bpy.data.objects.new(name,data);scene.collection.objects.link(obj)
        obj.location=target+Vector(offset)*height;data.lens=lens;data.clip_end=height*100
        data.clip_start=height*.001;aim(obj,look)
        return obj
    cam1=camera("Wide",(.1,-2.8,.25),50,target)
    cam2=camera("Three-quarter",(.85,-2.15,.24),45,target+Vector((0,0,.12*height)))
    for name,offset,power,size in (("Key",(-1.6,-2,2),350,1.3),("Fill",(1.5,-1.2,1),140,1.6),("Rim",(.4,1.5,1.8),260,1.0)):
        data=bpy.data.lights.new(name,"AREA");obj=bpy.data.objects.new(name,data);scene.collection.objects.link(obj)
        obj.location=target+Vector(offset)*height;data.energy=power*height*height;data.shape="DISK";data.size=size*height;aim(obj,target)
    scene.world=bpy.data.worlds.new("Studio world");scene.world.use_nodes=True
    scene.world.node_tree.nodes.get("Background").inputs["Color"].default_value=(.25,.25,.25,1)
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value=.35
    scene.frame_start=1;scene.frame_end=a.frames
    split=a.frames//2+1
    scene.timeline_markers.new("Wide",frame=1).camera=cam1
    scene.timeline_markers.new("Three-quarter",frame=split).camera=cam2
    scene.camera=cam1
    if a.cinematic:
        for camera,begin,end,shift in ((cam1,1,split-1,(.16,.28,.04)),(cam2,split,a.frames,(-.18,.20,.06))):
            base=camera.location.copy();lens=camera.data.lens
            camera.data.dof.use_dof=True
            camera.data.dof.aperture_fstop=4.0
            for frame,factor in ((begin,0),(end,1)):
                camera.location=base+Vector(shift)*height*factor
                aim(camera,target)
                camera.data.lens=lens*(1+.12*factor)
                camera.data.dof.focus_distance=(target-camera.location).length
                for prop in ("location","rotation_euler"):camera.keyframe_insert(data_path=prop,frame=frame)
                for prop in ("lens","dof.focus_distance"):camera.data.keyframe_insert(data_path=prop,frame=frame)
    # Projection must use the final render aspect ratio, not Blender's default.
    scene.render.resolution_x=192;scene.render.resolution_y=256;scene.render.resolution_percentage=100
    def projected_bounds(frame):
        scene.frame_set(frame)
        graph=bpy.context.evaluated_depsgraph_get()
        projected=[]
        for mesh in meshes:
            evaluated=mesh.evaluated_get(graph)
            projected.extend(world_to_camera_view(scene,scene.camera,evaluated.matrix_world @ Vector(v)) for v in evaluated.bound_box)
        if not projected or not all(math.isfinite(x) for v in projected for x in v) or min(v.z for v in projected)<=0:
            raise RuntimeError("Character behind camera or invalid projection")
        bounds=[min(v.x for v in projected),min(v.y for v in projected),max(v.x for v in projected),max(v.y for v in projected)]
        return {"frame":frame,"camera":scene.camera.name,"normalized_bounds":bounds,
                "height_fraction":bounds[3]-bounds[1],"width_fraction":bounds[2]-bounds[0]}
    fit_records=[]
    if a.cinematic:
        # Preserve the relative zoom and dolly animation, only widen the lens if needed.
        # Sample every integer output frame, with 1% extra guard beyond acceptance margin.
        for camera,begin,end in ((cam1,1,split-1),(cam2,split,a.frames)):
            original_lenses=[]
            for frame in (begin,end):
                scene.frame_set(frame);original_lenses.append(camera.data.lens)
            for attempt in range(9):
                factor=.92**attempt
                for frame,lens in zip((begin,end),original_lenses):
                    scene.frame_set(frame);camera.data.lens=lens*factor
                    camera.data.keyframe_insert(data_path="lens",frame=frame)
                bounds=[projected_bounds(frame) for frame in range(begin,end+1)]
                if all(min(v["normalized_bounds"][:2])>=.03 and max(v["normalized_bounds"][2:])<=.97 for v in bounds):
                    fit_records.append({"camera":camera.name,"lens_scale":factor,"attempts":attempt+1})
                    break
            else:
                raise RuntimeError("Unable to fit character inside cinematic margins")
    def camera_state(frame):
        scene.frame_set(frame)
        c=scene.camera
        return {"frame":frame,"camera":c.name,"location":list(c.matrix_world.translation),"lens":c.data.lens,"focus_distance":c.data.dof.focus_distance,"dof":c.data.dof.use_dof}
    states=[camera_state(i) for i in (1,split-1,split,a.frames)]
    def pose(frame):
        scene.frame_set(frame)
        return [float(x) for o in rigs for b in o.pose.bones for row in b.matrix for x in row]
    first=pose(1);last=pose(a.frames)
    motion=max(abs(x-y) for x,y in zip(first,last))
    if motion<1e-5:raise RuntimeError("No imported bone motion observed")
    scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=a.samples
    scene.cycles.use_denoising=True
    scene.render.resolution_x=192;scene.render.resolution_y=256;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG";scene.render.film_transparent=False
    out.mkdir(parents=True)
    scene.frame_set(1)
    bpy.ops.file.pack_all()
    scene.render.filepath="//frames/frame"
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"character.blend"))
    (out/"frames").mkdir()
    framing=[projected_bounds(frame) for frame in range(1,a.frames+1)]
    for frame in range(1,a.frames+1):
        scene.frame_set(frame)
        scene.render.filepath=str(out/"frames"/f"frame{frame:05d}.png")
        bpy.ops.render.render(write_still=True)
    if sha(source)!=original:raise RuntimeError("Input modified")
    report={"schema":"fusion3d.character_studio.v1","source_sha256":original,"blend_sha256":sha(out/"character.blend"),
            "blender_version":bpy.app.version_string,"mesh_count":len(meshes),"vertex_count":sum(len(o.data.vertices) for o in meshes),
            "armature_count":len(rigs),"bone_count":sum(len(o.data.bones) for o in rigs),"action_count":len(bpy.data.actions),
            "material_count":len(bpy.data.materials),"packed_images":sum(bool(i.packed_file) for i in bpy.data.images),
            "frame_count":a.frames,"fps":24,"shot_cut":split,"bone_motion_max":motion,
            "cinematic_camera_motion":a.cinematic,"camera_states":states,"projected_character_bounds":framing,"auto_framing":fit_records,
            "source_asset_based":True,"human_generated_from_prompt":False,"visual_quality_human_reviewed":False}
    (out/"report.json").write_text(json.dumps(report,indent=2))
if __name__=="__main__":main()
