import json
import sys
import threading
import unittest
import urllib.request
import urllib.error
from server import make_server, validate_scene

def sample():
    return {"render":{"width":32,"height":32,"fps":12,"frames":2,"samples":2},
            "camera":{"position":[0,0,-5],"target":[0,0,0]},
            "objects":[{"type":"sphere","position":[0,0,0],"radius":1}]}

class BridgeTest(unittest.TestCase):
    def test_limits(self):
        self.assertEqual(validate_scene(sample())["fps"],12)
        doc=sample();doc["objects"]=[{"type":"mesh","asset":"/etc/passwd"}]
        with self.assertRaises(ValueError): validate_scene(doc)
        doc=sample();doc["render"]["frames"]=10000
        with self.assertRaises(ValueError): validate_scene(doc)
    def test_deformation_limits(self):
        doc=sample()
        mesh={"type":"mesh","vertices":[[0,0,0],[1,0,0],[0,1,0]],"faces":[[0,1,2]],"morphs":[{"delta":[[0,0,0],[0,0,0],[0,.1,0]],"weight":.5}],"rig":{"joints":[{"parent":-1}],"autoWeights":True}}
        doc["objects"]=[mesh]
        self.assertEqual(validate_scene(doc)["frames"],2)
        mesh["faces"]=[[0,1,3]]
        with self.assertRaises(ValueError):validate_scene(doc)
        mesh["faces"]=[[0,1,2]]
        mesh["morphs"][0]["delta"]=[]
        with self.assertRaises(ValueError):validate_scene(doc)
        mesh["morphs"]=[]
        mesh["rig"]["joints"][0]["parent"]=0
        with self.assertRaises(ValueError):validate_scene(doc)
        mesh["rig"]["joints"][0]["parent"]=-1
        mesh["rig"].pop("autoWeights")
        mesh["rig"]["weights"]=[{"joints":[0],"values":[1]}]*3
        self.assertEqual(validate_scene(doc)["fps"],12)
        mesh["rig"]["weights"][0]={"joints":[1],"values":[1]}
        with self.assertRaises(ValueError):validate_scene(doc)
        mesh["rig"].pop("weights");mesh["rig"]["autoWeights"]=True
        mesh["vertices"]=[[0,0,0]]*1000;mesh["rig"]["joints"]=[{"parent":-1}]*128
        doc["render"]["frames"]=200
        with self.assertRaisesRegex(ValueError,"Rig evaluation"):validate_scene(doc)
    def test_http_render(self):
        with make_server(sys.argv[1],0) as server:
            worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
            try:
                origin="http://"+server.expected_host
                with urllib.request.urlopen(origin+"/api/session") as res: token=json.load(res)["token"]
                req=urllib.request.Request(origin+"/api/render",data=json.dumps(sample()).encode(),
                    headers={"Content-Type":"application/json","Origin":origin,"X-Fusion-Token":token})
                with urllib.request.urlopen(req,timeout=60) as res:
                    self.assertEqual(res.headers.get_content_type(),"video/mp4")
                    self.assertEqual(res.read()[4:8],b"ftyp")
                req=urllib.request.Request(origin+"/api/render",data=b"{}",headers={"Content-Type":"application/json","Origin":"http://example.com"})
                with self.assertRaises(urllib.error.HTTPError) as err: urllib.request.urlopen(req)
                self.assertEqual(err.exception.code,403)
            finally:
                server.shutdown();worker.join()

if __name__=="__main__":
    unittest.main(argv=[sys.argv[0]])
