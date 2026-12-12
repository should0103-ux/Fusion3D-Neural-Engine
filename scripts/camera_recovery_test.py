import unittest
import numpy as np
from camera_recovery import recover_pose,solve_manifest,apply_camera
SPEC={"width":640,"height":480,"focalPixels":500}
def project(world,eye,forward,up):
    forward=np.array(forward,dtype=float);forward/=np.linalg.norm(forward)
    right=np.cross(up,forward);right/=np.linalg.norm(right)
    up=np.cross(forward,right)
    d=world-np.array(eye)
    return np.column_stack((320+500*(d@right)/(d@forward),240-500*(d@up)/(d@forward)))
class CameraRecoveryTest(unittest.TestCase):
    def setUp(self):
        self.world=np.random.default_rng(5).uniform(-1,1,(60,3))
    def test_pose(self):
        eye=[1,.4,-5];f=[-.2,-.08,1];up=[0,1,0]
        px=project(self.world,eye,f,up);px[:5]+=60
        result=recover_pose(self.world,px,SPEC)
        self.assertLess(np.linalg.norm(np.array(result["position"])-eye),1e-4)
        self.assertLess(result["rmse_pixels"],.001)
        self.assertGreaterEqual(result["inliers"],54)
        direction=np.array(result["target"])-result["position"]
        self.assertGreater(np.dot(direction,np.array(f)/np.linalg.norm(f)),.99999)
        self.assertLess(np.max(np.abs(project(self.world,result["position"],direction,result["up"])[5:]-px[5:])),.001)
    def test_timeline(self):
        frames=[{"frame":i,"pixels":project(self.world,[i*.1,0,-5],[0,0,1],[0,1,0]).tolist()} for i in range(3)]
        report=solve_manifest({"calibration":SPEC,"fps":24,"world":self.world.tolist(),"frames":frames})
        scene={"render":{"width":32,"height":32,"samples":4},"camera":{"roll":1},"objects":[]}
        out=apply_camera(scene,report)
        self.assertEqual(out["render"]["frames"],3)
        self.assertNotIn("roll",out["camera"])
        self.assertAlmostEqual(out["camera"]["position"]["keys"][2]["value"][0],.2,places=4)
        self.assertEqual(scene["render"]["width"],32)
    def test_degenerate(self):
        self.world[:,2]=0
        with self.assertRaises(ValueError):recover_pose(self.world,project(self.world,[0,0,-5],[0,0,1],[0,1,0]),SPEC)
if __name__=="__main__":unittest.main()
