# Project continuity and acceptance

Goal: original realistic cinematic 3D short videos with editable geometry, characters, rigs, expressions, motion, camera, lighting, timing and frame-level control. Target reference-quality benchmark is Zack D. Films or better, not a claim of achieved parity. Do not discard requirements to claim completion. Use authorized reference media only. Do not claim that exact reconstruction or photorealism is guaranteed.

## Current foundations
Native C++ scene evaluation, ray rendering, Vulkan compute/BVH, editable materials, imported static and animated meshes, rig/morph/IK, cloth/hair foundations, camera tracks/cuts, asset reconstruction and MP4 export. The local browser editor is incomplete. See the individual docs and CI logs. A synthetic multi-shot integration benchmark is not a realistic human benchmark.

## Immediate priorities in dependency order
1. Integrated synthetic scene and Release assertion checks passed (run 48946874624).
2. One-command export passed (run 48947200807).
3. Real pretrained relative-depth CPU inference passed (run 48947808790): 8,020 vertices and 15,408 triangles. Full object reconstruction and other model inference remain open.
4. Integrate detailed, licensed character assets and automatic rigging, facial and speech motion; validate multi-character shots.
5. Add real neural rendering/video diffusion, preserve scene and frame-level control, expand editor, evaluate authorized reference quality and physical GPU performance.

## Blockers
No verified physical GPU, no confirmed local user-device neural weights, no measured real human generation, no native Android deployment. Free compute cannot be guaranteed. Open-source libraries reduce implementation cost but still need compatibility, license and regression checks.

## Verification
Check main's latest GitHub Actions result and inspect video artifacts. A commit or running CI is not a pass. Keep old failed runs visible. Update this file at meaningful milestones; keep all final requirements in ROADMAP.md.

Pretrained relative-depth inference verified. Native CPU/Vulkan video export from actual neural depth output passed (run 48948030473).

TripoSR full-object model execution configured in a separate CPU CI job, awaiting actual result. All original requirements remain open until their acceptance gates pass.

TripoSR run 48948773296 failed during dependency resolution before inference; version conflict fix ea856eb is committed. Landmark-driven humanoid skeleton construction and auto-weight integration are implemented; anatomical landmark inference and production character rig quality remain pending.

TripoSR retry 48950306949 failed before inference because scikit_build_core was absent; added its build dependency. Added neural pose landmark candidate extraction via MediaPipe and an independent actual-model test. Candidate mesh registration and neutral skeleton fitting remain open.

Engine and humanoid tests passed (runs 48950423296, 48950750600). TripoSR run 48950750628 loaded actual weights, completed model execution (13.37 s), extracted mesh and baked texture, then failed on missing numbered output directory in prepared mode. Directory creation fixed; complete asset validation pending. Pose run 48950750612 failed before inference because workflow omitted model argument; fixed invocation. Added correspondence-based proper similarity registration for pose candidates and mesh-local anchors; real mesh correspondence detection remains pending.

Actual pretrained MediaPipe pose inference passed in run 48951616226, publishing the 33-point / 19-joint candidate report. Mesh registration remains correspondence-based. Full-orbit CPU/Vulkan rendering of generated TripoSR assets now configured as a dependent job, preserving the original inference artifact separately.

TripoSR full object generation and texture export verified (run 48951616201); native full-orbit test remains pending. Optional Wan VACE local video refinement adapter added, actual inference requires CUDA and weights. Blender/Cycles and Unreal source reuse policy documented; no source from either engine incorporated. Original editable native pipeline retained.

TripoSR actual generated asset CPU/Vulkan full-orbit workflow passed (run 48951910784). Integrated optional upstream Open Image Denoise neural filter in native linear HDR render path; actual OIDN build and inference tests pending. Existing denoiser remains available.

OIDN actual neural filter and native export workflow passed (48952562835). Inspected supplied UnrealEngine/UnrealEngine and BlenderVR/blender licensing and build information. Added optional modern standalone Cycles XML bridge and executable launcher; XML contract CI and real Cycles renderer execution still pending. No Unreal source copied. Full native engine remains independent.

Cycles XML contract and OIDN workflows passed (48952966367, 48952966404); external Cycles execution still pending. Direct reuse of upstream MikkTSpace (also present in BlenderVR fork) added to native CPU document renderer; standard per-corner UV tangent and mirrored UV test configured. No custom Unreal license terms inspected, no proprietary code copied.

MikkTSpace native build and tangent regression passed (48953646545); OIDN regression also passed (48953646531). Added independent pinned standalone Cycles source-build workflow using system libraries, CPU only, with real native scene frame rendering, decoded-image checks and MP4 artifact. Build compatibility and actual Cycles execution pending. No Unreal proprietary code copied or license acceptance performed.

Standalone Cycles source-build run 48954205762 failed during CMake configuration because system OpenImageIO's imported iconvert executable was missing. Added openimageio-tools. Added optional actual OpenUSD SDK export of evaluated geometry and camera samples with independent round-trip CI; full scene identity, lighting, rig and texture interoperability and direct Unreal import remain pending.

OpenUSD actual SDK round-trip passed (48954601522); Cycles retry queued at last check. Added local MediaPipe facial expression score capture and explicit morph-track binding with independent actual-model smoke workflow. No human geometry reconstruction or automatic facial rig claim; actual face model test pending.

Actual facial model inference and native mapped-morph render passed (48954839815); previous engine build passed (48954601538). Cycles retry 48954601506 resolved iconvert but failed at OpenColorIO CMake discovery; added libopencolorio-dev and libzstd-dev. Added pinned Rhubarb actual speech recognition to native editable viseme animation with audio mux and stream verification; actual execution pending. The speech test is synthetic, not a realistic character or accuracy benchmark.

Speech recognition workflow 48955098219 and Cycles retry 48955098226 not complete at last check. Added native per-object first-hit selection mask export using stable document object ordinals and PNG output, occlusion-aware animation and exact-pixel protection test for Wan VACE input contract. Mask tests pending. Actual diffusion still requires GPU and weights.

Actual Rhubarb speech recognition, native viseme animation and synchronized MP4 passed (48955098219); artifact recognized-speech-native-animation. OIDN regression passed 48955292898. Cycles run 48955098226 failed to locate OpenColorIO CMake config despite installed package; switched to official pinned source dependency bundle update. Added native selected-object refinement input packaging with source frame range and hashes, tested via configured CI. Actual Wan inference and Cycles build remain unverified.

Native object selection mask regression passed (48955292955), including occlusion and isolated frame equivalence. Latest input-package workflow 48955514664 still running; Cycles dependency bundle retry 48955514747 queued. Added hash-verified segment reinsertion into full lossless PNG timeline, reapplying protection masks to any edited frames, validating full sequence provenance, optional MP4 export and tamper rejection test. Actual diffusion and Cycles execution remain unverified.

Selected refinement packaging and timeline merge tests passed (48955514664, 48955714673). Cycles upstream dependency retry 48955514747 in progress. Added opt-in sampled binary first-hit coverage masks using native shutter times, aperture and subpixel rays; sharp mask mode retained. Regression configured; actual video diffusion remains pending. No production photorealism claim.

Coverage-mask and OIDN regression passed (48956159493, 48956159512). Standalone Cycles source build and actual 12-frame execution succeeded in 48955514747, but acceptance failed due to output dimensions. Corrected explicit --width/--height flags (upstream CLI defaults to 1024x512), PNG dimension validation, sphere winding and point light radius. Full verified MP4 acceptance pending; no photorealism parity claim.

Engine build 48956793429 failed in the XML test itself due to local triangle vertex variable shadowing the first/last XML roots, after winding assertions passed. Corrected test and added smooth normal transfer for Cycles and USD, including sphere analytic normals and per-object material grouping. OpenUSD prior run 48956793479 passed; standalone resolution retry 48956793413 still in progress at check. Actual texture support, corrected full MP4 acceptance and production visual quality remain open.

OpenUSD smooth-normal round-trip passed (48957217255). Standalone resolution retry still running at last check. Added native mesh UV and albedo/roughness/metallic maps to Cycles with portable PNG sidecars and explicit graph connections; textured sphere, normal map and environment map work remains. Added XML sidecar contract and actual Cycles color texture acceptance. USD rejects textured scenes until material network support is implemented. New CI results pending.

Standalone Cycles full 12-frame MP4 acceptance passed in 48956793413 (artifact standalone-cycles-native-animation); engine smooth-normal regression passed 48957217283; OpenUSD and OIDN passed 48957636294, 48957636306. New mesh texture workflow still running at check. Added normal-map graph and seam-aware analytic sphere UV support with strength comparison and UV tests configured. New results pending; no production photorealistic benchmark claim.

Standalone smooth-normal animation CI passed (48957217282); native UV/PBR sidecar contract passed (48957636274); OpenUSD passed 48957827678. Actual textured Cycles tests not complete at check. Added Principled random-walk subsurface scattering controls, USD loss rejection and original wax-sphere acceptance fixture; new real-render results pending. Still no production human skin quality verification, actual GPU diffusion or direct Unreal runtime test.

Native normal/sphere/subsurface contracts and OpenUSD passed (48958082178, 48958082150). Actual RGB textured Cycles run passed 48957636295. Extended actual Cycles normal test failed in 48958082203 (mean difference 1/255, threshold >2); scattering render not reached. Upstream source shows default XML state assigns nonemissive default_surface to lamps; corrected explicit unit emission shader and configured isolated direct-light image test. Environment texture transfer not yet implemented. Full Blender/Unreal-class editing and GPU video diffusion not complete.

Unified export now accepts CPU, Vulkan and standalone Cycles in the same CLI, with common settings validation, source hash check, frame count/size checks and H264 export. Cycles output retains original evaluated XML and PNG sidecars. Source-quality settings are default; unsupported Cycles temporal blur rejects explicitly. New actual backend integration test configured. Prior light fix Cycles run 48959367879 queued; OpenUSD 48959367886 passed. Complete professional UI, Unreal runtime integration and actual GPU video diffusion remain open.

Prior engine regression 48959367827 and actual pretrained depth workflow 48959688340 passed; unified Cycles run 48959688257 and engine 48959688277 still running. Added one-command multi-shot production with validated authored scene plans or optional local model responses, per-shot editable scenes, retimed motion, common export settings, contiguous cut timeline, final MP4 decode/frame verification and source hashes. Configured actual CPU acceptance for original two-shot geometry fixture. No actual model inference, advanced character quality or audio claim. Full editor, Unreal runtime and GPU video diffusion remain open.

Unified export engine run 48959688277 passed. Prior Cycles run 48959367879 confirmed actual point-light contribution (mean 19.97 vs 3.0) and RGB texture contrast, but normal-map difference 1.82 remained below >2 threshold; increased normal fixture illumination while retaining test threshold. Added optional real local eSpeak NG per-shot narration, exact 48 kHz PCM sample boundaries, silence padding, overlong speech rejection, retained WAVs and verified AAC mux. Actual narrated production regression configured, not yet verified. Full professional editor, real neural voice, GPU video diffusion and Unreal runtime remain open.

Verified narrated production and full standalone Cycles acceptance, including actual texture/normal/scattering rendering and unified export (48960333184, 48960333223). Artifacts fusion3d-video-previews and standalone-cycles-native-animation published. Added opt-in 1–4 parallel independent CPU shot renders, ordered planning/audio and deterministic assembly, task timing/overlap report, and regression requiring two overlapping CPU tasks. GPU/Cycles concurrency intentionally rejects until resource scheduling support. New parallel test pending; no measured speedup claim. Full professional editor, actual GPU video generation, environment texture bridge and direct Unreal runtime still open.

Parallel CPU rendering overlap test passed (48964302008). Added bounded cinematic storyboard camera position/target/FOV/roll/aperture/focus motion, autofocus, four point lights with animated power/position/radius, environment color and strength; retime all generated tracks, analytically reject vertical/coincident camera interpolation, test planner and actual multi-shot fixture. New CI pending. No speedup benchmark or realistic human quality claim; full UI, actual GPU diffusion and Unreal runtime remain open.

Added nativeScene shot source to production (alongside plan/prompt), preserving existing native tracks and render effects while requiring matching FPS and bounded frame count. Portable self-contained OBJ/PNG snapshot with canonical local paths, traversal rejection, byte budgets, hashes, and explicit rejection of unsupported external dependencies. Added actual mixed rig/hair and textured OBJ render/assembly regression. New CI pending; prior cinematic run 48966742514 was in progress. No direct Unreal runtime, full professional editor or actual GPU diffusion completion claim.

Cinematic camera and mixed native rig/hair plus OBJ/PNG production runs passed (48966742514, 48966981740). Added restricted self-contained GLB v2 packaging, header/chunk/BIN/view checks, URI/extension rejection, hash-preserved binary assets and original animated GLB fixture with rendered motion acceptance. New CI pending. Existing Assimp supports clip sampling but full glTF material/skin/morph fidelity, direct Unreal runtime, complete professional UI and real GPU video diffusion remain open.

Animated GLB production test passed (48971835781). Added imported float base color and optional Assimp metallic, roughness, emissive factors for static and animated resolver paths shared by CPU/Vulkan/Cycles; explicit native fields take precedence individually. Added actual static/animated GLB XML material factor and override acceptance. New CI pending. Embedded PBR images and full glTF fidelity, Unreal runtime, professional editor and real GPU video diffusion remain open.

Imported PBR factors and OIDN builds passed (48973030614, 48973030579). Added bounded embedded PNG base-color import with UV0, memory PNG decoding, per-asset cache for static/animated resolvers, imported tint and explicit scene texture override. Configured exact decoded sidecar RGB and UV acceptance for original animated/static GLB fixture. New CI pending; JPEG and other PBR maps, full production character quality, complete UI, direct Unreal integration and actual GPU diffusion remain open.

Parallelized CI into independent full engine, multi-shot production, selected-refinement and Python/editor jobs without removing existing acceptance tests. Added exact-key installed Cycles cache and broader renderer source triggers; actual cache-hit performance not yet measured. Extended real native selected-refinement acceptance to independently render nine frames, merge deterministic synthetic edits in five frames, verify protected/outside pixels and original hashes, and encode/decode the final MP4 with dimensions and frame count. Actual GPU diffusion remains unverified. Embedded PNG run 48988981718 was still in progress; OIDN 48988981715 passed. New CI structure and integration tests pending.

Embedded PNG import and OIDN tests passed (48988981718, 48988981715). Parallel engine/production/refinement and Cycles run 48989389901/48989389929 were in progress. Added UV0 embedded PNG packed metallic/roughness import using matching Assimp references, G/B scalar channel separation and RGB normal-map/normal-scale transfer, with authored overrides and per-channel cache. Added static/animated XML and exact sidecar pixel checks. New CI pending. Actual GPU diffusion, complete professional editor, full character quality and Unreal runtime remain open.
