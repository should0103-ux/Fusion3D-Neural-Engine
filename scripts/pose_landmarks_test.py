import unittest
from pose_landmarks import landmarks_to_rig,INDEX
from humanoid_fixture import landmarks
class PoseMappingTest(unittest.TestCase):
    def points(self):
        pts=landmarks()
        raw=[{"x":0.,"y":0.,"z":0.,"presence":1.,"visibility":1.} for _ in range(33)]
        for name,i in INDEX.items():
            x,y,z=pts[name];raw[i].update(x=x,y=-y,z=z)
        for i,x in ((7,-.08),(8,.08)):raw[i].update(x=x,y=-2.,z=0.)
        return raw
    def test_mapping(self):
        out,rig=landmarks_to_rig(self.points())
        self.assertEqual(len(rig["joints"]),19)
        self.assertEqual(out["left_wrist"],[-1,1.6,0])
        self.assertEqual(out["head"],[0,2,0])
    def test_reject(self):
        raw=self.points();raw[15]["visibility"]=.1
        with self.assertRaises(ValueError):landmarks_to_rig(raw)
if __name__=="__main__":unittest.main()
