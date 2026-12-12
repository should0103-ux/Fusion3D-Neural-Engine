import json
from pathlib import Path
import sys
import wave
from production_audio import narration_clip,sample_boundary
from production import assemble,hash_file

def main():
    source,output,build=map(Path,sys.argv[1:])
    shots=json.loads(source.read_text())
    result=assemble(shots,output,build,width=160,height=128,fps=24,samples=4,workers=2)
    report=json.loads((output/"production-report.json").read_text())
    assert result.is_file() and report["total_frames"]==16
    assert report["video"]["nb_frames"]=="16"
    assert report["video_sha256"]==hash_file(result)
    assert [r["first_frame"] for r in report["shots"]]==[0,8]
    for r in report["shots"]:
        scene=output/r["scene"];assert hash_file(scene)==r["scene_sha256"]
    scene=json.loads((output/"shot-000/scene.json").read_text())
    assert abs(scene["camera"]["position"]["keys"][-1]["time"]-7/24)<1e-8
    assert abs(scene["camera"]["fov"]["keys"][-1]["time"]-7/24)<1e-8
    assert abs(scene["light"]["power"]["keys"][-1]["time"]-7/24)<1e-8
    assert scene["camera"]["autoFocus"] and len(scene["lights"])==1
    assert report["actual_model_inference_verified"] is False
    assert report["render_workers"]==2 and report["render_tasks_overlapped"]
    assert all(r["render_finished_seconds"]>=r["render_started_seconds"] for r in report["shots"])
    try:assemble(shots,output.parent/"bad-parallel",build,backend="vulkan",workers=2)
    except ValueError:pass
    else:raise AssertionError("Concurrent GPU rendering should require explicit future resource scheduler")
    assert not report["audio_included"]
    print("Two-shot editable production package and final video verified")
    # Short real spoken narration followed by a silent shot.
    shots[0].update(frames=36,narration="Hello.")
    shots[1]["frames"]=12
    narrated=output.parent/"narrated-production"
    assemble(shots,narrated,build,width=96,height=96,fps=24,samples=2)
    r=json.loads((narrated/"production-report.json").read_text())
    assert r["audio_included"] and r["total_frames"]==48 and r["narration_sample_count"]==96000
    with wave.open(str(narrated/"narration.wav"),"rb") as audio:
        assert audio.getnframes()==96000
        assert any(audio.readframes(72000))
        assert not any(audio.readframes(24000))
    try:narration_clip("This narration cannot fit in one frame.",output.parent/"overflow.wav",sample_boundary(1,24))
    except ValueError:pass
    else:raise AssertionError("Overlong narration should be rejected")
    print("Actual local speech synthesis, timeline PCM and AAC video verified")
if __name__=="__main__":main()
