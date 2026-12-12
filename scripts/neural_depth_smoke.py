"""Actual pretrained model invocation; no mocks or fabricated weights."""
from pathlib import Path
import sys
import numpy as np
import cv2
from neural_depth import MODEL,REVISION,load_model,infer,export_surface
def main():
    root=Path(sys.argv[1]);root.mkdir(parents=True,exist_ok=False)
    # Original synthetic still with a foreground object and background geometry.
    image=np.full((224,320,3),[180,190,200],np.uint8)
    cv2.rectangle(image,(0,145),(319,223),(90,110,125),-1)
    for x in range(0,321,32):cv2.line(image,(160,145),(x,223),(120,135,145),1)
    cv2.rectangle(image,(120,66),(200,180),(30,90,210),-1)
    cv2.ellipse(image,(160,66),(40,12),0,0,360,(70,140,245),-1)
    cv2.imwrite(str(root/"input.png"),image)
    processor,model=load_model()
    depth=infer(image,processor,model)
    flipped=infer(np.ascontiguousarray(image[:,::-1]),processor,model)
    if depth.shape!=image.shape[:2] or not np.isfinite(depth).all() or np.std(depth)<1e-5:
        raise RuntimeError("Neural prediction invalid")
    if np.allclose(depth,flipped,rtol=1e-5,atol=1e-5):raise RuntimeError("Model output did not respond to altered input")
    report=export_surface(image,depth,root/"project",provenance={"model":MODEL,"revision":REVISION,"device":"cpu","actual_pretrained_execution":True})
    if report["triangles"]<100:raise RuntimeError("Insufficient mesh output")
    print(report)
if __name__=="__main__":main()
