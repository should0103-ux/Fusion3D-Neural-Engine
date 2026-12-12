"""Loopback-only Fusion3D render bridge. No remote uploads or shell execution."""
import argparse
import json
import math
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from ai_scene import generate_scene

MAX_BODY = 2 * 1024 * 1024
MAX_WORK = 100_000_000
EDITOR = Path(__file__).resolve().parent
STATIC = {"/": ("index.html", "text/html; charset=utf-8"),
          "/editor.mjs": ("editor.mjs", "text/javascript; charset=utf-8"),
          "/scene.mjs": ("scene.mjs", "text/javascript; charset=utf-8")}
BUSY = threading.Lock()

def validate_scene(doc):
    if not isinstance(doc, dict) or not isinstance(doc.get("camera"), dict):
        raise ValueError("Expected scene document")
    r = doc.get("render")
    if not isinstance(r, dict):
        raise ValueError("Missing render settings")
    for key, lo, hi in (("width", 16, 1280), ("height", 16, 720),
                        ("fps", 1, 60), ("frames", 1, 240), ("samples", 1, 64)):
        v = r.get(key)
        if type(v) is not int or not lo <= v <= hi:
            raise ValueError("Bridge render limit: " + key)
    if r["width"] % 2 or r["height"] % 2:
        raise ValueError("Video dimensions must be even")
    if math.prod(r[k] for k in ("width", "height", "frames", "samples")) > MAX_WORK:
        raise ValueError("Preview exceeds local render budget")
    objects = doc.get("objects")
    if not isinstance(objects, list) or len(objects) > 64:
        raise ValueError("Maximum 64 objects")
    lights = doc.get("lights", [])
    if not isinstance(lights, list) or len(lights) > 8:
        raise ValueError("Maximum 8 additional lights")
    triangles = 0
    for obj in objects:
        if not isinstance(obj, dict) or obj.get("type") not in ("sphere", "quad", "mesh", "hair"):
            raise ValueError("Unknown object type")
        if "asset" in obj or "clip" in obj:
            raise ValueError("Bridge accepts inline geometry only; use native CLI for file assets")
        mat = obj.get("material", {})
        if not isinstance(mat, dict) or any(k in mat for k in ("colorMap", "normalMap", "roughnessMap", "metallicMap")):
            raise ValueError("External texture files require native CLI")
        if obj["type"] == "hair":
            strands, sides = obj.get("strands"), obj.get("sides", 5)
            if not isinstance(strands, list) or not 1 <= len(strands) <= 2000 or type(sides) is not int or not 3 <= sides <= 12:
                raise ValueError("Invalid hair guides")
            for strand in strands:
                if not isinstance(strand, list) or not 2 <= len(strand) <= 128:
                    raise ValueError("Invalid hair strand")
                for point in strand:
                    if not isinstance(point, list) or len(point) != 3 or any(type(v) not in (int, float) or not math.isfinite(v) or abs(v) > 1000 for v in point):
                        raise ValueError("Invalid hair point")
                triangles += 2 * sides * (len(strand) - 1)
        if obj["type"] == "mesh":
            v, f = obj.get("vertices"), obj.get("faces")
            if not isinstance(v, list) or not isinstance(f, list) or len(v) > 20000:
                raise ValueError("Invalid inline mesh")
            if len(f)>20000 or any(not isinstance(face,list) or len(face)!=3 or any(type(i) is not int or not 0<=i<len(v) for i in face) for face in f):
                raise ValueError("Invalid preview triangle indices")
            def vec3(p):
                return isinstance(p,list) and len(p)==3 and all(type(x) in (int,float) and math.isfinite(x) and abs(x)<=1000 for x in p)
            if not v or not all(vec3(p) for p in v):raise ValueError("Invalid inline vertices")
            morphs=obj.get("morphs",[])
            if not isinstance(morphs,list) or len(morphs)>32 or len(v)*len(morphs)*r["frames"]>5_000_000:
                raise ValueError("Morph evaluation exceeds preview budget")
            for morph in morphs:
                if not isinstance(morph,dict) or not isinstance(morph.get("delta"),list) or len(morph["delta"])!=len(v) or not all(vec3(p) for p in morph["delta"]):
                    raise ValueError("Invalid preview morph")
            rig=obj.get("rig")
            if rig is not None:
                if not isinstance(rig,dict) or not isinstance(rig.get("joints"),list) or not 1<=len(rig["joints"])<=128:
                    raise ValueError("Invalid preview skeleton")
                if len(v)*len(rig["joints"])*r["frames"]>20_000_000:
                    raise ValueError("Rig evaluation exceeds preview budget")
                for i,joint in enumerate(rig["joints"]):
                    if not isinstance(joint,dict) or type(joint.get("parent",-1)) is not int or not -1<=joint.get("parent",-1)<i:
                        raise ValueError("Invalid preview joint hierarchy")
                if "weights" in rig:
                    weights=rig["weights"]
                    if not isinstance(weights,list) or len(weights)!=len(v):raise ValueError("Invalid preview skin weights")
                    for w in weights:
                        if not isinstance(w,dict):raise ValueError("Invalid preview skin weights")
                        ids,values=w.get("joints"),w.get("values")
                        if not isinstance(ids,list) or not isinstance(values,list) or not 1<=len(ids)==len(values)<=4 or any(type(j) is not int or not 0<=j<len(rig["joints"]) for j in ids) or any(type(x) not in (int,float) or not math.isfinite(x) or x<0 for x in values) or sum(values)<=0:
                            raise ValueError("Invalid preview skin weights")
                elif rig.get("autoWeights") is not True:raise ValueError("Expected explicit or automatic skin weights")
            count = len(f)
            modifiers = obj.get("modifiers", [])
            if not isinstance(modifiers,list) or len(modifiers)>8:
                raise ValueError("Invalid modifiers")
            for modifier in modifiers:
                if not isinstance(modifier,dict) or modifier.get("type") not in ("cleanup","smooth","subdivide"):
                    raise ValueError("Unknown mesh modifier")
                if modifier["type"] == "subdivide":
                    levels=modifier.get("levels",1)
                    if type(levels) is not int or not 1<=levels<=3:
                        raise ValueError("Invalid subdivision")
                    count *= 4**levels
                if count>20000:
                    raise ValueError("Modified mesh exceeds preview budget")
            triangles += count
        if triangles > 20000:
            raise ValueError("Maximum 20,000 preview triangles")
    return r

def render_mp4(doc, renderer, ffmpeg="ffmpeg"):
    r = validate_scene(doc)
    with tempfile.TemporaryDirectory(prefix="fusion3d-") as tmp:
        root = Path(tmp)
        scene = root / "scene.json"
        scene.write_text(json.dumps(doc, allow_nan=False), encoding="utf-8")
        frames = root / "frames"
        subprocess.run([str(renderer), str(scene), str(frames)], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=120)
        out = root / "video.mp4"
        subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin",
                        "-framerate", str(r["fps"]), "-i", str(frames / "frame%05d.ppm"),
                        "-frames:v", str(r["frames"]), "-c:v", "libx264", "-pix_fmt",
                        "yuv420p", "-movflags", "+faststart", str(out)], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=60)
        if out.stat().st_size > 32 * 1024 * 1024:
            raise ValueError("Preview video exceeds size limit")
        return out.read_bytes()

class Handler(BaseHTTPRequestHandler):
    def send_data(self, code, data, mime):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; media-src 'self' blob:; img-src 'self' blob: data:; connect-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def error(self, code, message):
        self.send_data(code, json.dumps({"error": message}).encode(), "application/json")

    def valid_host(self):
        return self.headers.get("Host") == self.server.expected_host

    def do_GET(self):
        if not self.valid_host():
            return self.error(403, "Invalid host")
        path = urlsplit(self.path).path
        if path == "/api/session":
            return self.send_data(200, json.dumps({"token": self.server.token}).encode(), "application/json")
        if path not in STATIC:
            return self.error(404, "Not found")
        file, mime = STATIC[path]
        self.send_data(200, (EDITOR / file).read_bytes(), mime)

    def do_POST(self):
        if not self.valid_host() or self.headers.get("Origin") != "http://" + self.server.expected_host or not secrets.compare_digest(self.headers.get("X-Fusion-Token", ""), self.server.token):
            return self.error(403, "Only the local editor may render")
        if self.path not in ("/api/render", "/api/generate"):
            return self.error(404, "Not found")
        if self.headers.get_content_type() != "application/json":
            return self.error(415, "Expected JSON")
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= MAX_BODY:
                return self.error(413, "Scene exceeds size limit")
            doc = json.loads(self.rfile.read(n))
            if self.path == "/api/render":
                validate_scene(doc)
            elif not isinstance(doc, dict) or not isinstance(doc.get("prompt"), str):
                raise ValueError("Expected prompt")
        except (ValueError, TypeError, RecursionError):
            return self.error(400, "Invalid scene or preview limits exceeded")
        if not BUSY.acquire(blocking=False):
            return self.error(429, "Another render is active")
        try:
            if self.path == "/api/generate":
                if not self.server.model_endpoint:
                    return self.error(503, "Local AI model is not configured")
                generated = generate_scene(doc["prompt"], self.server.model_endpoint, self.server.model_name)
                validate_scene(generated)
                return self.send_data(200, json.dumps(generated, allow_nan=False).encode(), "application/json")
            video = render_mp4(doc, self.server.renderer)
            self.send_data(200, video, "video/mp4")
        except subprocess.TimeoutExpired:
            self.error(504, "Render exceeded time limit; reduce samples or frames")
        except (ValueError, OSError, subprocess.CalledProcessError):
            self.error(422, "Generation or rendering failed; verify local model and scene settings")
        finally:
            BUSY.release()

def make_server(renderer, port=8000, model_endpoint=None, model_name="local"):
    renderer = Path(renderer).resolve(strict=True)
    if not renderer.is_file() or not os.access(renderer, os.X_OK):
        raise ValueError("Native renderer is not executable")
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.renderer = renderer
    server.model_endpoint = model_endpoint
    server.model_name = model_name
    server.expected_host = f"127.0.0.1:{server.server_port}"
    server.token = secrets.token_urlsafe(32)
    return server

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--renderer", default="build/FusionDocumentRender")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--model-endpoint", default=None)
    p.add_argument("--model-name", default="local")
    args = p.parse_args()
    with make_server(args.renderer, args.port, args.model_endpoint, args.model_name) as server:
        print("Fusion3D editor: http://" + server.expected_host, flush=True)
        server.serve_forever()
