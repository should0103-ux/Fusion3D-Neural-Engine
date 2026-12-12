import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from neural_asset import generate,mesh_bounds

class NeuralAssetTest(unittest.TestCase):
    def test_adapter_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);checkout=p/"checkout";checkout.mkdir();(checkout/"run.py").touch()
            model=p/"model";model.mkdir();(model/"config.yaml").touch();(model/"model.ckpt").touch()
            image=p/"input.png";image.touch()
            def fake(cmd,**kwargs):
                self.assertIn("--bake-texture",cmd)
                output=Path(cmd[cmd.index("--output-dir")+1])/"0";output.mkdir(parents=True,exist_ok=True)
                (output/"mesh.obj").write_text("mtllib external.mtl\nv 0 0 0\nv 2 0 0\nv 0 2 0\nvt 0 0\nvt 1 0\nvt 0 1\nf 1/1 2/2 3/3\n")
                (output/"texture.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            with patch("neural_asset.subprocess.run",side_effect=fake):
                result=generate(image,checkout,model,p/"output")
            doc=json.loads(result.read_text())
            self.assertEqual(doc["objects"][0]["scale"],[.9]*3)
            self.assertEqual(doc["objects"][0]["material"]["colorMap"],"texture.png")
            self.assertNotIn("mtllib",(result.parent/"mesh.obj").read_text())
            self.assertEqual(mesh_bounds(result.parent/"mesh.obj"),([0,0,0],[2,2,0]))
            with self.assertRaises(FileExistsError):generate(image,checkout,model,p/"output")

if __name__=="__main__":unittest.main()
