"""Turn a bounded AI scene plan into editable native Fusion3D geometry."""
import json
import math
import urllib.request
from urllib.parse import urlsplit

def number(v, lo, hi):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo <= v <= hi:
        raise ValueError("Number outside scene plan bounds")
    return v

def vector(v,lo=-20,hi=20):
    if not isinstance(v,list) or len(v)!=3:
        raise ValueError("Expected three components")
    return [number(x,lo,hi) for x in v]

def box_geometry():
    return [[x,y,z] for z in (-1,1) for y in (-1,1) for x in (-1,1)], [
        [0,2,3],[0,3,1],[4,5,7],[4,7,6],[0,4,6],[0,6,2],
        [1,3,7],[1,7,5],[0,1,5],[0,5,4],[2,6,7],[2,7,3]]

def cylinder_geometry():
    n=24
    vertices=[[math.cos(2*math.pi*i/n),y,math.sin(2*math.pi*i/n)] for y in (-1,1) for i in range(n)]
    vertices += [[0,-1,0],[0,1,0]]
    faces=[]
    for i in range(n):
        j=(i+1)%n
        faces += [[i,j,n+j],[i,n+j,n+i],[2*n,j,i],[2*n+1,n+i,n+j]]
    return vertices,faces

def compile_plan(plan):
    if not isinstance(plan,dict):
        raise ValueError("Expected plan object")
    objects=plan.get("objects")
    if not isinstance(objects,list) or not 1<=len(objects)<=24:
        raise ValueError("Expected 1 to 24 objects")
    camera=plan.get("camera",{})
    if not isinstance(camera,dict):
        raise ValueError("Invalid camera")
    eye=vector(camera.get("position",[0,2,-7]))
    target=vector(camera.get("target",[0,0,0]))
    direction=[b-a for a,b in zip(eye,target)]
    if math.hypot(direction[0],direction[2])<.01:
        raise ValueError("Camera must not be vertical or coincident")
    scene={"render":{"width":320,"height":240,"fps":24,"frames":24,"samples":8},
           "camera":{"position":eye,"target":target,"fov":number(camera.get("fov",45),15,100)},
           "light":{"position":[-3,5,-4],"power":[65,58,50],"radius":.8},
           "objects":[]}
    for item in objects:
        if not isinstance(item,dict):
            raise ValueError("Invalid object")
        shape=item.get("shape")
        if shape not in ("sphere","box","cylinder"):
            raise ValueError("Unsupported primitive")
        name=item.get("name",shape)
        if not isinstance(name,str) or len(name)>80:
            raise ValueError("Invalid name")
        pos=vector(item.get("position",[0,0,0]))
        size=vector(item.get("size",[1,1,1]),.05,5)
        mat={"albedo":vector(item.get("color",[.5,.5,.5]),0,1),
             "metallic":number(item.get("metallic",0),0,1),
             "roughness":number(item.get("roughness",.5),0,1)}
        ob={"name":name,"type":"sphere" if shape=="sphere" else "mesh","position":pos,"material":mat}
        if shape=="sphere":
            ob["radius"]=size[0]
        else:
            ob["vertices"],ob["faces"]=box_geometry() if shape=="box" else cylinder_geometry()
            ob["scale"]=size
        if "endPosition" in item:
            ob["position"]={"keys":[{"time":0,"value":pos,"interpolation":"smooth"},{"time":1,"value":vector(item["endPosition"])}]}
        if shape!="sphere" and "endRotation" in item:
            ob["rotation"]={"keys":[{"time":0,"value":[0,0,0]},{"time":1,"value":vector(item["endRotation"],-6.3,6.3)}]}
        scene["objects"].append(ob)
    if plan.get("floor",True) is True:
        scene["objects"].append({"type":"quad","name":"Ground","vertices":[[-20,-1,-20],[20,-1,-20],[20,-1,20],[-20,-1,20]],"material":{"albedo":[.48,.5,.54],"roughness":.8}})
    return scene

SYSTEM = """You are a scene layout planner for simple, safe, non-graphic educational or artistic 3D animation. Output a JSON object only. Use a camera object with position, target and fov, a boolean floor, and objects array of 1-24 objects. Each object has name, shape (sphere, box, cylinder), position [x,y,z], size [x,y,z] (positive half extents; sphere uses x), color (linear RGB 0-1), metallic and roughness (0-1). Optional endPosition and endRotation (radians, mesh only) animate over one second. Create original scenes, not replicas of copyrighted videos. Do not include external assets, code, commands, or unsafe content. Camera looks toward the scene from negative z by default. Keep objects visible and above the floor y=-1. Coordinate bounds -20 to 20."""

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def generate_scene(prompt, endpoint="http://127.0.0.1:8080/v1/chat/completions", model="local"):
    if not isinstance(prompt,str) or not 1<=len(prompt.strip())<=2000:
        raise ValueError("Prompt must contain 1 to 2000 characters")
    u=urlsplit(endpoint)
    if u.scheme!="http" or u.hostname!="127.0.0.1" or u.username or u.password or u.path!="/v1/chat/completions" or u.query or u.fragment:
        raise ValueError("Only a local model endpoint is allowed")
    req=urllib.request.Request(endpoint,data=json.dumps({
        "model":model,"messages":[{"role":"system","content":SYSTEM},{"role":"user","content":prompt}],
        "response_format":{"type":"json_object"},"temperature":.2,"max_tokens":3000,"stream":False
    }).encode(),headers={"Content-Type":"application/json"})
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with opener.open(req,timeout=120) as response:
        data=response.read(512*1024+1)
    if len(data)>512*1024:
        raise ValueError("Model response too large")
    reply=json.loads(data)
    try:
        plan=json.loads(reply["choices"][0]["message"]["content"])
    except (KeyError,IndexError,TypeError):
        raise ValueError("Invalid model response") from None
    return compile_plan(plan)
