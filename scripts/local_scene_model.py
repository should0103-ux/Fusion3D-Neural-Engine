"""Actual local pretrained text model to bounded editable Fusion3D scene plans."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"editor"))
from ai_scene import compile_plan

MODEL="Qwen/Qwen2.5-0.5B-Instruct"
REVISION="2b01de6d1108f9b2b5e46a726aa678a359b6c03b"
INSTRUCTION="""Output only a JSON object with an objects array. Each object has shape sphere, box, or cylinder, name, position [x,y,z], size [x,y,z] (positive), color [r,g,b] in 0..1. Camera optional position, target, fov. floor optional boolean. Optional endPosition animates an object. Use 1 to 6 objects. Example: {"objects":[{"shape":"sphere","name":"Blue orb","position":[0,0,0],"size":[0.5,0.5,0.5],"color":[0,0,1]}],"floor":true} . Make an original safe non-graphic educational or artistic scene, not a replica. No code or external assets."""

def parse_response(text):
    text=text.strip()
    if text.startswith("```json") and text.endswith("```"):text=text[7:-3].strip()
    plan=json.loads(text)
    if not isinstance(plan,dict) or not isinstance(plan.get("objects"),list) or not 1<=len(plan["objects"])<=6:raise ValueError("Invalid bounded plan")
    scene=compile_plan(plan)
    return plan,scene

class LocalPlanner:
    """Load pinned model once and retain distinct raw responses for each shot."""
    def __init__(self):
        import torch
        from transformers import AutoTokenizer,AutoModelForCausalLM
        self.torch=torch
        torch.set_num_threads(min(4,torch.get_num_threads()))
        self.tokenizer=AutoTokenizer.from_pretrained(MODEL,revision=REVISION,trust_remote_code=False)
        self.model=AutoModelForCausalLM.from_pretrained(MODEL,revision=REVISION,trust_remote_code=False,torch_dtype=torch.float32,use_safetensors=True).eval()
    def infer(self,prompt,output):
        if not isinstance(prompt,str) or not 1<=len(prompt.strip())<=1000:raise ValueError("Invalid prompt")
        output=Path(output)
        if output.exists():raise FileExistsError("Choose new output folder")
        torch=self.torch;tokenizer=self.tokenizer;model=self.model
        messages=[{"role":"system","content":INSTRUCTION},{"role":"user","content":prompt}]
        tokens=tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,return_tensors="pt")
        start=time.monotonic()
        with torch.inference_mode():
            result=model.generate(tokens,attention_mask=torch.ones_like(tokens),max_new_tokens=640,do_sample=False,pad_token_id=tokenizer.eos_token_id)
        elapsed=time.monotonic()-start
        generated=result[0,tokens.shape[-1]:]
        text=tokenizer.decode(generated,skip_special_tokens=True)
        output.mkdir(parents=True)
        (output/"raw-response.txt").write_text(text,encoding="utf-8")
        plan,scene=parse_response(text)
        (output/"plan.json").write_text(json.dumps(plan,indent=2,allow_nan=False))
        (output/"scene.json").write_text(json.dumps(scene,indent=2,allow_nan=False))
        report={"model":MODEL,"revision":REVISION,"prompt":prompt,"generated_tokens":int(generated.numel()),"seconds":elapsed,"response_sha256":hashlib.sha256(text.encode()).hexdigest(),"fallback_used":False,"scene_sha256":hashlib.sha256((output/"scene.json").read_bytes()).hexdigest()}
        (output/"report.json").write_text(json.dumps(report,indent=2))
        return scene


def infer(prompt,output):
    return LocalPlanner().infer(prompt,output)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("prompt");p.add_argument("output");a=p.parse_args()
    infer(a.prompt,a.output)
