import unittest
from fusion_render import settings, storage_budget, require_storage, hash_file
from unittest.mock import patch
from pathlib import Path
import tempfile
import hashlib
import shutil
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
    def test_storage_preflight(self):
        r={"width":192,"height":128,"frames":12}
        cpu=storage_budget(r,"cpu")
        self.assertGreaterEqual(cpu,192*128*12*3)
        self.assertGreater(storage_budget(r,"cycles"),cpu)
        with patch("fusion_render.shutil.disk_usage",return_value=shutil._ntuple_diskusage(cpu*2,cpu+1,cpu-1)):
            with self.assertRaisesRegex(OSError,"Insufficient render storage"):require_storage(r,"cpu",".")
        with patch("fusion_render.shutil.disk_usage",return_value=shutil._ntuple_diskusage(cpu*2,cpu,cpu)):
            self.assertEqual(require_storage(r,"cpu","."),cpu)
    def test_streaming_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"data";p.write_bytes(b"fusion"*200000)
            self.assertEqual(hash_file(p),hashlib.sha256(p.read_bytes()).hexdigest())
class CaptionTimingTest(unittest.TestCase):
    def test_decoded_cues(self):
        from production_captions import write_captions, verify_decoded_captions
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"captions.srt"
            cues=write_captions([{"caption":"Same"},{"caption":"Same"}],[{"first_frame":0,"frames":7},{"first_frame":7,"frames":5}],24,p)
            decoded=p.read_text()
            verify_decoded_captions(decoded,cues)
            with self.assertRaisesRegex(RuntimeError,"timing"):verify_decoded_captions(decoded.replace("00:00:00,292","00:00:00,300"),cues)
            with self.assertRaisesRegex(RuntimeError,"text"):verify_decoded_captions(decoded.replace("Same","Same extra",1),cues)
            with self.assertRaisesRegex(RuntimeError,"count"):verify_decoded_captions(decoded.split("\\n\\n")[0],cues)
if __name__=="__main__":unittest.main()
