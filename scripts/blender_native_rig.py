"""Restricted native weighted inline rig -> editable Blender armature, not baked mesh.
Supports unit-scale bind joints, bind quaternions and quaternion/translation tracks, explicit
normalized or native-style automatic weights; rejects unsupported deformation instead of silently dropping it.
Run in Blender with -- SCENE NATIVE_XML_DIR OUTPUT.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import bpy
from mathutils import Matrix,Vector,Quaternion
from mathutils.kdtree import KDTree

C=Matrix(((1,0,0),(0,0,-1),(0,1,0)))
def vector(v):
    if len(v)!=3 or not all(math.isfinite(x) for x in v):raise ValueError("Invalid vector")
    return Vector(v)
def quat(v):
    if len(v)!=4 or not all(math.isfinite(x) for x in v) or abs(sum(x*x for x in v)-1)>.01:raise ValueError("Invalid quaternion")
    return Quaternion(v).normalized()
def scalar(v):
    if type(v) not in (int,float) or not math.isfinite(v):raise ValueError("Invalid scalar")
    return float(v)

def sample(value,t,kind):
    convert={"vector":vector,"quaternion":quat,"scalar":scalar}[kind]
    if isinstance(value,list) or type(value) in (int,float):return convert(value)
    if set(value)!={"keys"}:raise ValueError("Unsupported track")
    keys=value["keys"]
    if not keys or any(not math.isfinite(k["time"]) or k.get("interpolation","linear") not in (("linear","smooth","step","cubic") if kind in ("vector","scalar") else ("linear","smooth","step")) for k in keys) or any(a["time"]>=b["time"] for a,b in zip(keys,keys[1:])):raise ValueError("Invalid track")
    if t<=keys[0]["time"]:return convert(keys[0]["value"])
    for a,b in zip(keys,keys[1:]):
        if t<=b["time"]:
            u=(t-a["time"])/(b["time"]-a["time"])
            mode=a.get("interpolation","linear")
            if mode=="cubic":
                dt=b["time"]-a["time"];p,q=convert(a["value"]),convert(b["value"])
                zero=0 if kind=="scalar" else [0,0,0]
                m=convert(a.get("outTangent",zero));n=convert(b.get("inTangent",zero))
                return (2*u**3-3*u**2+1)*p+(u**3-2*u**2+u)*dt*m+(-2*u**3+3*u**2)*q+(u**3-u**2)*dt*n
            if mode=="step":u=1 if u>=1 else 0
            if mode=="smooth":u=u*u*(3-2*u)
            p,q=convert(a["value"]),convert(b["value"])
            if kind=="scalar":return p+(q-p)*u
            return p.lerp(q,u) if kind=="vector" else p.slerp(q,u)
    return convert(keys[-1]["value"])

def auto_weights(vertices,joints,rest,falloff):
    # Match native automaticWeights: nearest four parent-to-joint segments.
    if type(falloff) not in (int,float) or not math.isfinite(falloff) or not 1<=falloff<=8:
        raise ValueError("Invalid automatic weight falloff")
    if len(vertices)*len(joints)>5_000_000:raise ValueError("Automatic binding work budget exceeded")
    segments=[]
    for j,m in zip(joints,rest):
        end=m.translation.copy();parent=j.get("parent",-1)
        start=end if parent<0 else rest[parent].translation.copy()
        segments.append((start,end))
    result=[]
    for vertex in vertices:
        p=C@vector(vertex);rank=[]
        for i,(a,b) in enumerate(segments):
            d=b-a;length=d.length_squared
            t=max(0.,min(1.,(p-a).dot(d)/length)) if length>1e-12 else 0.
            rank.append(((p-a-t*d).length,i))
        rank.sort();rank=rank[:4]
        nearest=max(.0001,rank[0][0])
        raw=[(nearest/max(.0001,d))**falloff for d,_ in rank];total=sum(raw)
        result.append({"joints":[i for _,i in rank],"values":[v/total for v in raw]})
    return result

def build(doc):
    if len(doc["objects"])!=1:raise ValueError("Expected one native inline rig")
    ob=doc["objects"][0]
    if ob["type"]!="mesh" or set(ob)-{"type","name","vertices","faces","material","rig","morphs"}:raise ValueError("Unsupported native object fields")
    rig=ob["rig"]
    automatic=rig.get("autoWeights") is True and "weights" not in rig
    if (automatic and not set(rig)<={"joints","autoWeights","weightFalloff"}) or (not automatic and set(rig)!={"joints","weights"}):
        raise ValueError("Only basic joints with explicit or automatic weights supported")
    joints=rig["joints"];weights=rig.get("weights");vertices=ob["vertices"];faces=ob["faces"]
    if not 1<=len(joints)<=128 or not 3<=len(vertices)<=100000 or (not automatic and len(vertices)!=len(weights)):raise ValueError("Invalid rig size")
    if any(len(f)!=3 or any(type(i) is not int or not 0<=i<len(vertices) for i in f) for f in faces):raise ValueError("Invalid triangle")
    rest=[];binds=[];bind_rots=[];names=[]
    for i,j in enumerate(joints):
        if set(j)-{"name","parent","bindTranslation","bindQuaternion","translation","quaternion"}:raise ValueError("Unsupported joint fields")
        parent=j.get("parent",-1)
        if type(parent) is not int or not -1<=parent<i:raise ValueError("Invalid joint hierarchy")
        bind=vector(j.get("bindTranslation",[0,0,0]));binds.append(bind)
        bind_rot=quat(j.get("bindQuaternion",[1,0,0,0]));bind_rots.append(bind_rot)
        local=Matrix.Translation(C@bind) @ (C@bind_rot.to_matrix()@C.transposed()).to_4x4()
        rest.append((rest[parent]@local) if parent>=0 else local)
        names.append(j.get("name",f"Joint_{i:03d}"))
    if any(not isinstance(n,str) or not n or len(n)>50 for n in names) or len(set(names))!=len(names):raise ValueError("Invalid joint names")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    mesh=bpy.data.meshes.new("Fusion weighted mesh");mesh.from_pydata([C@vector(v) for v in vertices],[],faces);mesh.update()
    obj=bpy.data.objects.new(ob.get("name","Native character"),mesh);scene.collection.objects.link(obj)
    arm=bpy.data.armatures.new("Fusion armature");arm_obj=bpy.data.objects.new("Fusion armature",arm);scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active=arm_obj;arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for i,(j,name,matrix) in enumerate(zip(joints,names,rest)):
        bone=arm.edit_bones.new(name);bone.head=matrix.translation;bone.tail=matrix.translation+matrix.to_3x3()@Vector((0,.2,0))
        bone.align_roll(matrix.to_3x3()@Vector((0,0,1)))
        parent=j.get("parent",-1)
        if parent>=0:bone.parent=arm.edit_bones[names[parent]];bone.use_connect=False
    bpy.ops.object.mode_set(mode="OBJECT")
    for i,name in enumerate(names):
        expected=rest[i];actual=arm.bones[name].matrix_local
        if max(abs(a-b) for row,other in zip(expected,actual) for a,b in zip(row,other))>1e-5:raise RuntimeError("Unexpected bone basis")
    if automatic:weights=auto_weights(vertices,joints,rest,rig.get("weightFalloff",2))
    groups=[obj.vertex_groups.new(name=n) for n in names]
    for index,w in enumerate(weights):
        ids=w["joints"];values=w["values"]
        if not 1<=len(ids)<=4 or len(ids)!=len(values) or len(set(ids))!=len(ids) or any(type(i) is not int or not 0<=i<len(joints) for i in ids) or any(not math.isfinite(v) or v<0 for v in values) or abs(sum(values)-1)>1e-5:raise ValueError("Invalid skin weights")
        for i,v in zip(ids,values):groups[i].add([index],v,"REPLACE")
    morphs=ob.get("morphs",[])
    if not isinstance(morphs,list) or len(morphs)>32 or len(morphs)*len(vertices)>2_000_000:raise ValueError("Morph budget exceeded")
    shape_tracks=[]
    if morphs:
        basis=obj.shape_key_add(name="Basis",from_mix=False)
        for i,morph in enumerate(morphs):
            if set(morph)-{"name","delta","weight"} or len(morph["delta"])!=len(vertices):raise ValueError("Invalid morph")
            name=morph.get("name",f"Morph_{i:03d}")
            if not isinstance(name,str) or not name or len(name)>50 or name in mesh.shape_keys.key_blocks:raise ValueError("Invalid morph name")
            key=obj.shape_key_add(name=name,from_mix=False);key.relative_key=basis
            key.slider_min=-10;key.slider_max=10
            for v,delta in enumerate(morph["delta"]):key.data[v].co=basis.data[v].co+C@vector(delta)
            shape_tracks.append((key,morph["weight"]))
    mod=obj.modifiers.new("Editable native skin","ARMATURE");mod.object=arm_obj;mod.use_deform_preserve_volume=False
    material=ob.get("material",{})
    if set(material)-{"albedo","roughness","metallic"}:raise ValueError("Unsupported material")
    m=bpy.data.materials.new("Native PBR");m.use_nodes=True;bs=m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(*material.get("albedo",[.5,.5,.5]),1)
    bs.inputs["Roughness"].default_value=material.get("roughness",.5);bs.inputs["Metallic"].default_value=material.get("metallic",0)
    obj.data.materials.append(m)
    fps=doc["render"]["fps"];count=doc["render"]["frames"]
    if type(fps) is not int or not 1<=fps<=60 or type(count) is not int or not 2<=count<=120:raise ValueError("Invalid timeline")
    scene.render.fps=fps;scene.frame_start=1;scene.frame_end=count
    speed=doc["render"].get("motionSpeed",1)
    if type(speed) not in (int,float) or not math.isfinite(speed) or not 0<=speed<=10:raise ValueError("Invalid motion speed")
    for i in range(count):
        frame=i+1;t=i/fps*speed
        for key,track in shape_tracks:
            value=sample(track,t,"scalar")
            if not -10<=value<=10:raise ValueError("Morph weight exceeds Blender range")
            key.value=value;key.keyframe_insert(data_path="value",frame=frame)
        for j,name,bind,bind_rot in zip(joints,names,binds,bind_rots):
            bone=arm_obj.pose.bones[name];bone.rotation_mode="QUATERNION"
            bone.location=C@(bind_rot.inverted()@(sample(j.get("translation",list(bind)),t,"vector")-bind))
            rot=(bind_rot.inverted()@sample(j.get("quaternion",list(bind_rot)),t,"quaternion")).to_matrix()
            bone.rotation_quaternion=(C@rot@C.transposed()).to_quaternion()
            bone.keyframe_insert(data_path="location",frame=frame)
            bone.keyframe_insert(data_path="rotation_quaternion",frame=frame)
    return scene,obj,arm_obj,count

def check(scene,obj,count,xml_folder):
    errors=[];motions=[]
    for i in range(count):
        scene.frame_set(i+1);graph=bpy.context.evaluated_depsgraph_get()
        evaluated=obj.evaluated_get(graph);mesh=evaluated.to_mesh()
        try:actual=[C.transposed()@(evaluated.matrix_world@v.co) for v in mesh.vertices]
        finally:evaluated.to_mesh_clear()
        xml=ET.parse(xml_folder/f"frame{i:05d}.xml").getroot()
        nodes=xml.findall("state/mesh")
        if len(nodes)!=1:raise ValueError("Expected one native mesh group")
        numbers=list(map(float,nodes[0].get("P").split()))
        expected=[Vector(numbers[k:k+3]) for k in range(0,len(numbers),3)]
        # Native XML expands triangles, while Blender retains indexed vertices.
        def nearest_error(a,b):
            tree=KDTree(len(b))
            for idx,p in enumerate(b):tree.insert(p,idx)
            tree.balance()
            return max(tree.find(p)[2] for p in a)
        error=max(nearest_error(expected,actual),nearest_error(actual,expected))
        if error>2e-4:raise RuntimeError(f"Native/Blender skin mismatch at frame {i}: {error}")
        errors.append(error);motions.append([list(p) for p in actual])
    if max((Vector(a)-Vector(b)).length for a,b in zip(motions[0],motions[-1]))<.01:raise RuntimeError("No native rig movement")
    return errors

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("scene");p.add_argument("xml");p.add_argument("output");a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    source=Path(a.scene).resolve(strict=True);xml=Path(a.xml).resolve(strict=True);out=Path(a.output).resolve()
    if out.exists():raise FileExistsError("Choose new output folder")
    raw=source.read_bytes();scene,obj,arm,count=build(json.loads(raw));errors=check(scene,obj,count,xml)
    scene.frame_set(1);out.mkdir(parents=True);bpy.ops.wm.save_as_mainfile(filepath=str(out/"native-rig.blend"))
    if source.read_bytes()!=raw:raise RuntimeError("Source modified")
    (out/"report.json").write_text(json.dumps({"schema":"fusion3d.native_rig_blender.v1","source_sha256":hashlib.sha256(raw).hexdigest(),"bone_count":len(arm.data.bones),"vertex_count":len(obj.data.vertices),"frame_count":count,"max_vertex_error":max(errors),"frame_errors":errors,"editable_armature":True,"editable_morph_count":len(obj.data.shape_keys.key_blocks)-1 if obj.data.shape_keys else 0,"automatic_weights":json.loads(raw)["objects"][0]["rig"].get("autoWeights",False),"sampled_frame_keys":True,"full_rig_transfer":False},indent=2))
if __name__=="__main__":main()
