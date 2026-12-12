import copy
import unittest
from face_capture import apply_capture
class FaceTest(unittest.TestCase):
    def setUp(self):
        self.doc={"objects":[{"name":"Face","morphs":[{"name":"open","weight":0,"delta":[[0,1,0]]},{"name":"blink","weight":0,"delta":[[0,-1,0]]}]}]}
        self.report={"schema":"fusion3d.face_capture.v1","frames":[{"time":0,"scores":{"jawOpen":.2}},{"time":.5,"scores":{"jawOpen":.8}}]}
    def test_tracks(self):
        original=copy.deepcopy(self.doc)
        result=apply_capture(self.doc,"Face",self.report,{"jawOpen":"open"},offset=.5,gain=2)
        self.assertEqual(self.doc,original)
        self.assertEqual(result["objects"][0]["morphs"][0]["weight"]["keys"],[{"time":0.,"value":0.,"interpolation":"step"},{"time":.5,"value":.4,"interpolation":"linear"},{"time":1.,"value":1.,"interpolation":"linear"}])
        self.assertEqual(result["objects"][0]["morphs"][1],original["objects"][0]["morphs"][1])
        with self.assertRaises(ValueError):apply_capture(result,"Face",self.report,{"jawOpen":"open"})
    def test_reject_invalid(self):
        self.report["frames"][1]["time"]=0
        with self.assertRaises(ValueError):apply_capture(self.doc,"Face",self.report,{"jawOpen":"open"})
if __name__=="__main__":unittest.main()
