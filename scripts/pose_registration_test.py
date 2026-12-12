import unittest
import numpy as np
from pose_registration import register
from humanoid_fixture import landmarks
class RegistrationTest(unittest.TestCase):
    def test_exact(self):
        pts=landmarks()
        rotation=np.array([[0,0,-1],[0,1,0],[1,0,0]])
        target={n:(2*np.array(p)@rotation+[1,2,3]).tolist() for n,p in pts.items()}
        anchors={n:target[n] for n in ("head","left_wrist","right_wrist","left_toe","right_ankle")}
        aligned,report=register(pts,anchors)
        self.assertAlmostEqual(report["scale"],2)
        self.assertLess(report["rmse"],1e-9)
        for n in pts:np.testing.assert_allclose(aligned[n],target[n],atol=1e-8)
    def test_degenerate(self):
        pts=landmarks()
        with self.assertRaises(ValueError):register(pts,{n:pts[n] for n in ("head","neck","chest","spine")})
    def test_bad_match(self):
        pts=landmarks();anchors={n:list(pts[n]) for n in ("head","left_wrist","right_wrist","left_toe","right_ankle")}
        anchors["head"]=[5,5,5]
        with self.assertRaises(ValueError):register(pts,anchors,.01)
if __name__=="__main__":unittest.main()
