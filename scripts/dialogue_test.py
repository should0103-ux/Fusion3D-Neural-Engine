import unittest
from dialogue import apply_cues
class DialogueTest(unittest.TestCase):
    def test_tracks(self):
        scene={"objects":[{"name":"Face","morphs":[{"name":"open","weight":0},{"name":"round","weight":0},{"name":"blink","weight":.5}]}]}
        cues={"mouthCues":[{"start":.1,"end":.3,"value":"D"},{"start":.3,"end":.5,"value":"F"}]}
        out=apply_cues(scene,"Face",cues,{"D":"open","F":"round"},offset=.2)
        m=out["objects"][0]["morphs"]
        self.assertIn({"time":.34,"value":1.,"interpolation":"smooth"},m[0]["weight"]["keys"])
        self.assertEqual(m[2]["weight"],.5)
        self.assertEqual(scene["objects"][0]["morphs"][0]["weight"],0)
        self.assertEqual(m[0]["weight"]["keys"][-1]["value"],0)
    def test_invalid(self):
        scene={"objects":[{"name":"Face","morphs":[{"name":"open"}]}]}
        with self.assertRaises(ValueError):apply_cues(scene,"Face",{"mouthCues":[{"start":1,"end":0,"value":"D"}]},{"D":"open"})
        with self.assertRaises(ValueError):apply_cues(scene,"Face",{"mouthCues":[]},{"D":"missing"})
if __name__=="__main__":unittest.main()
