import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from ai_scene import compile_plan, generate_scene
from server import validate_scene

PLAN={"objects":[{"shape":"box","position":[0,0,0],"endRotation":[0,1,0]},
                 {"shape":"cylinder","position":[2,0,0]},
                 {"shape":"sphere","position":[-2,0,0],"endPosition":[-1,1,0]}]}

class ModelStub(BaseHTTPRequestHandler):
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert body["response_format"]["type"]=="json_object"
        data=json.dumps({"choices":[{"message":{"content":json.dumps(PLAN)}}]}).encode()
        self.send_response(200);self.send_header("Content-Length",str(len(data)));self.end_headers();self.wfile.write(data)

class AITest(unittest.TestCase):
    def test_geometry(self):
        doc=compile_plan(PLAN)
        self.assertEqual(len(doc["objects"][0]["faces"]),12)
        self.assertEqual(len(doc["objects"][1]["faces"]),96)
        self.assertEqual(doc["objects"][2]["position"]["keys"][1]["value"],[-1,1,0])
        validate_scene(doc)
    def test_invalid(self):
        for plan in ({"objects":[]},{"objects":[{"shape":"file"}]},{"objects":[{"shape":"sphere","size":[-1,1,1]}]}):
            with self.assertRaises(ValueError):compile_plan(plan)
        with self.assertRaises(ValueError):generate_scene("test","https://example.com/v1/chat/completions")
    def test_model_protocol(self):
        with HTTPServer(("127.0.0.1",0),ModelStub) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                doc=generate_scene("Three geometric objects",f"http://127.0.0.1:{server.server_port}/v1/chat/completions")
                self.assertEqual(doc,compile_plan(PLAN))
            finally:
                server.shutdown();thread.join()

if __name__=="__main__":
    unittest.main()
