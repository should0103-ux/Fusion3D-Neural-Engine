import tempfile
import unittest
from pathlib import Path
from PIL import Image
from video_refine import prepare,composite
class RefinementTest(unittest.TestCase):
    def test_protection(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            for i in range(5):
                Image.new("RGB",(128,128),(10,20,30)).save(root/f"frame{i:05d}.ppm")
                mask=Image.new("L",(128,128),0);mask.paste(255,(64,0,128,128))
                mask.save(root/f"mask{i:05d}.png")
            a,m=prepare(root,root,5)
            b=[Image.new("RGB",(128,128),(200,100,50)) for _ in a]
            c=composite(a,b,m)
            self.assertEqual(c[0].getpixel((0,0)),(10,20,30))
            self.assertEqual(c[0].getpixel((127,0)),(200,100,50))
            with self.assertRaises(ValueError):prepare(root,root,6)
            with self.assertRaises(ValueError):composite(a,b[:-1],m)
if __name__=="__main__":unittest.main()
