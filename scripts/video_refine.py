"""Optional Wan VACE masked video refinement, preserving native source frames."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

def prepare(frame_dir,mask_dir,count):
    from PIL import Image
    if type(count) is not int or not 5<=count<=81 or (count-1)%4:
        raise ValueError("Use 5 to 81 frames, count = 4n+1")
    frames=[];masks=[]
    for i in range(count):
        with Image.open(Path(frame_dir)/f"frame{i:05d}.ppm") as im:
            frames.append(im.convert("RGB"))
        with Image.open(Path(mask_dir)/f"mask{i:05d}.png") as im:
            masks.append(im.convert("L"))
    w,h=frames[0].size
    if not 128<=w<=832 or not 128<=h<=832 or w%16 or h%16 or w*h>832*480:
        raise ValueError("Choose aligned dimensions within the 480p pixel budget")
    if any(im.size!=(w,h) for im in frames+masks):raise ValueError("Frame and mask dimensions must match")
    # Binary masks make protected pixels unambiguous.
    masks=[m.point(lambda x:255 if x>=128 else 0) for m in masks]
    if not any(m.getbbox() for m in masks):raise ValueError("No region selected for refinement")
    return frames,masks

def composite(source,generated,masks):
    from PIL import Image
    if len(source)!=len(generated) or len(source)!=len(masks):raise ValueError("Frame count mismatch")
    result=[]
    for a,b,m in zip(source,generated,masks):
        if not isinstance(b,Image.Image) or a.size!=b.size or a.size!=m.size:raise ValueError("Output dimensions mismatch")
        result.append(Image.composite(b.convert("RGB"),a,m))
    return result

def run_model(model,frames,masks,prompt,steps,seed):
    import torch
    from diffusers import AutoencoderKLWan,WanVACEPipeline,UniPCMultistepScheduler
    model=Path(model).resolve(strict=True)
    if not model.is_dir():raise ValueError("Local model directory required")
    if not torch.cuda.is_available():raise RuntimeError("CUDA required for this adapter; no CPU performance claim")
    vae=AutoencoderKLWan.from_pretrained(str(model),subfolder="vae",torch_dtype=torch.float32,local_files_only=True)
    pipe=WanVACEPipeline.from_pretrained(str(model),vae=vae,torch_dtype=torch.bfloat16,local_files_only=True,use_safetensors=True)
    pipe.scheduler=UniPCMultistepScheduler.from_config(pipe.scheduler.config,flow_shift=3.0)
    pipe.enable_model_cpu_offload()
    width,height=frames[0].size
    with torch.inference_mode():
        result=pipe(prompt=prompt,video=frames,mask=masks,height=height,width=width,num_frames=len(frames),
          num_inference_steps=steps,guidance_scale=5.0,generator=torch.Generator(device="cpu").manual_seed(seed),output_type="pil").frames[0]
    return result

def refine(frame_dir,mask_dir,model,output,prompt,count=17,fps=24,steps=25,seed=1042):
    if not isinstance(prompt,str) or not 1<=len(prompt.strip())<=1000 or not 1<=fps<=60 or not 1<=steps<=50 or not 0<=seed<2**32:
        raise ValueError("Invalid refinement settings")
    output=Path(output).resolve()
    if output.exists():raise FileExistsError("Choose new output")
    input_files=[Path(frame_dir)/f"frame{i:05d}.ppm" for i in range(count)]+[Path(mask_dir)/f"mask{i:05d}.png" for i in range(count)]
    hashes=[hashlib.sha256(p.read_bytes()).hexdigest() for p in input_files]
    frames,masks=prepare(frame_dir,mask_dir,count)
    generated=run_model(model,frames,masks,prompt,steps,seed)
    final=composite(frames,generated,masks)
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="fusion-refine-",dir=output.parent) as tmp:
        work=Path(tmp);delivery=work/"delivery";delivery.mkdir()
        for i,im in enumerate(final):im.save(delivery/f"frame{i:05d}.png")
        subprocess.run(["ffmpeg","-nostdin","-v","error","-framerate",str(fps),"-i",str(delivery/"frame%05d.png"),"-c:v","libx264","-pix_fmt","yuv420p",str(delivery/"refined.mp4")],check=True,timeout=300)
        subprocess.run(["ffmpeg","-v","error","-i",str(delivery/"refined.mp4"),"-f","null","-"],check=True,timeout=300)
        if hashes!=[hashlib.sha256(p.read_bytes()).hexdigest() for p in input_files]:raise RuntimeError("Refinement inputs changed")
        report={"backend":"Wan VACE local diffusion","seed":seed,"steps":steps,"fps":fps,"frames":count,"prompt":prompt,
          "native_source_preserved":True,"protected_pixels_exact_in_png":True,"mp4_lossy":True,
          "geometry_preserved_in_source_only":True,"source_frame_sha256":hashes[:count],"source_mask_sha256":hashes[count:]}
        (delivery/"report.json").write_text(json.dumps(report,indent=2))
        if output.exists():raise FileExistsError("Output exists")
        delivery.rename(output)
    return output/"refined.mp4"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("frames");p.add_argument("masks");p.add_argument("model");p.add_argument("output")
    p.add_argument("--prompt",required=True);p.add_argument("--count",type=int,default=17)
    p.add_argument("--fps",type=int,default=24);p.add_argument("--steps",type=int,default=25);p.add_argument("--seed",type=int,default=1042)
    a=p.parse_args();print(refine(a.frames,a.masks,a.model,a.output,a.prompt,a.count,a.fps,a.steps,a.seed))
if __name__=="__main__":main()
