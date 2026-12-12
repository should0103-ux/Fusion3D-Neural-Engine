"""Run actual pretrained image depth inference and export native editable video."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import time
from neural_depth import MODEL,REVISION,read_image,load_model,infer,export_surface
from fusion_render import export_project,ROOT

def image_to_video(image,output,build=ROOT/"build",backend="cpu",device="cpu",model=MODEL,local=False,quality="quick"):
    image=Path(image).resolve(strict=True)
    output=Path(output).resolve()
    if output.exists():raise FileExistsError("Choose a new output directory")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="fusion-image-video-",dir=output.parent) as tmp:
        project=Path(tmp)/"delivery";project.mkdir()
        source=read_image(image)
        start=time.monotonic()
        processor,network=load_model(model,device,local)
        prediction=infer(source,processor,network)
        export_surface(source,prediction,project/"scene",provenance={
            "model":model,"revision":REVISION if model==MODEL else None,"device":device,
            "input_sha256":hashlib.sha256(image.read_bytes()).hexdigest(),
            "load_and_inference_seconds":round(time.monotonic()-start,3)})
        export_project(project/"scene"/"scene.json",project/"render",build,backend,quality)
        # The render report's original path was temporary; make it portable.
        report=project/"render"/"report.json"
        metadata=json.loads(report.read_text())
        metadata["source_scene"]="../scene/scene.json"
        report.write_text(json.dumps(metadata,indent=2))
        if output.exists():raise FileExistsError("Output already exists")
        project.rename(output)
    return output/"render"/"video.mp4"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("image");p.add_argument("output");p.add_argument("--build",default=str(ROOT/"build"))
    p.add_argument("--backend",choices=("cpu","vulkan"),default="cpu")
    p.add_argument("--device",choices=("cpu","cuda"),default="cpu")
    p.add_argument("--quality",choices=("source","quick"),default="quick")
    p.add_argument("--model",default=MODEL);p.add_argument("--local-only",action="store_true")
    a=p.parse_args()
    print(image_to_video(a.image,a.output,a.build,a.backend,a.device,a.model,a.local_only,a.quality))
if __name__=="__main__":main()
