import json
from pathlib import Path
import tempfile
import unittest
from world_registry import publish,verify,materialize

class WorldTest(unittest.TestCase):
    def test_persistent_versions(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);library=root/"library";source=root/"scene.json"
            (root/"triangle.obj").write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n")
            doc={"render":{"fps":24,"frames":8},"objects":[{"type":"mesh","name":"Hero","asset":"triangle.obj"}]}
            source.write_text(json.dumps(doc))
            version=publish(library,"hero",source)
            self.assertEqual(version,publish(library,"hero",source))
            # New source material produces a different version without modifying the old one.
            doc["objects"][0]["material"]={"albedo":[.1,.2,.3]}
            source.write_text(json.dumps(doc))
            second=publish(library,"hero",source);self.assertNotEqual(version,second)
            source.unlink();(root/"triangle.obj").unlink()
            folder,m=verify(library,"hero",version)
            out=root/"checkout";out.mkdir()
            scene,meta=materialize(library,{"name":"hero","version":version},out)
            self.assertNotIn("material",scene["objects"][0])
            self.assertEqual(meta["world"]["version"],version)
            self.assertTrue((out/scene["objects"][0]["asset"]).is_file())
            verify(library,"hero",second)
            with self.assertRaises(ValueError):verify(library,"../hero",version)
            (folder/m["assets"][0]["packaged"]).write_text("modified")
            with self.assertRaises(ValueError):verify(library,"hero",version)
            verify(library,"hero",second)

if __name__=="__main__":unittest.main()
