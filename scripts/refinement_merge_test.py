"""Synthetic edited frames, real lossless segment insertion and tamper rejection."""
import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image,ImageChops
from refinement_merge import digest,merge
class MergeTest(unittest.TestCase):
    def test_merge(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);full=root/"native";pack=root/"pack";edited=root/"edited"
            for p in (full,pack/"frames",pack/"masks",edited):p.mkdir(parents=True)
            for i in range(9):Image.new("RGB",(128,128),(i,30,60)).save(full/f"frame{i:05d}.ppm")
            records=[]
            for i in range(5):
                f=pack/"frames"/f"frame{i:05d}.ppm";f.write_bytes((full/f"frame{i+2:05d}.ppm").read_bytes())
                mask=Image.new("L",(128,128),0);mask.paste(255,(32,32,96,96));m=pack/"masks"/f"mask{i:05d}.png";mask.save(m)
                Image.new("RGB",(128,128),(200,100,10)).save(edited/f"frame{i:05d}.png")
                records.append({"local_frame":i,"source_frame":i+2,"frame_sha256":digest(f),"mask_sha256":digest(m),"selected_pixels":4096})
            (pack/"manifest.json").write_text(json.dumps({"schema":"fusion3d.selected_refinement.v1","source_sha256":"fixture","selected_object":"Subject","first_source_frame":2,"count":5,"fps":24,"width":128,"height":128,"frames":records}))
            out=merge(pack,edited,full,root/"result",encode=False)
            for i in range(9):
                with Image.open(out/f"frame{i:05d}.png") as im:
                    self.assertEqual(im.getpixel((0,0)),(i,30,60))
                    self.assertEqual(im.getpixel((64,64)),(200,100,10) if 2<=i<=6 else (i,30,60))
            self.assertFalse(json.loads((out/"merge-report.json").read_text())["actual_diffusion_execution_verified"])
            Image.new("L",(128,128),255).save(pack/"masks"/"mask00000.png")
            with self.assertRaises(ValueError):merge(pack,edited,full,root/"rejected",encode=False)
            self.assertFalse((root/"rejected").exists())
if __name__=="__main__":unittest.main()
