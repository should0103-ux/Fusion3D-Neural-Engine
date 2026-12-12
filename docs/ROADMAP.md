# Fusion3D
Independent C++/Vulkan engine; no Blender or Unreal runtime dependency.
48-hour goal: limited testable prototype, not production parity.
## Required long-term capabilities
- Core, GPU memory, geometry, mesh editing, AI assets, textures, materials, human generation
- Rigging, motion, facial animation, lip sync, physics, cloth, hair
- Cameras, lighting, ray tracing, neural rendering, video diffusion
- Persistent world memory, reference analysis, timeline, quality verification, export
## Acceptance
Each module requires automated tests and documented limitations. Photorealism and reference similarity require visual benchmarks. Pretrained models and GPU availability are separate dependencies; no guarantee of zero compute cost.

## Final acceptance gates — not satisfied by prototype tests alone
- Motion: editable per-frame positions, rotations, scales, skeleton poses, facial expression and timing; custom curves, clip blending, IK, retargeting, constraints and reversible editing; verify complex multi-character shots without unwanted drift or discontinuities.
- Camera: editable arbitrary 3D paths, orbit, pan, tilt, roll, dolly, zoom, close-ups, cuts, focus and depth of field; motion blur, tracking, collision handling and exact-frame rerendering; verify a multi-shot cinematic sequence and continuity.
- Quality: representative original scenes with detailed humans, cloth, hair, skin, realistic illumination and consistent assets. Compare with authorized reference material using visual review and objective measurements where meaningful. Do not label the engine production-ready or claim superiority before passing these benchmarks.
- Generative controls: editable output geometry, rigs and camera tracks rather than only flattened generated video. Verify real model inference separately from protocol mocks.
- Delivery: benchmark render speed, memory, available hardware, video export and editing workflow on supported devices. Unverified features remain open requirements; no performance or quality guarantee before testing.

Calibrated silhouette visual hull is an initial image-to-mesh milestone; neural reconstruction and real reference evaluation remain open.

Optional local TripoSR adapter is implemented; model weights, real inference and quality benchmarks remain unverified.

Reference analysis: candidate hard cuts, approximate 2D dominant motion and authored camera timing import are implemented; actual 3D pose recovery and video-to-geometry are pending.

Calibrated known-landmark PnP camera recovery and editable pose tracks are implemented. Uncalibrated structure-from-motion, moving-object separation and real reference benchmarks are pending.

Calibrated two-view sparse structure from motion is implemented. Metric scale, dense meshing, multiview bundle adjustment and real footage validation remain pending.

Rectified stereo dense depth and textured surface meshing are implemented for known-baseline image pairs; integration with arbitrary SfM views and hidden geometry recovery remain open.

Vulkan compute preview is implemented; physical GPU performance and full GPU path tracing remain open.

Vulkan stochastic multi-sample and multi-bounce rendering foundation implemented; optimized GPU acceleration structures and CPU feature parity are pending.

CPU-built stackless Vulkan BVH traversal implemented with brute-force comparison; GPU-side builds/refit and physical hardware benchmarks remain pending.

Vulkan multi-light shading and ideal dielectric transmission implemented; advanced material transport, production character quality and physical GPU benchmarks remain pending.

CI now runs independent Python/editor checks in a separate parallel job, and Release C++ regression tests explicitly enable assertions. The integrated three-shot synthetic scene combines two rigs, attached hair, glass, camera cuts and lighting in both native backends, with isolated CPU frame equality checks. This is a functional integration benchmark, not a human realism benchmark. Pretrained inference and physical GPU validation remain blocking acceptance gates.

A unified local scene-to-MP4 export CLI with source preservation, encoder verification and reporting is implemented. Its integration test is pending.

Actual pretrained monocular relative-depth inference passed (run 48947808790). A unified image-to-editable-surface-to-MP4 command is implemented; native render verification pending. Complete 3D object generation remains a separate acceptance gate.

Actual neural depth surface video export passed in both native backends (run 48948030473). Separate real TripoSR object benchmark configured; its result is pending.

19-joint landmark-driven humanoid binding added with native automatic weighting. This requires supplied mesh-local landmarks and is not fully automatic human rig discovery.

Optional neural pose candidate detection added (33 estimated points to 19 named joints); actual model test and mesh alignment remain pending.

Pose-to-mesh similarity alignment with supplied noncoplanar correspondences, residual rejection, proper rotation and editable binding implemented. Automatic correspondence detection and neutral pose fitting still open.

Real TripoSR textured object generation verified (run 48951616201). Optional masked video diffusion adapter implemented using Wan VACE; actual inference, quality and 3D-consistent integration remain open. No original acceptance gates removed.

Facial expression capture via MediaPipe and editable explicit morph mapping implemented; existing authored facial morphs required. Real model smoke test pending; complete facial rig creation, accurate performance capture and high-quality character generation remain open.

Actual face blendshape inference and native mapped-morph render passed (48954839815). Actual speech-to-editable-viseme CI configured with Rhubarb and original synthesized voice; results pending. Production facial animation quality and full realistic character rig remain open.

Native object-selection binary mask export added for neural video refinement, with first-visible-surface occlusion and frame-index matching. Anti-aliased/blurred/transmitted masks and actual video model inference remain open. Source geometry preserved.

## Fixed scope and tracking
The user's full original ambition includes using Blender technology, licensed Unreal Engine integration and AI video generation while retaining an independent editable native core. Direct Blender application and Unreal runtime integration remain required and are not satisfied by standalone Cycles or USD alone. No original quality, editing, generative or delivery gate is removed. Track progress using docs/PROGRESS.md and docs/progress.json; do not change the rubric or claim comparative quality without acceptance evidence.
