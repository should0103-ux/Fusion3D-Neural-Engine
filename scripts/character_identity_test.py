import copy
from pathlib import Path
import tempfile
from character_identity import check_shot

def reject(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("Identity change accepted")

with tempfile.TemporaryDirectory() as t:
    root=Path(t);(root/"first.obj").write_text("v 0 0 0")
    (root/"second.obj").write_text("v 0 0 0")
    ob={"name":"Actor","type":"mesh","asset":"first.obj","position":[0,0,0],"material":{"albedo":[.2,.3,.4]},"rig":{"joints":[{"name":"root","bindTranslation":[0,0,0],"rotation":[0,0,0]}]}}
    scene={"objects":[ob]}
    ledger={};a=check_shot({"hero":"Actor"},scene,root,ledger,0)
    moved=copy.deepcopy(scene);m=moved["objects"][0]
    m.update(name="Hero",asset="second.obj",position=[1,2,3]);m["rig"]["joints"][0]["rotation"]=[1,0,0]
    assert a==check_shot({"hero":"Hero"},moved,root,ledger,1)
    assert ledger["hero"]["shots"]==[0,1]
    bad=copy.deepcopy(moved);bad["objects"][0]["material"]["albedo"]=[1,0,0]
    reject(lambda:check_shot({"hero":"Hero"},bad,root,ledger,2))
    bad=copy.deepcopy(moved);bad["objects"][0]["rig"]["joints"][0]["bindTranslation"]=[0,1,0]
    reject(lambda:check_shot({"hero":"Hero"},bad,root,ledger,2))
    (root/"second.obj").write_text("v 1 0 0")
    reject(lambda:check_shot({"hero":"Hero"},moved,root,ledger,2))
    reject(lambda:check_shot({"hero":"Missing"},scene,root,ledger,2))
print("Cross-shot character identity geometry, texture and bind-pose contracts verified")

with tempfile.TemporaryDirectory() as t:
    root=Path(t)
    body={"name":"Body","type":"mesh","vertices":[[0,0,0],[1,0,0],[0,1,0]],"faces":[[0,1,2]],"material":{"albedo":[.2,.3,.4]}}
    hair={"name":"Hair","type":"hair","strands":[[[0,0,0],[0,1,0]]]}
    scene={"objects":[body,hair]}
    group={"hero":{"body":"Body","hair":"Hair"}}
    ledger={};first=check_shot(group,scene,root,ledger,0)
    moved=copy.deepcopy(scene);moved["objects"][0]["position"]=[1,0,0];moved["objects"].reverse()
    assert first==check_shot(group,moved,root,ledger,1)
    assert set(ledger["hero"]["members"])=={"body","hair"}
    saved=copy.deepcopy(ledger)
    reject(lambda:check_shot({"other":"Body","hero":{"body":"Body","hair":"Hair"}},scene,root,ledger,2))
    assert ledger==saved
    bad=copy.deepcopy(scene);bad["objects"][1]["strands"][0][1]=[0,2,0]
    reject(lambda:check_shot(group,bad,root,ledger,2))
    reject(lambda:check_shot({"hero":{"body":"Body"}},scene,root,ledger,2))
    assert ledger==saved
print("Multi-object character roles and atomic identity rejection verified")
