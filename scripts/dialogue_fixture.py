"""Original geometric mouth animation; synthetic cues, not speech recognition."""
import json
from pathlib import Path
import sys
import subprocess
from dialogue import apply_cues

def main():
    renderer=Path(sys.argv[1]).resolve()
    out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
    doc={"render":{"width":160,"height":120,"fps":24,"frames":24,"samples":8},
         "camera":{"position":[0,0,-5],"target":[0,0,0],"fov":35},
         "objects":[{"type":"sphere","name":"Head","position":[0,0,0],"radius":.9,"material":{"albedo":[.2,.45,.65],"roughness":.55}},
         {"name":"Face","type":"mesh","position":[0,-.25,-.9],
          "vertices":[[-.3,-.035,0],[.3,-.035,0],[.3,.035,0],[-.3,.035,0]],"faces":[[0,1,2],[0,2,3]],
          "material":{"albedo":[.03,.02,.025],"roughness":.8},
          "morphs":[{"name":"open","weight":0,"delta":[[0,-.16,0],[0,-.16,0],[0,.16,0],[0,.16,0]]},
                    {"name":"round","weight":0,"delta":[[.16,-.08,0],[-.16,-.08,0],[-.16,.08,0],[.16,.08,0]]}]},
         {"type":"sphere","position":[-.29,.25,-.83],"radius":.085,"material":{"albedo":[.03,.03,.03]}},
         {"type":"sphere","position":[.29,.25,-.83],"radius":.085,"material":{"albedo":[.03,.03,.03]}}]}
    cues={"mouthCues":[{"start":0,"end":.12,"value":"X"},{"start":.12,"end":.42,"value":"D"},{"start":.42,"end":.72,"value":"F"},{"start":.72,"end":1,"value":"X"}]}
    scene=out/"scene.json"
    scene.write_text(json.dumps(apply_cues(doc,"Face",cues,{"D":"open","F":"round"})))
    frames=out/"frames"
    subprocess.run([str(renderer),str(scene),str(frames)],check=True,timeout=120)
    images=[(frames/f"frame{i:05d}.ppm").read_bytes() for i in [0,6,14,22]]
    if images[0]==images[1] or images[1]==images[2] or images[0]!=images[3]:raise RuntimeError("Unexpected mouth deformation")
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-framerate","24","-i",str(frames/"frame%05d.ppm"),"-c:v","libx264","-pix_fmt","yuv420p",str(out/"mouth-motion.mp4")],check=True)
if __name__=="__main__":main()
