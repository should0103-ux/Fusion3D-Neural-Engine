import unittest
from reference_timing import apply_timing
class TimingTest(unittest.TestCase):
    def test_timing(self):
        scene={"render":{"fps":24,"frames":1,"motionSpeed":2},"objects":[]}
        report={"schema":"fusion3d.reference.v1","truncated":False,"fps":24,"frames":48,"shots":[{"start_frame":0,"end_frame_exclusive":24},{"start_frame":24,"end_frame_exclusive":48}]}
        cams=[{"position":[0,0,-5],"target":[0,0,0]},{"position":[2,0,-5],"target":[0,0,0]}]
        out=apply_timing(scene,report,cams)
        self.assertEqual(out["shots"][1]["start"],1)
        self.assertEqual(out["render"]["frames"],48)
        self.assertEqual(out["render"]["motionSpeed"],1)
        self.assertNotIn("shots",scene)
        with self.assertRaises(ValueError):apply_timing(scene,report,cams[:1])
        report["truncated"]=True
        with self.assertRaises(ValueError):apply_timing(scene,report,cams)
if __name__=="__main__":unittest.main()
