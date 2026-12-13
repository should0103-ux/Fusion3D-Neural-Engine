"""Run inside Blender: import evaluated Fusion3D USD, save an editable blend and render."""
import argparse
import hashlib
import json
import math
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
    p.add_argument("--require-base-texture",action="store_true")
    p.add_argument("--light-intensity-scale",type=float,default=1.0)
    p.add_argument("--verify-light-contribution",action="store_true")
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    source=Path(a.source).resolve(strict=True);out=Path(a.output).resolve()
    if source.suffix not in (".usd",".usda",".usdc") or out.exists():raise ValueError("Expected USD and new output directory")
    if not 16<=a.width<=4096 or not 16<=a.height<=4096 or not 1<=a.samples<=128:raise ValueError("Invalid render settings")
    if not math.isfinite(a.light_intensity_scale) or not 0<a.light_intensity_scale<=1000:raise ValueError("Invalid light scale")
    original=sha(source)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=bpy.ops.wm.usd_import(filepath=str(source),set_frame_range=True,import_cameras=True,import_meshes=True,import_materials=True,import_lights=True,light_intensity_scale=a.light_intensity_scale)
    if "FINISHED" not in result:raise RuntimeError("Blender USD import failed")
    scene=bpy.context.scene
    meshes=[o for o in scene.objects if o.type=="MESH"]
    cameras=[o for o in scene.objects if o.type=="CAMERA"]
    if not meshes or len(cameras)!=1 or not any(o.data.materials for o in meshes):raise RuntimeError("Expected imported editable geometry, camera and material")
    scene.camera=cameras[0]
    texture_images=[];texture_links=[]
    if a.require_base_texture:
        # Experimental local preview clipping only; do not change established USD camera import.
        scene.camera.data.clip_start=.01
        scene.camera.data.clip_end=1000
        # Normalize imported optical units without changing focal/sensor ratio.
        # The USD importer may use very large lens and sensor values for meter stages.
        camera=scene.camera.data
        if camera.type=="PERSP" and camera.sensor_width>100:
            factor=36/camera.sensor_width
            camera.lens*=factor;camera.sensor_width*=factor;camera.sensor_height*=factor
        for mesh in meshes:
            for material in mesh.data.materials:
                if not material or not material.use_nodes:continue
                for node in material.node_tree.nodes:
                    if node.type=="BSDF_PRINCIPLED":
                        links=node.inputs["Base Color"].links
                        for link in links:
                            upstream=link.from_node
                            if upstream.type=="TEX_IMAGE" and upstream.image is not None:
                                if not mesh.data.uv_layers:raise RuntimeError("Textured mesh lost UVs")
                                texture_images.append(upstream.image)
                                texture_links.append((material,node,link.from_socket))
        if not texture_images:raise RuntimeError("No editable connected base-color texture imported")
        bpy.ops.file.pack_all()
        if not all(image.packed_file and image.size[0]>0 for image in texture_images):
            raise RuntimeError("Imported texture missing packed pixels")
    # Blender clamps its render range to frame 1; a static USD stage at time 0
    # has no animated samples and can safely be evaluated at frame 1.
    first,last=scene.frame_start,scene.frame_end
    if a.require_base_texture and first==last==0:
        scene.frame_start=1;scene.frame_end=1;first=last=1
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
    diagnostics={}
    if a.require_base_texture:
        from bpy_extras.object_utils import world_to_camera_view
        from mathutils import Vector
        graph=bpy.context.evaluated_depsgraph_get()
        for mesh in meshes:
            evaluated=mesh.evaluated_get(graph)
            p=[world_to_camera_view(scene,scene.camera,evaluated.matrix_world@Vector(v)) for v in evaluated.bound_box]
            diagnostics[mesh.name]={"projected_bounds":[min(v.x for v in p),min(v.y for v in p),max(v.x for v in p),max(v.y for v in p)],
                "min_camera_depth":min(v.z for v in p),"uv_layers":[layer.name for layer in mesh.data.uv_layers]}
        origin=scene.camera.matrix_world.translation
        direction=scene.camera.matrix_world.to_quaternion()@Vector((0,0,-1))
        hit,location,normal,index,obj,matrix=scene.ray_cast(graph,origin,direction)
        print("Texture center ray:",json.dumps({"hit":hit,"object":obj.name if obj else None,"direction":list(direction),"location":list(location)}),flush=True)
        for mesh in meshes:
            print("Texture mesh render state:",json.dumps({"name":mesh.name,"hide_render":mesh.hide_render,"visible_camera":mesh.visible_camera,"polygons":len(mesh.data.polygons),"evaluated_polygons":len(mesh.evaluated_get(graph).data.polygons),"matrix":[list(row) for row in mesh.matrix_world],"collections":[{"name":c.name,"hide_render":c.hide_render} for c in mesh.users_collection]}),flush=True)
        print("Texture import diagnostics:",json.dumps({"camera":list(scene.camera.matrix_world.translation),"lens":scene.camera.data.lens,"sensor_width":scene.camera.data.sensor_width,"sensor_height":scene.camera.data.sensor_height,"clip_start":scene.camera.data.clip_start,"clip_end":scene.camera.data.clip_end,"meshes":diagnostics}),flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"scene.blend"))
    for i in sorted({first,last}):
        scene.frame_set(i);scene.render.filepath=str(out/f"frame{i:05d}.png")
        bpy.ops.render.render(write_still=True)
    scene.frame_set(first)
    if a.require_base_texture:
        # Diagnostic only: isolate imported texture from lighting without modifying the saved blend.
        restore=[]
        try:
            for material,node,socket in texture_links:
                tree=material.node_tree
                emission=tree.nodes.new("ShaderNodeEmission");tree.links.new(socket,emission.inputs["Color"])
                for output in [n for n in tree.nodes if n.type=="OUTPUT_MATERIAL" and n.is_active_output]:
                    previous=[l.from_socket for l in output.inputs["Surface"].links]
                    restore.append((tree,emission,output,previous))
                    tree.links.new(emission.outputs["Emission"],output.inputs["Surface"])
            scene.render.filepath=str(out/"texture-emission-diagnostic.png")
            bpy.ops.render.render(write_still=True)
            # A constant emission control distinguishes texture sampling from render visibility.
            for tree,emission,output,previous in restore:
                color=emission.inputs["Color"]
                for link in list(color.links):tree.links.remove(link)
                color.default_value=(1,0,1,1)
            scene.render.filepath=str(out/"constant-emission-diagnostic.png")
            bpy.ops.render.render(write_still=True)
        finally:
            for tree,emission,output,previous in reversed(restore):
                if emission.name in tree.nodes:tree.nodes.remove(emission)
                for socket in previous:tree.links.new(socket,output.inputs["Surface"])
    light_data=[{"name":o.name,"type":o.data.type,"energy":o.data.energy,"color":list(o.data.color),"position":list(o.matrix_world.translation)} for o in imported_lights]
    if a.verify_light_contribution:
        if not imported_lights:raise RuntimeError("No imported lights to verify")
        visibility=[o.hide_render for o in imported_lights]
        try:
            for o in imported_lights:o.hide_render=True
            scene.render.filepath=str(out/"lights-off.png")
            bpy.ops.render.render(write_still=True)
        finally:
            for o,v in zip(imported_lights,visibility):o.hide_render=v
    if sha(source)!=original:raise RuntimeError("USD source modified")
    report={"schema":"fusion3d.blender_bridge.v1","blender_version":bpy.app.version_string,
            "source_sha256":original,"blend_sha256":sha(out/"scene.blend"),
            "mesh_count":len(meshes),"vertices":sum(len(o.data.vertices) for o in meshes),
            "material_count":len(bpy.data.materials),"camera_count":len(cameras),
            "first":first,"last":last,"camera_start":start,"camera_end":end,
            "preview_lighting_added":not bool(imported_lights),"original_native_light_transfer":bool(imported_lights),
            "imported_light_count":len(imported_lights),"imported_light_names":[o.name for o in imported_lights],
            "radiometric_parity_verified":False,"light_intensity_scale":a.light_intensity_scale,
            "imported_light_data":light_data,"light_off_comparison":a.verify_light_contribution,
            "texture_projection_diagnostics":diagnostics,"base_texture_count":len(set(image.name for image in texture_images)),
            "packed_base_texture_count":len(set(image.name for image in texture_images if image.packed_file)),
            "evaluated_geometry_not_native_rig":True}
    (out/"report.json").write_text(json.dumps(report,indent=2))
if __name__=="__main__":main()
