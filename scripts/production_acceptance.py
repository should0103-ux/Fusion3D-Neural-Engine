import json
from pathlib import Path
import sys
import wave
import shutil
import tempfile
import struct
import zlib
from production_assets import snapshot,validate_glb
from glb_fixture import animated_glb,make_glb
import subprocess
import xml.etree.ElementTree as ET
from production_audio import narration_clip,sample_boundary
from production import assemble,hash_file
from production_captions import write_captions,caption_text,milliseconds
from world_registry import publish,verify

def main():
    source,output,build=map(Path,sys.argv[1:])
    shots=json.loads(source.read_text())
    result=assemble(shots,output,build,width=160,height=128,fps=24,samples=4,workers=2)
    report=json.loads((output/"production-report.json").read_text())
    assert result.is_file() and report["total_frames"]==16
    assert report["video"]["nb_frames"]=="16"
    assert report["video_sha256"]==hash_file(result)
    assert [r["first_frame"] for r in report["shots"]]==[0,8]
    for r in report["shots"]:
        scene=output/r["scene"];assert hash_file(scene)==r["scene_sha256"]
    scene=json.loads((output/"shot-000/scene.json").read_text())
    assert abs(scene["camera"]["position"]["keys"][-1]["time"]-7/24)<1e-8
    assert abs(scene["camera"]["fov"]["keys"][-1]["time"]-7/24)<1e-8
    assert abs(scene["light"]["power"]["keys"][-1]["time"]-7/24)<1e-8
    assert scene["camera"]["autoFocus"] and len(scene["lights"])==1
    assert report["actual_model_inference_verified"] is False
    assert report["render_workers"]==2 and report["render_tasks_overlapped"]
    assert all(r["render_finished_seconds"]>=r["render_started_seconds"] for r in report["shots"])
    try:assemble(shots,output.parent/"bad-parallel",build,backend="vulkan",workers=2)
    except ValueError:pass
    else:raise AssertionError("Concurrent GPU rendering should require explicit future resource scheduler")
    assert not report["audio_included"] and not report["captions_included"]
    print("Two-shot editable production package and final video verified")
    # Short real spoken narration followed by a silent shot.
    shots[0].update(frames=36,narration="Hello.")
    shots[1].update(frames=12,caption="धन्यवाद")
    narrated=output.parent/"narrated-production"
    assemble(shots,narrated,build,width=96,height=96,fps=24,samples=2)
    r=json.loads((narrated/"production-report.json").read_text())
    assert r["audio_included"] and r["total_frames"]==48 and r["narration_sample_count"]==96000
    assert r["captions_included"] and r["caption_count"]==2
    srt=narrated/"captions.srt"
    assert hash_file(srt)==r["captions_sha256"]
    text=srt.read_text(encoding="utf-8")
    assert "00:00:00,000 --> 00:00:01,500\nHello." in text
    assert "00:00:01,500 --> 00:00:02,000\nधन्यवाद" in text
    # Explicit captions can override narration, suppress it, or be present without audio.
    assert caption_text({"caption":"","narration":"Hello"})==""
    assert caption_text({"caption":"  Two\n words "})=="Two words"
    assert milliseconds(1,24)==42
    try:caption_text({"caption":"<b>markup</b>"})
    except ValueError:pass
    else:raise AssertionError("Markup accepted")
    with wave.open(str(narrated/"narration.wav"),"rb") as audio:
        assert audio.getnframes()==96000
        assert any(audio.readframes(72000))
        assert not any(audio.readframes(24000))
    try:narration_clip("This narration cannot fit in one frame.",output.parent/"overflow.wav",sample_boundary(1,24))
    except ValueError:pass
    else:raise AssertionError("Overlong narration should be rejected")
    print("Actual local speech synthesis, timeline PCM and AAC video verified")
    # Preserve native rig and hair tracks, and package an independent OBJ + PNG shot.
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        native=source.parents[1]/"scenes/integrated-cinematic.json"
        shutil.copyfile(native,root/"rig.json")
        (root/"panel.obj").write_text("v -1 -1 0\nv -1 1 0\nv 1 1 0\nv 1 -1 0\nvt 0 0\nvt 0 1\nvt 1 1\nvt 1 0\nf 1/1 2/2 3/3\nf 1/1 3/3 4/4\n")
        def chunk(k,b):
            return struct.pack(">I",len(b))+k+b+struct.pack(">I",zlib.crc32(k+b)&0xffffffff)
        png=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",2,2,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(b"\x00\xff\x20\x20\x20\x20\xff"*2))+chunk(b"IEND",b"")
        (root/"panel.png").write_bytes(png)
        textured={"render":{"width":96,"height":96,"frames":4,"fps":24,"samples":4},"camera":{"position":[0,0,-4],"target":[0,0,0]},
                   "objects":[{"type":"mesh","name":"Panel","asset":"panel.obj","material":{"albedo":[1,1,1],"colorMap":"panel.png"}}]}
        (root/"panel.json").write_text(json.dumps(textured))
        package=output.parent/"native-production"
        assemble([{"nativeScene":"rig.json","frames":4},{"nativeScene":"panel.json","frames":4}],package,build,width=96,height=96,fps=24,samples=4,workers=2,scene_root=root)
        report=json.loads((package/"production-report.json").read_text())
        assert report["total_frames"]==8 and all(r["origin"]=="native_scene" for r in report["shots"])
        original=json.loads(native.read_text())
        exported=json.loads((package/"shot-000/scene.json").read_text())
        assert original["objects"]==exported["objects"] and original["camera"]==exported["camera"]
        assert original["render"]["shutter"]==exported["render"]["shutter"]
        assets=report["shots"][1]["native_source"]["assets"]
        assert len(assets)==2
        for asset in assets:assert hash_file(package/"shot-001"/asset["packaged"])==asset["sha256"]
        assert hash_file(root/"panel.png")==assets[1]["sha256"]
        bad=root/"bad";bad.mkdir()
        try:snapshot("../outside.json",root,bad)
        except ValueError:pass
        else:raise AssertionError("Traversal accepted")
        (root/"panel.obj").write_text("mtllib external.mtl\n")
        try:snapshot("panel.json",root,bad)
        except ValueError:pass
        else:raise AssertionError("External OBJ dependency accepted")
        # Actual embedded glTF animation clip import, packaging and rendered motion.
        gltf,blob=animated_glb()
        glb=make_glb(gltf,blob)
        (root/"moving.glb").write_bytes(glb)
        validate_glb(glb)
        model={"render":{"width":96,"height":96,"fps":24,"frames":24,"samples":4},
               "camera":{"position":[0,0,-4],"target":[0,0,0],"fov":40},
               "objects":[{"type":"mesh","name":"Moving panel","asset":"moving.glb","clip":0,"loop":False,
                           "material":{"albedo":[.2,.7,.9],"emission":[.1,.3,.4]}}]}
        (root/"moving.json").write_text(json.dumps(model))
        delivery=output.parent/"glb-production"
        assemble([{"nativeScene":"moving.json","frames":24}],delivery,build,width=96,height=96,fps=24,samples=4,scene_root=root)
        r=json.loads((delivery/"production-report.json").read_text())
        a=r["shots"][0]["native_source"]["assets"][0]
        assert hash_file(delivery/"shot-000"/a["packaged"])==hash_file(root/"moving.glb")
        scene=json.loads((delivery/"shot-000/scene.json").read_text())
        assert scene["objects"][0]["clip"]==0 and not scene["objects"][0]["loop"]
        rgb=subprocess.check_output(["ffmpeg","-v","error","-i",str(delivery/"video.mp4"),"-f","rawvideo","-pix_fmt","rgb24","-"])
        n=96*96*3
        assert len(rgb)==24*n
        assert sum(abs(a-b) for a,b in zip(rgb[:n],rgb[-n:]))/n>1,"No rendered GLB motion"
        # Read actual evaluated materials through the native Cycles XML exporter.
        material_scene=json.loads(json.dumps(model))
        material_scene["objects"][0].pop("material")
        def exported_material(doc,label):
            p=root/(label+".json");p.write_text(json.dumps(doc))
            target=root/label
            subprocess.run([str(build.resolve()/"FusionDocumentRender"),"--cycles-xml",str(p),str(target),"0","0"],check=True,timeout=120)
            return ET.parse(target/"frame00000.xml").getroot().find("shader/principled_bsdf").attrib
        def check_factor(m,key,want):
            assert abs(float(m[key])-want)<1e-5,(key,m)
        def check_rgb(m,key,want):
            assert all(abs(a-b)<1e-5 for a,b in zip(map(float,m[key].split()),want)),(key,m)
        for mode in ("animated","static"):
            doc=json.loads(json.dumps(material_scene))
            if mode=="static":
                doc["objects"][0].pop("clip")
                doc["objects"][0].pop("loop")
            m=exported_material(doc,mode+"-material")
            check_factor(m,"metallic",.35);check_factor(m,"roughness",.23)
            check_rgb(m,"base_color",[.2,.7,.9]);check_rgb(m,"emission_color",[.04,.12,.18])
            doc["objects"][0]["material"]={"metallic":0,"roughness":.8,"albedo":[.7,.1,.2],"emission":[0,0,0]}
            m=exported_material(doc,mode+"-override")
            check_factor(m,"metallic",0);check_factor(m,"roughness",.8)
            check_rgb(m,"base_color",[.7,.1,.2]);check_rgb(m,"emission_color",[0,0,0])
        print("Imported GLB static/animated PBR factors and explicit overrides verified")
        # Embed an RGB PNG and UV0 in the same animated GLB.
        uv=struct.pack("<6f",0,0,1,0,.5,1)
        gltf["bufferViews"] += [{"buffer":0,"byteOffset":len(blob),"byteLength":len(uv),"target":34962},
                                {"buffer":0,"byteOffset":len(blob)+len(uv),"byteLength":len(png)}]
        gltf["accessors"].append({"bufferView":3,"componentType":5126,"count":3,"type":"VEC2"})
        gltf["meshes"][0]["primitives"][0]["attributes"]["TEXCOORD_0"]=3
        gltf["images"]=[{"bufferView":4,"mimeType":"image/png"}]
        gltf["textures"]=[{"source":0}]
        gltf["materials"][0]["pbrMetallicRoughness"]["baseColorTexture"]={"index":0}
        textured_blob=blob+uv+png
        gltf["buffers"][0]["byteLength"]=len(textured_blob)
        (root/"embedded.glb").write_bytes(make_glb(gltf,textured_blob))
        doc=json.loads(json.dumps(material_scene))
        doc["objects"][0]["asset"]="embedded.glb"
        for mode in ("animated","static"):
            if mode=="static":doc["objects"][0].pop("clip");doc["objects"][0].pop("loop")
            label=mode+"-embedded"
            m=exported_material(doc,label)
            check_rgb(m,"base_color",[.2,.7,.9])
            xml=ET.parse(root/label/"frame00000.xml").getroot()
            tex=xml.find("shader/image_texture")
            assert tex is not None and tex.get("colorspace")=="__builtin_srgb"
            sidecar=root/label/tex.get("filename")
            pixels=subprocess.check_output(["ffmpeg","-v","error","-i",str(sidecar),"-f","rawvideo","-pix_fmt","rgb24","-"])
            assert pixels==b"\xff\x20\x20\x20\x20\xff"*2
            assert len(xml.find("state/mesh").get("UV").split())==6
        print("Embedded PNG base color and UVs verified in static and animated export")
        # Same source PNG with distinct RGB channels isolates packed-map channel selection.
        gltf["materials"][0]["pbrMetallicRoughness"]["metallicRoughnessTexture"]={"index":0}
        gltf["materials"][0]["normalTexture"]={"index":0,"scale":.65}
        (root/"packed.glb").write_bytes(make_glb(gltf,textured_blob))
        doc=json.loads(json.dumps(material_scene))
        doc["objects"][0]["asset"]="packed.glb"
        for mode in ("animated","static"):
            if mode=="static":doc["objects"][0].pop("clip");doc["objects"][0].pop("loop")
            label=mode+"-packed";m=exported_material(doc,label)
            check_factor(m,"metallic",.35);check_factor(m,"roughness",.23)
            xml=ET.parse(root/label/"frame00000.xml").getroot()
            textures={t.get("name"):t for t in xml.findall("shader/image_texture")}
            assert set(textures)=={"tex0","tex1","tex2","tex3"},textures
            for key,expected in (("tex1",bytes([32,32,32,32,32,32])*2),
                                 ("tex2",bytes([32,32,32,255,255,255])*2),
                                 ("tex3",bytes([255,32,32,32,32,255])*2)):
                t=textures[key];assert t.get("colorspace")=="data"
                raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(root/label/t.get("filename")),"-f","rawvideo","-pix_fmt","rgb24","-"])
                assert raw==expected,(key,raw)
            normal=xml.find("shader/normal_map")
            assert normal is not None and abs(float(normal.get("strength"))-.65)<1e-5
        print("Packed GLB roughness G, metallic B, normal RGB and strength verified")

        gltf["buffers"][0]["uri"]="external.bin"
        for bad_glb in (make_glb(gltf,blob),glb[:-1]):
            try:validate_glb(bad_glb)
            except ValueError:pass
            else:raise AssertionError("Invalid or external GLB accepted")
    print("Native rig/hair preservation, OBJ/PNG and embedded GLB clip production verified")
    # A pinned persistent world is reusable even in a different production invocation.
    native=source.parents[1]/"scenes/integrated-cinematic.json"
    registry=output.parent/"world-library"
    version=publish(registry,"studio-world",native)
    ref={"name":"studio-world","version":version}
    world_output=output.parent/"world-production"
    world_shots=[{"frames":4,"worldScene":ref,"characterIds":{"hero":{"body":"Motion rig","hair":"Joint-attached groom"}}},{"frames":4,"worldScene":ref,"characterIds":{"hero":{"body":"Motion rig","hair":"Joint-attached groom"}},
                 "cameraOverride":{"position":[3,2,-6],"target":[0,0,0],"fov":40}}]
    # Explicit camera override replaces the stored camera schedule without changing object data.
    folder,manifest=verify(registry,"studio-world",version)
    assemble(world_shots,world_output,build,width=96,height=96,fps=24,samples=4,workers=2,world_registry=registry)
    r=json.loads((world_output/"production-report.json").read_text())
    assert r["total_frames"]==8 and all(s["native_source"]["world"]==ref for s in r["shots"])
    a,b=[json.loads((world_output/s["scene"]).read_text()) for s in r["shots"]]
    assert a["objects"]==b["objects"] and a["camera"]!=b["camera"]
    assert r["character_identity_ledger"]["hero"]["shots"]==[0,1]
    assert set(r["character_identity_ledger"]["hero"]["members"])=={"body","hair"}
    assert r["shots"][0]["character_identities"]==r["shots"][1]["character_identities"]
    verify(registry,"studio-world",version)
    print("Persistent pinned world reused across shots with exact geometry and rig identity")
if __name__=="__main__":main()
