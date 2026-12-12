import unittest
from fusion_render import settings
class RenderSettingsTest(unittest.TestCase):
    def test_quick(self):
        doc={"render":{"width":1080,"height":1920,"fps":30,"frames":100,"samples":64,"temporalSteps":16}}
        r=settings(doc,"cpu","quick")
        self.assertEqual(r["height"],320)
        self.assertEqual(r["frames"],100)
        self.assertEqual(r["samples"],8)
        self.assertEqual(r["temporalSteps"],8)
        self.assertEqual(r["width"]%2,0)
    def test_invalid(self):
        doc={"render":{"width":101,"height":200,"fps":24,"frames":1,"samples":4}}
        with self.assertRaises(ValueError):settings(doc,"cpu","source")
    def test_cycles_limits(self):
        doc={"render":{"width":192,"height":128,"fps":24,"frames":12,"samples":8}}
        self.assertEqual(settings(doc,"cycles","source")["width"],192)
        doc["render"]["frames"]=241
        with self.assertRaises(ValueError):settings(doc,"cycles","source")
        doc["render"].update(frames=12,shutter=.5,temporalSteps=2)
        with self.assertRaises(ValueError):settings(doc,"cycles","source")
        with self.assertRaises(ValueError):settings(doc,"invalid","source")
if __name__=="__main__":unittest.main()
