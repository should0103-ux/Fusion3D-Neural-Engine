import tempfile
import unittest
from pathlib import Path
import numpy as np
from sparse_sfm import reconstruct,write_ply

SPEC={"width":640,"height":480,"focalPixels":500}
def project(p):
    return np.column_stack((320+500*p[:,0]/p[:,2],240+500*p[:,1]/p[:,2]))
class SparseSfmTest(unittest.TestCase):
    def setUp(self):
        self.X=np.random.default_rng(73).uniform([-1.5,-1,4],[1.5,1,8],(120,3))
    def test_geometry(self):
        a=project(self.X);b=project(self.X-[1,0,0])
        b[:8]+=np.array([80,-60])
        report=reconstruct(a,b,SPEC)
        self.assertGreater(len(report["points"]),100)
        self.assertLess(report["rmse_pixels"],.01)
        self.assertLess(np.linalg.norm(np.asarray(report["cameras"][1]["position"])-[1,0,0]),.01)
        ids=report["match_indices"]
        expected=self.X[ids]*[1,-1,1]
        self.assertLess(np.median(np.linalg.norm(np.asarray(report["points"])-expected,axis=1)),.02)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"points.ply";write_ply(p,report["points"])
            self.assertIn(f"element vertex {len(ids)}",p.read_text())
    def test_no_baseline(self):
        a=project(self.X)
        with self.assertRaises(ValueError):reconstruct(a,a,SPEC)
if __name__=="__main__":unittest.main()
