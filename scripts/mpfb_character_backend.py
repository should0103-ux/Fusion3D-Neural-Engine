"""Optional installed MPFB backend for original clothed adult characters.
Uses the external GPL MPFB extension and separately installed CC0 system assets.
Only saves a complete dressed character; no intermediate mesh exports.
Run Blender with MPFB enabled: blender -b --python-exit-code 1 --python this_script -- OUTPUT
"""
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import sys
import bpy
from mathutils import Vector

def service(module,name):
    packages=[k for k in tuple(sys.modules) if k.endswith(".mpfb.services."+module) or k=="mpfb.services."+module]
    if len(packages)!=1:raise RuntimeError("Enable exactly one compatible MPFB extension before running")
    return getattr(importlib.import_module(packages[0]),name)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output")
    parser.add_argument("--outfit",choices=["casual","formal"],default="casual")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    out=Path(args.output).resolve()
    if out.exists():raise FileExistsError("Choose a new output directory")
    if bpy.context.scene.objects:raise ValueError("Start from an empty Blender scene with MPFB enabled")
    human=service("humanservice","HumanService")
    assets=service("assetservice","AssetService")
    targets=service("targetservice","TargetService")
    required=[("skin","skins","middleage_asian_female.mhmat"),
              ("clothes","clothes","female_casualsuit01.mhclo" if args.outfit=="casual" else "female_elegantsuit01.mhclo"),
              ("hair","hair","bob01.mhclo"),("eyes","eyes","low-poly.mhclo"),
              ("brows","eyebrows","eyebrow001.mhclo"),("lashes","eyelashes","eyelashes01.mhclo")]
    files={}
    for role,category,filename in required:
        path=assets.find_asset_absolute_path(filename,asset_subdir=category)
        if not path:raise RuntimeError("Required installed system asset missing: "+role)
        files[role]=Path(path).resolve(strict=True)
    settings=targets.get_default_macro_info_dict()
    settings["age"]=.5;settings["gender"]=0.
    settings["race"]={"asian":1.,"african":0.,"caucasian":0.}
    character=human.create_human(macro_detail_dict=settings)
    character.name="Fusion original adult character"
    rig=human.add_builtin_rig(character,"game_engine")
    if rig is None or len(rig.data.bones)<15:raise RuntimeError("Missing editable character rig")
    human.set_character_skin(str(files["skin"]),character,skin_type="GAMEENGINE")
    loaded={}
    for role,kind in (("clothes","Clothes"),("hair","Hair"),("eyes","Eyes"),("brows","Eyebrows"),("lashes","Eyelashes")):
        previous=set(bpy.context.scene.objects)
        human.add_mhclo_asset(str(files[role]),character,asset_type=kind,material_type="GAMEENGINE")
        added=[o for o in bpy.context.scene.objects if o not in previous and o.type=="MESH"]
        if not added:raise RuntimeError("Required character asset missing: "+role)
        loaded[role]=[o.name for o in added]
    for role in ("clothes","hair","eyes"):
        if not any(bpy.data.objects[name].data.materials for name in loaded[role]):raise RuntimeError("Missing character material "+role)
    if not any(m.type=="ARMATURE" for name in loaded["clothes"] for m in bpy.data.objects[name].modifiers):
        raise RuntimeError("Clothing is not rigged")
    if len(character.data.vertices)<1000 or not character.data.materials:raise RuntimeError("Incomplete character")
    scene=bpy.context.scene
    scene.render.fps=24;scene.frame_start=1;scene.frame_end=24
    candidates=[b for b in rig.pose.bones if "head" in b.name.lower()]
    if not candidates:raise RuntimeError("Expected named head control")
    bone=candidates[0];bone.rotation_mode="XYZ"
    for frame,angle in ((1,0),(12,.12),(24,0)):
        bone.rotation_euler.z=angle;bone.keyframe_insert(data_path="rotation_euler",frame=frame)
    scene.frame_set(1)
    graph=bpy.context.evaluated_depsgraph_get()
    vertices=[o.evaluated_get(graph).matrix_world@Vector(v) for o in scene.objects if o.type=="MESH" for v in o.evaluated_get(graph).bound_box]
    lo=Vector(tuple(min(v[i] for v in vertices) for i in range(3)));hi=Vector(tuple(max(v[i] for v in vertices) for i in range(3)))
    center=(lo+hi)/2;height=hi.z-lo.z
    if not .2<height<4:raise RuntimeError("Unexpected character scale")
    data=bpy.data.cameras.new("Character camera");cam=bpy.data.objects.new("Character camera",data);scene.collection.objects.link(cam)
    cam.location=center+Vector((.1,-3.1,.25))*height;cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler();data.lens=45
    scene.camera=cam
    for name,offset,energy in (("Key",(-1,-2,2),350),("Fill",(1,-1,1),160),("Rim",(0,1,1),220)):
        light=bpy.data.lights.new(name,"AREA");obj=bpy.data.objects.new(name,light);scene.collection.objects.link(obj)
        obj.location=center+Vector(offset)*height;obj.rotation_euler=(center-obj.location).to_track_quat("-Z","Y").to_euler();light.energy=energy*height*height;light.size=height
    scene.world=bpy.data.worlds.new("Studio");scene.world.use_nodes=True
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value=.3
    scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=16
    scene.render.resolution_x=192;scene.render.resolution_y=256;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    # Fail before saving anything unless all mandatory clothing and rig checks succeeded.
    out.mkdir(parents=True);bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"character.blend"))
    for frame in (1,12,24):
        scene.frame_set(frame);scene.render.filepath=str(out/f"frame{frame:05d}.png");bpy.ops.render.render(write_still=True)
    report={"schema":"fusion3d.mpfb_character.v1","backend":"external MPFB","parametric_creation":True,"adult_clothed":True,"outfit":args.outfit,
      "base_vertices":len(character.data.vertices),"bones":len(rig.data.bones),"components":loaded,
      "asset_definition_hashes":{k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in files.items()},
      "packed_images":sum(bool(i.packed_file) for i in bpy.data.images),"realism_reviewed":False}
    (out/"report.json").write_text(json.dumps(report,indent=2))
if __name__=="__main__":main()
