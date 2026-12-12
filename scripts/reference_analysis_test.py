import unittest
import tempfile
from pathlib import Path
import cv2
import numpy as np
from reference_analysis import compare,is_cut,analyze

class ReferenceTest(unittest.TestCase):
    def test_motion(self):
        rng=np.random.default_rng(42)
        a=rng.integers(0,256,(160,200),dtype=np.uint8)
        a=cv2.GaussianBlur(a,(5,5),0)
        b=cv2.warpAffine(a,np.float32([[1,0,5],[0,1,-3]]),(200,160))
        m=compare(a,b)
        self.assertIsNotNone(m["motion"])
        self.assertAlmostEqual(m["motion"]["dx_fraction"],.025,delta=.006)
        self.assertAlmostEqual(m["motion"]["dy_fraction"],-.01875,delta=.006)
        self.assertFalse(is_cut(m))
    def test_cut(self):
        a=np.zeros((64,64),np.uint8);b=np.full_like(a,255)
        self.assertTrue(is_cut(compare(a,b)))
        self.assertFalse(is_cut(compare(a,a)))
    def test_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"original.avi"
            writer=cv2.VideoWriter(str(p),cv2.VideoWriter_fourcc(*"MJPG"),12,(96,64))
            self.assertTrue(writer.isOpened())
            try:
                for value in [20]*12+[230]*12:
                    writer.write(np.full((64,96,3),value,np.uint8))
            finally:writer.release()
            report=analyze(p)
            self.assertEqual(report["frames"],24)
            self.assertEqual([s["start_frame"] for s in report["shots"]],[0,12])
            self.assertAlmostEqual(report["shots"][1]["end"],2)
            self.assertTrue(analyze(p,max_frames=15)["truncated"])

if __name__=="__main__":unittest.main()
