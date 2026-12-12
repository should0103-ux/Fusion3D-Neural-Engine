"""Exercise the actual browser editor, local bridge, and real native video render."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from playwright.sync_api import sync_playwright,expect
from server import make_server

renderer=Path(sys.argv[1]).resolve(strict=True);out=Path(sys.argv[2]).resolve()
out.mkdir(parents=True,exist_ok=False)
server=make_server(renderer,0)
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
base=f"http://127.0.0.1:{server.server_port}"
fixture={"render":{"width":96,"height":96,"fps":24,"frames":24,"samples":4},"camera":{"position":[0,1,-5],"target":[0,0,0],"fov":55},"objects":[{"name":"Test sphere","type":"sphere","position":[0,0,0],"radius":.7,"material":{"albedo":[.3,.5,.7]}}]}
try:
    with sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page(viewport={"width":1280,"height":900},accept_downloads=True)
        errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(base,wait_until="networkidle")
        expect(page.locator("#objects option")).to_have_count(2)
        page.locator("#file").set_input_files({"name":"fixture.json","mimeType":"application/json","buffer":json.dumps(fixture).encode()})
        expect(page.locator("#message")).to_contain_text("Scene loaded")
        expect(page.locator("#objects option")).to_have_count(1)
        page.locator("#addMesh").click()
        expect(page.locator("#objects option")).to_have_count(2)
        page.locator("#modifierType").select_option("subdivide")
        page.locator("#addModifier").click()
        expect(page.locator("#modifierList")).to_contain_text("subdivide")
        page.locator("#undo").click()
        expect(page.locator("#modifierList")).to_contain_text("No modifiers")
        page.locator("#redo").click()
        expect(page.locator("#modifierList")).to_contain_text("subdivide")
        page.locator("#objects").select_option("0")
        def seek(value):
            page.locator("#time").evaluate("(e,v)=>{e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}))}",str(value))
        def edit(selector,value):
            field=page.locator(selector);field.fill(str(value));field.press("Tab")
        seek(.25)
        edit("#position input:nth-child(1)",.4)
        expect(page.locator("#trackKey option")).to_have_count(2)
        page.locator("#trackKey").select_option("0")
        page.locator("#keyInterp").select_option("smooth")
        page.locator("#shotStart").fill("0")
        page.locator("#shotEnd").fill(".5")
        page.locator("#shotAdd").click()
        expect(page.locator("#shotSelect option")).to_have_count(1)
        page.locator("#shotSplit").click()
        expect(page.locator("#shotSelect option")).to_have_count(2)
        page.locator("#undo").click()
        expect(page.locator("#shotSelect option")).to_have_count(1)
        page.locator("#redo").click()
        expect(page.locator("#shotSelect option")).to_have_count(2)
        with page.expect_download() as download:
            page.locator("#save").click()
        download.value.save_as(str(out/"edited.json"))
        doc=json.loads((out/"edited.json").read_text())
        assert len(doc["shots"])==2 and doc["shots"][0]["end"]==doc["shots"][1]["start"]==.25
        assert doc["objects"][0]["position"]["keys"][0]["interpolation"]=="smooth"
        assert doc["objects"][1]["modifiers"][0]["type"]=="subdivide"
        page.screenshot(path=str(out/"desktop.png"),full_page=True)
        page.locator("#render").click()
        expect(page.locator("#message")).to_contain_text("Native MP4 ready",timeout=180000)
        expect(page.locator("#video")).to_be_visible()
        with page.expect_download() as video:
            page.locator("#download").click()
        video.value.save_as(str(out/"preview.mp4"))
        result=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=width,height,nb_frames","-of","json",str(out/"preview.mp4")]))
        assert result["streams"]==[{"width":96,"height":96,"nb_frames":"24"}],result
        subprocess.run(["ffmpeg","-v","error","-i",str(out/"preview.mp4"),"-f","null","-"],check=True,timeout=60)
        morph_fixture=json.loads(json.dumps(fixture))
        morph_fixture["objects"]=[{"type":"mesh","name":"Morph panel","vertices":[[-1,-1,0],[1,-1,0],[0,1,0]],"faces":[[0,1,2]],"morphs":[{"name":"Raise","delta":[[0,0,0],[0,0,0],[0,.5,0]],"weight":0}]}]
        page.locator("#file").set_input_files({"name":"morph.json","mimeType":"application/json","buffer":json.dumps(morph_fixture).encode()})
        expect(page.locator("#message")).to_contain_text("Scene loaded")
        expect(page.locator("#morphSelect option")).to_have_count(1)
        seek(.25);edit("#morphWeight",.75)
        page.locator("#trackSelect").select_option("morph:weight")
        expect(page.locator("#trackKey option")).to_have_count(2)
        page.locator("#undo").click()
        expect(page.locator("#morphWeight")).to_have_value("0")
        page.locator("#redo").click()
        expect(page.locator("#morphWeight")).to_have_value("0.75")
        with page.expect_download() as morph_download:
            page.locator("#save").click()
        morph_download.value.save_as(str(out/"morph-edited.json"))
        morph_doc=json.loads((out/"morph-edited.json").read_text())
        assert morph_doc["objects"][0]["morphs"][0]["weight"]["keys"][-1]=={"time":.25,"value":.75}
        page.set_viewport_size({"width":390,"height":844})
        expect(page.locator("#save")).to_be_visible()
        page.screenshot(path=str(out/"mobile.png"),full_page=True)
        assert not errors,errors
        browser.close()
finally:
    server.shutdown();server.server_close();thread.join(timeout=5)
(out/"report.json").write_text(json.dumps({"actual_chromium":True,"native_render":True,"json_export":True,"undo_redo":True,"camera_cut_editing":True,"morph_weight_editing":True,"mobile_layout_screenshot":True,"physical_mobile_device_test":False},indent=2))
print("Actual browser editing, JSON roundtrip, camera cuts and native MP4 verified")
