import unittest
from humanoid_bind import build_rig,bind_scene,NAMES,HIERARCHY
from humanoid_fixture import landmarks,make_scene
class BindTest(unittest.TestCase):
    def test_rest(self):
        pts=landmarks();rig=build_rig(pts);world=[]
        self.assertTrue(rig["autoWeights"])
        self.assertEqual(len(rig["joints"]),19)
        for j in rig["joints"]:
            parent=world[j["parent"]] if j["parent"]>=0 else [0,0,0]
            pos=[a+b for a,b in zip(parent,j["bindTranslation"])]
            for a,b in zip(pos,pts[j["name"]]):self.assertAlmostEqual(a,b)
            world.append(pos)
    def test_validation(self):
        pts=landmarks();pts["left_elbow"]=pts["left_shoulder"]
        with self.assertRaises(ValueError):build_rig(pts)
        with self.assertRaises(ValueError):bind_scene(make_scene(),"Humanoid fixture",landmarks())
if __name__=="__main__":unittest.main()
