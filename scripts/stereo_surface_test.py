import tempfile
import unittest
import subprocess
from pathlib import Path
import sys
import cv2
import numpy as np
from stereo_surface import stereo_depth,surface_mesh,build_project,rectify_pair

SPEC={"width":320,"height":192,"focalPixels":240}
def fixture():
    rng=np.random.default_rng(13)
    gray=rng.integers(0,256,(192,320),dtype=np.uint8)
    gray=cv2.GaussianBlur(gray,(3,3),0)
    right=np.zeros_like(gray);right[:,:-16]=gray[:,16:]
    return [cv2.cvtColor(x,cv2.COLOR_GRAY2BGR) for x in (gray,right)]
class StereoTest(unittest.TestCase):
    def test_depth(self):
        a,b=fixture();z=stereo_depth(a,b,SPEC,.2,48)
        region=z[20:-20,100:250]
        self.assertGreater(np.isfinite(region).mean(),.8)
        self.assertAlmostEqual(float(np.nanmedian(region)),3.,delta=.1)
    def test_rectification(self):
        a,b=fixture()
        report={"schema":"fusion3d.sparse_sfm.v1","cameras":[
            {"position":[0,0,0],"target":[0,0,1],"up":[0,1,0]},
            {"position":[.2,0,0],"target":[.2,0,1],"up":[0,1,0]}]}
        l,r,spec,baseline=rectify_pair(a,b,SPEC,report)
        self.assertAlmostEqual(baseline,.2)
        self.assertEqual(l.shape,a.shape)
        z=stereo_depth(l,r,spec,baseline,48)
        self.assertAlmostEqual(float(np.nanmedian(z)),3.,delta=.15)
    def test_discontinuity(self):
        depth=np.ones((192,320),np.float32)*3
        depth[:,160:]=8
        depth[:8]=np.nan
        p,uv,f=surface_mesh(depth,SPEC,4,.08)
        self.assertGreater(len(f),1000)
        self.assertTrue(np.all(np.ptp(p[f][:,:,2],axis=1)<.01))
        n=np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]])
        self.assertTrue(np.all(n[:,2]<0))
        self.assertTrue(np.all((uv>=0)&(uv<=1)))
    def test_project(self):
        a,b=fixture()
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"project";r=build_project(a,b,SPEC,.2,out,48,4)
            self.assertGreater(r["triangles"],500)
            self.assertTrue((out/"texture.png").exists())
            self.assertTrue((out/"scene.json").exists())
if __name__=="__main__":
    if len(sys.argv)==3:
        renderer=Path(sys.argv[1]).resolve();out=Path(sys.argv[2])
        a,b=fixture();build_project(a,b,SPEC,.2,out,48,4)
        subprocess.run([str(renderer),str(out/"scene.json"),str(out/"frames"),"0","0"],check=True,timeout=120)
    else:unittest.main()
