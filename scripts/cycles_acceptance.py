"""Check decoded native-to-Cycles images; not a visual parity benchmark."""
import json
import sys
from pathlib import Path
from PIL import Image,ImageChops,ImageStat
root=Path(sys.argv[1])
frames=sorted(root.glob("frame*.png"))
if len(frames)!=12:raise RuntimeError("Expected 12 frames")
images=[]
for path in frames:
    with Image.open(path) as im:
        rgb=im.convert("RGB")
        if rgb.size!=(192,128):raise RuntimeError(f"Unexpected dimensions: {rgb.size}")
        if max(ImageStat.Stat(rgb).stddev)<2:raise RuntimeError("Blank or nearly constant image")
        images.append(rgb)
delta=sum(ImageStat.Stat(ImageChops.difference(images[0],images[-1])).mean)/3
if delta<.1:raise RuntimeError("Camera motion produced no visible change")
report=json.loads((root/"report.json").read_text())
report.update(actual_standalone_render=True,decoded_frames=len(images),first_last_mean_pixel_delta=delta,quality_parity_verified=False)
(root/"report.json").write_text(json.dumps(report,indent=2))
print(report)
