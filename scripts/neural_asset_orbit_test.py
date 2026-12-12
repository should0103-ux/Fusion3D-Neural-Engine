import unittest
import math
from neural_asset_orbit import orbit
class OrbitTest(unittest.TestCase):
    def test_path(self):
        source={"render":{"width":320,"height":240,"samples":8},"camera":{"fov":45},"objects":[{"name":"asset"}]}
        doc=orbit(source,2,24)
        keys=doc["camera"]["position"]["keys"]
        self.assertEqual(doc["render"]["frames"],48)
        for a,b in zip(keys[0]["value"],keys[-1]["value"]):self.assertAlmostEqual(a,b)
        for k in keys:
            x,y,z=k["value"];dx,dy,dz=k["outTangent"]
            self.assertAlmostEqual(math.hypot(x,z),4.5)
            self.assertAlmostEqual(x*dx+z*dz,0)
        self.assertNotIn("frames",source["render"])
        self.assertEqual(doc["objects"],source["objects"])
    def test_invalid(self):
        with self.assertRaises(ValueError):orbit({"render":{}},0)
if __name__=="__main__":unittest.main()
