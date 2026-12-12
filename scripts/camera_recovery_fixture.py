"""Synthetic camera-tracking sequence with known 3D landmarks and native render export."""
import json
import subprocess
import sys
from pathlib import Path
import cv2
import numpy as np
from camera_recovery import track_video,apply_camera

def main():
    renderer=str(Path(sys.argv[1]).resolve())
    out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
    w,h,f=320,240,250.
    spec={"width":w,"height":h,"focalPixels":f}
    rng=np.random.default_rng(123)
    pixels=np.array([(x,y) for y in [45,95,145,195] for x in [45,100,155,210,265]],dtype=float)
    z=rng.uniform(3.,6.,len(pixels))
    world=np.column_stack(((pixels[:,0]-w/2)*z/f,-(pixels[:,1]-h/2)*z/f,z-5))
    patches=[rng.integers(20,255,(13,13),dtype=np.uint8) for p in pixels]
    path=out/"tracking.avi"
    writer=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*"MJPG"),24,(w,h))
    if not writer.isOpened():raise RuntimeError("Cannot write synthetic tracking fixture")
    try:
        for i in range(8):
            image=np.zeros((h,w),np.uint8)
            for p,patch,depth in zip(pixels,patches,z):
                x,y=np.round(p+[-f*i*.025/depth,0]).astype(int)
                image[y-6:y+7,x-6:x+7]=patch
            writer.write(cv2.cvtColor(image,cv2.COLOR_GRAY2BGR))
    finally:writer.release()
    report=track_video(path,spec,world,pixels,8,3.)
    if len(report["poses"])!=8:raise RuntimeError("Wrong pose count")
    for i,pose in enumerate(report["poses"]):
        if np.linalg.norm(np.asarray(pose["position"])-[i*.025,0,-5])>.12:
            raise RuntimeError(f"Recovered camera drift at frame {i}: {pose}")
    (out/"poses.json").write_text(json.dumps(report,indent=2))
    scene={"render":{"width":w,"height":h,"fps":24,"frames":8,"samples":4},
           "camera":{"position":[0,0,-5],"target":[0,0,0]},
           "objects":[{"type":"sphere","position":[0,0,0],"radius":.8,"material":{"albedo":[.2,.55,.75],"roughness":.4}},
                      {"type":"quad","vertices":[[-5,-.8,-5],[5,-.8,-5],[5,-.8,5],[-5,-.8,5]],"material":{"albedo":[.5,.5,.5]}}]}
    scene=apply_camera(scene,report);doc=out/"scene.json";doc.write_text(json.dumps(scene))
    frames=out/"frames"
    subprocess.run([renderer,str(doc),str(frames)],check=True,timeout=120)
    exact=out/"exact"
    subprocess.run([renderer,str(doc),str(exact),"5","5"],check=True,timeout=60)
    if (frames/"frame00005.ppm").read_bytes()!=(exact/"frame00005.ppm").read_bytes():
        raise RuntimeError("Recovered camera exact frame mismatch")
    if (frames/"frame00000.ppm").read_bytes()==(frames/"frame00007.ppm").read_bytes():
        raise RuntimeError("Recovered camera motion not visible in render")
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-framerate","24","-i",str(frames/"frame%05d.ppm"),"-c:v","libx264","-pix_fmt","yuv420p",str(out/"recovered-camera.mp4")],check=True,timeout=60)
if __name__=="__main__":main()
