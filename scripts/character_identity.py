"""Explicit cross-shot identity contract for named native character objects."""
import copy
import hashlib
import json
import re
from production_assets import relative_file

# These fields alter pose or placement rather than the underlying authored asset.
OBJECT_MOTION={"name","position","rotation","quaternion","clip","loop","animationSpeed","animationOffset"}
JOINT_MOTION={"translation","rotation","quaternion","scale"}
RIG_MOTION={"ik","layers","retarget"}

def fingerprint(obj,folder):
    if obj.get("type") not in ("mesh","sphere","hair"):raise ValueError("Unsupported identity object")
    stable=copy.deepcopy(obj)
    for key in OBJECT_MOTION:stable.pop(key,None)
    if "rig" in stable:
        rig=stable["rig"]
        for key in RIG_MOTION:rig.pop(key,None)
        for joint in rig.get("joints",[]):
            for key in JOINT_MOTION:joint.pop(key,None)
    for morph in stable.get("morphs",[]):morph.pop("weight",None)
    for owner,keys in ((stable,("asset",)),(stable.get("material",{}),("colorMap","roughnessMap","metallicMap","normalMap"))):
        for key in keys:
            if key in owner:
                p=relative_file(folder,owner[key])
                if p.stat().st_size>64*1024*1024:raise ValueError("Identity asset too large")
                owner[key]=hashlib.sha256(p.read_bytes()).hexdigest()
    payload=json.dumps(stable,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()

def valid_id(value):
    return isinstance(value,str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}",value)

def check_shot(mapping,scene,folder,ledger,shot_index):
    if not isinstance(mapping,dict) or len(mapping)>24:raise ValueError("Expected bounded identity mapping")
    used=set();pending={};checks={}
    for identity,spec in mapping.items():
        if not valid_id(identity):raise ValueError("Invalid identity name")
        group=isinstance(spec,dict)
        roles=spec if group else {"object":spec}
        if not 1<=len(roles)<=16 or any(not valid_id(role) or not isinstance(name,str) or not name for role,name in roles.items()):
            raise ValueError("Expected named character objects with stable member roles")
        hashes={}
        for role,name in sorted(roles.items()):
            if name in used:raise ValueError("Each character member must be distinct")
            used.add(name)
            matches=[o for o in scene["objects"] if o.get("name")==name]
            if len(matches)!=1:raise ValueError("Character identity requires exactly one named object: "+name)
            hashes[role]=fingerprint(matches[0],folder)
        if len(used)>64:raise ValueError("Character member budget exceeded")
        h=hashlib.sha256(json.dumps(hashes,sort_keys=True,separators=(",",":")).encode()).hexdigest() if group else hashes["object"]
        if identity in ledger and ledger[identity]["sha256"]!=h:raise ValueError("Character identity changed across shots: "+identity)
        pending[identity]=(h,hashes if group else None);checks[identity]=h
    # A rejected shot leaves the existing ledger untouched.
    for identity,(h,hashes) in pending.items():
        entry=ledger.setdefault(identity,{"sha256":h,"shots":[]})
        if hashes is not None:entry["members"]=hashes
        entry["shots"].append(shot_index)
    return checks
