import tempfile
import unittest
from pathlib import Path
import numpy as np
from neural_depth import proxy_depth,export_surface

class NeuralDepthTest(unittest.TestCase):
    def test_proxy(self):
        x=np.tile(np.linspace(0,1,64,dtype=np.float32),(48,1))
        d=proxy_depth(x)
        self.assertGreater(d[0,0],d[0,-1])
        self.assertAlmostEqual(float(d[0,0]),6,places=4)
        self.assertAlmostEqual(float(d[0,-1]),2,places=4)
        with self.assertRaises(ValueError):proxy_depth(np.ones((16,16)))
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"project"
            r=export_surface(np.full((48,64,3),128,np.uint8),x,path)
            self.assertGreater(r["triangles"],100)
            self.assertFalse(r["metric_depth"])
            self.assertTrue((path/"scene.json").is_file())
if __name__=="__main__":unittest.main()
