# Fusion3D Neural Engine

Independent native C++20 scene engine with CPU ray rendering and Vulkan compute. No Blender or Unreal runtime dependency. This is an evolving prototype, not a finished photorealistic AI video generator.

## Quick start (Linux)
Install the dependencies listed in .github/workflows/build.yml, then:
```sh
cmake -S . -B build -G Ninja -DFUSION3D_REQUIRE_ASSIMP=ON -DFUSION3D_REQUIRE_EMBREE=ON -DFUSION3D_REQUIRE_COMPUTE=ON -DCMAKE_BUILD_TYPE=Release
cmake --build build
python3 scripts/fusion_render.py assets/scenes/integrated-cinematic.json output --quality quick
```
The output directory contains an MP4, verified stream metadata, render settings and a report. The original editable scene and relative assets are preserved. Add --backend vulkan to use the compute renderer; CPU and compute have different quality/features. The editor is launched locally with python3 editor/server.py --renderer build/FusionDocumentRender. It is not an Android app or public hosted service.

## Project continuity
Read docs/PROJECT_STATE.md, docs/ROADMAP.md and docs/PROGRESS.md before modifying the engine. Use actual CI results, not file count, to judge completion.

## Neural image-to-video (optional)
Install the model dependencies from .github/workflows/neural-depth.yml. Run python3 scripts/image_to_video.py input.png output --backend cpu . This is a relative-depth surface and editable camera animation pipeline, not full image-to-3D generation. See docs/NEURAL_DEPTH.md.

## Unified three-backend export
CPU is the default, `--backend vulkan` selects compute, and `--backend cycles --cycles /path/to/cycles` selects a separately installed standalone Cycles executable. Example: `python3 scripts/fusion_render.py assets/scenes/cycles-study.json output-cycles --backend cycles --cycles /path/to/cycles`. All use the same editable native scene, verified output dimensions and frame count, FFmpeg video encoding and source hash. Cycles also retains XML and texture sidecars in cycles-scene/. The Cycles bridge currently rejects temporal motion blur and unsupported materials rather than silently disabling features. The quick preset is optional; source quality is the default. Unified Cycles integration CI is pending.

## Multi-shot video production
`python3 scripts/production.py assets/storyboards/studio.json output-studio --backend cpu` assembles an original storyboard into individual editable scenes and a final H264 MP4. Storyboard is a JSON list of shot objects with frame count and a bounded `plan`, or a `prompt` with `--model-endpoint http://127.0.0.1:8080/v1/chat/completions` for a separately running compatible local model. Render settings and shot frame offsets are preserved. CPU/Vulkan/Cycles follow the unified export limits. The included fixture uses authored geometric primitives, not an actual model or photorealistic benchmark. Cuts only; audio, advanced scene planning and real GPU model generation are pending. The integrated CPU test is configured in CI.

### Optional local narration
Add a `narration` string to a storyboard shot. Install espeak-ng; choose `--narration-voice en-us` or a supported local voice such as `hi`, and `--narration-rate 160`. Audio is generated locally, aligned at 48 kHz to exact shot boundaries, padded with silence, and muxed as AAC. Narration that exceeds its shot is rejected, never silently cut. Original WAV clips and the combined PCM track remain editable. This uses synthetic eSpeak voices, not a neural voice model. Actual narrated production CI is configured.

### Parallel CPU shot rendering
Pass `--workers 2` (up to 4) to production.py. Planning/narration remain ordered; each CPU shot renderer writes its own folder in parallel, and final assembly uses the original shot order. Reports record worker count, task overlap and elapsed time. The default remains one worker to avoid oversubscribing small machines. Vulkan and Cycles are restricted to one worker until a resource scheduler is implemented. Overlap is not a speedup benchmark; native renders themselves already use multiple CPU threads.

### Cinematic storyboard controls
Plans may now author moving camera position/target, zoom/FOV, roll, focus and aperture tracks, autofocus, up to four animated point lights, and environment colors/strength. Production retimes every generated track to the shot's visible duration. Invalid vertical/coincident camera paths and out-of-range parameters are rejected. See assets/storyboards/studio.json. The planner still uses primitive geometry and optional local model responses, not a full generative character system.

### Existing native scenes in storyboards
A shot may use `{"frames": 12, "nativeScene": "scene.json"}` instead of a plan or prompt. The CLI resolves the scene relative to the storyboard directory. Native FPS must match production FPS, frames cannot exceed the native timeline, and existing animation tracks are not retimed. Common output dimensions/sample settings apply; native temporal settings are retained and insufficient samples reject. Inline rigs, morphs, hair and geometry remain editable. Local self-contained polygon OBJ and PNG dependencies are snapshotted into the shot folder with SHA256 hashes; other asset formats and external OBJ material dependencies explicitly reject in this production packager (native renderer support is unchanged). The native scene is not modified. Regression for actual mixed native rig and textured OBJ shots is configured.

### Self-contained GLB animation assets
The native production snapshot also accepts binary glTF 2.0 (.glb) with one embedded BIN buffer, no external URI or extension dependency, and valid buffer-view bounds. Original GLB bytes are preserved with hashes, and native clip/loop settings are retained. The regression generates an original animated triangle and verifies its actual rendered motion. This is packaging plus existing Assimp clip evaluation, not full glTF PBR/skin/morph/extension fidelity: imported materials/textures and complex animation features remain limited by the native renderer. For explicit native textures, use supported separate PNG maps.

### Imported material factors
Static and animated Assimp parts now retain floating-point base color, metallic/roughness factors and emissive RGB when present, through the native scene material evaluator to CPU, Vulkan and Cycles. Explicit native material fields override imported values independently. Existing explicit color maps retain their prior white default tint when no authored albedo is provided. Embedded GLB images, texture samplers, alpha, normal/occlusion map semantics and glTF extensions are not yet transferred. Static and animated evaluated XML factor/override regression is configured; visual fidelity not measured.

### Embedded PNG base-color images
Static and animated Assimp imports now extract bounded embedded PNG base-color images on UV0, decode them with libpng, and cache them per asset/embedded name through native and compute renderers. The imported base-color factor tints the image; an explicit scene colorMap overrides it. Cycles receives the same decoded PNG sidecar. JPEG, external image lookup, non-UV0 mappings, sampler semantics, alpha, normal/packed metallic-roughness and other embedded maps remain unsupported. The new regression compares decoded sidecar RGB bytes for static and animated GLB. Actual visual parity is not claimed.

### Parallel verification and dependency reuse
The engine workflow now has independent native engine, production, selected-refinement and Python/editor jobs. Existing tests are retained; production and refinement build the native document renderer in their own jobs, not after the full native test suite. Their output archives are published separately. The standalone Cycles workflow caches the pinned installed executable and runtime directory by platform, upstream revision and build recipe, so a cache hit skips source/dependency compilation while always running real rendering tests. Cold caches still require compilation. Timing/availability depend on runner resources. The selected-refinement integration also renders a full native timeline, merges a synthetic edited segment with exact protected PNG pixels, and verifies the final MP4; this is not actual diffusion inference.

### Embedded GLB packed PBR and normal maps
For UV0 embedded PNG textures, matching Assimp metallic/roughness texture references now feed the native scalar maps from the glTF green roughness and blue metallic channels, while normal images remain RGB data. Imported normal scale is bounded to the native 0–4 range; explicit authored map and strength fields override imported values. Decoded channels are cached by asset/name/channel. Static and animated sidecar RGB tests are configured. Other glTF textures, non-PNG formats, non-UV0 maps, texture transforms/samplers and full visual parity remain open. The regression uses synthetic channel-test pixels, not a realistic material benchmark.

### Editable subtitles
Production shots may set a plain-text `caption`, defaulting to narration text when not explicitly supplied. An empty caption suppresses that shot's subtitle. Cues are aligned to cumulative shot boundaries, exported as UTF-8 `captions.srt`, and muxed as a selectable MP4 subtitle track without re-encoding the picture or audio. Final text, frame count and audio duration are checked. This is shot-level timing, not word-level speech alignment or burned-in typography. The production test includes English and Hindi captions.

### Direct Blender application bridge
With official Blender 4.5.3 installed, export a native scene with scripts/usd_export.py, then run `blender -b --factory-startup --python-exit-code 1 --python scripts/blender_bridge.py -- interchange.usda blender-output`. The bridge imports evaluated mesh/material/camera data, saves an editable .blend and renders first/last frames using Blender Cycles CPU. It adds a documented preview light because current native USD does not preserve native lights. Native rig controls are not reconstructed. A separate official-runtime CI workflow with save/reopen and render acceptance is configured; results pending. Direct Unreal runtime integration remains open.

### Persistent world library
`python3 scripts/world_registry.py publish worlds studio assets/scenes/integrated-cinematic.json` publishes a self-contained native scene snapshot and prints its full SHA256 version. Use `{"frames":4,"worldScene":{"name":"studio","version":"FULL_VERSION"}}` in a storyboard with `--world-registry worlds`. Every shot checks and copies the pinned content, independent of the original source files. Optional explicit `cameraOverride` replaces the camera and stored shot-camera schedule only. Original objects, materials, rigs and animation tracks stay unchanged; FPS and temporal constraints still apply. Versioned content preserves authored identity, not automatic semantic character memory. Tests configured.

### Reversible native scene editing
The browser editor now has bounded snapshot Undo/Redo (40 entries, approximately 32 MiB per stack), buttons and Ctrl/Cmd-Z / Ctrl/Cmd-Shift-Z shortcuts outside editable input fields. Scene-changing actions, including file import and generated scene replacement, are undoable while selection and scrubbing alone do not create history entries. Failed synchronous edits restore the previous scene. This is in-session history, not persistent project history or a full professional modeling command system.

### Timeline keyframe inspector
Select an object, material or active-camera track, then jump to, retime, delete or change interpolation of individual authored keys. Operations use the existing undo/redo transaction. Retiming rejects collisions. Camera keys use shot-relative times. Core regression passed; full browser interaction acceptance remains open.

### Optional native point-light USD interchange
Add `--include-lights` to `scripts/usd_export.py` and `--require-lights` to `scripts/blender_bridge.py` to export evaluated native point light samples and require actual imported editable lights, without adding the preview lamp. The original preview fallback remains available for older files. Intensity mapping is approximate; world lighting, radiometric parity and animated light import fidelity are not claimed. Actual Blender lighting acceptance is configured, pending.

### Camera cut inspector and lighting calibration
Camera cuts can be inserted without overlap, removed, or split at the playhead for static cameras; animated splitting explicitly rejects. Edits are undoable. New regression is pending. Blender light import supports an explicit `--light-intensity-scale` and `--verify-light-contribution` comparison. The initial native lighting test failed image contrast despite successful import/render; a calibrated retry is pending. The scale is not a measured radiometric conversion.

### Editable limb trajectories
`python3 scripts/limb_motion.py scene.json "Character" motion.json animated.json` compiles authored mesh-local wrist/ankle coordinates into editable native IK target tracks for a named rig with matching anatomical joint names and no existing IK constraints. Motion JSON is a list of `{ "time": 0, "targets": { "left_wrist": [-1,1.6,0] } }` samples with identical limb names and strictly increasing times. Output stays beside the source. This is not automatic video motion capture, and limb reachability and realistic motion require artist review. Actual native render acceptance is configured, pending. Calibrated Blender lighting retry 48997532282 passed; radiometric equivalence remains unverified.

### Real local model planning and explicit character identity
`python3 scripts/local_scene_model.py "Create one red sphere" model-scene` runs pinned Qwen2.5-0.5B-Instruct on CPU with PyTorch and Transformers, records raw response and compiles the model JSON without a fallback. It is a bounded primitive planner, not a human or video generator. Real model CI is in progress. Optional storyboard `characterIds` maps a persistent ID to a unique scene object name, e.g. `{"characterIds":{"hero":"Motion rig"}}`. Repeated IDs must have matching authored geometry, material and rig bind fingerprints (including packaged asset bytes). Documented motion and placement fields are excluded; scale and other unexcluded changes are intentionally strict. The report contains an identity ledger. This is explicit single-object continuity, not automatic character recognition, full multi-object character identity or perceptual consistency. Integration CI queued.

### Multi-shot pretrained planner and grouped character identity
The actual single-prompt local model workflow 48998059445 passed. Production now accepts `--pretrained-planner` instead of `--model-endpoint` for prompt shots. It loads the pinned model once per production and saves each original response, plan, pre-retiming scene and inference metadata in the shot folder; actual two-prompt integration CI is pending. `characterIds` also supports stable role maps, e.g. `{"hero":{"body":"Motion rig","hair":"Joint-attached groom"}}`; each role must identify a distinct native object, and repeated IDs must preserve every member fingerprint. A rejected shot leaves the existing ledger unchanged. Explicit role mapping is not automatic identity discovery. Grouped production CI pending. Native authored limb-motion render CI 48997816879 passed; it remains a synthetic fixture.

### Optional neural narration and pose video capture
Use `--piper-model /path/to/voice.onnx` with an adjacent `.onnx.json` config and separately installed `piper-tts==1.3.0`. The model chooses the voice and default rate; eSpeak-specific options are rejected. The model and config hashes and original WAVs are retained. Actual neural narration and native MP4 CI 48998901129 passed with the LJ Speech medium voice from the v1.0.0 Piper voice collection (dataset described as public domain in its model card); models and external GPL runtime are not bundled. Voice quality and lip sync remain unverified. `scripts/pose_video.py capture VIDEO MODEL REPORT` accepts bounded single-person constant-frame-rate footage; use authorized footage only. `apply SCENE NAME REPORT ANCHORS OUTPUT` maps selected limb targets using a first-frame fit from supplied noncoplanar mesh-local anchors. It does not recover global root movement, finger motion or automatically register arbitrary humans. Actual video-mode test uses repeated still frames, not a realistic motion benchmark; CI pending. Actual two-prompt model production and grouped character production tests passed.

### Clothed human character studio (Blender)
Run `blender -b --factory-startup --python scripts/blender_character_studio.py -- CHARACTER.glb OUTPUT` with an authorized clothed animated rigged character. Produces editable packed `.blend`, original two-shot studio cameras and lighting, rendered frames and motion/provenance report. `python scripts/blender_character_acceptance.py OUTPUT` checks technical requirements and encodes MP4. Source fixture: https://www.innerscene.com/tools/library/3d-parts/idle-standing-sam-3d-person-animated-1f9f1217 (CC0 per publisher, separately fetched; endpoint verification pending CI). This is not automatic realistic human generation or subjective quality proof. Actual grouped identity and pose-video tests passed; pose fixture uses repeated stills.
