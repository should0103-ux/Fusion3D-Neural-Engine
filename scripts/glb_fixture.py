"""Original minimal animated GLB fixture, no downloaded assets."""
import json
import struct

def make_glb(doc,data):
    raw=json.dumps(doc,separators=(",",":")).encode()
    raw+=b" "*(-len(raw)%4)
    data+=b"\x00"*(-len(data)%4)
    chunks=struct.pack("<II",len(raw),0x4e4f534a)+raw+struct.pack("<II",len(data),0x004e4942)+data
    return struct.pack("<4sII",b"glTF",2,12+len(chunks))+chunks

def animated_glb():
    # Triangle geometry and linear node translation over one second.
    data=struct.pack("<9f",-.55,-.45,0,.55,-.45,0,0,.6,0)+struct.pack("<2f",0,1)+struct.pack("<6f",-.8,0,0,.8,0,0)
    doc={"asset":{"version":"2.0"},"scene":0,"scenes":[{"nodes":[0]}],
         "nodes":[{"name":"MovingPanel","mesh":0}],
         "meshes":[{"primitives":[{"attributes":{"POSITION":0},"material":0}]}],
         "materials":[{"pbrMetallicRoughness":{"baseColorFactor":[.2,.7,.9,1],"metallicFactor":.35,"roughnessFactor":.23},"emissiveFactor":[.04,.12,.18]}],
         "buffers":[{"byteLength":len(data)}],
         "bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":36,"byteLength":8},{"buffer":0,"byteOffset":44,"byteLength":24}],
         "accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-.55,-.45,0],"max":[.55,.6,0]},
                      {"bufferView":1,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[1]},
                      {"bufferView":2,"componentType":5126,"count":2,"type":"VEC3"}],
         "animations":[{"name":"Slide","samplers":[{"input":1,"output":2,"interpolation":"LINEAR"}],"channels":[{"sampler":0,"target":{"node":0,"path":"translation"}}]}]}
    return doc,data
