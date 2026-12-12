# Third-party components
- Assimp: https://github.com/assimp/assimp — modified BSD-3-Clause; use the installed library and preserve upstream license notices when distributing binaries. Ubuntu package: libassimp-dev. Fusion3D's adapter imports static triangle geometry and basic material colors; UV channel zero is also preserved. Hierarchy, skinning, animations and automatic material texture discovery are not imported by this adapter yet. Upstream supports additional formats; each requires separate integration tests.
- libpng: https://www.libpng.org/pub/png/libpng.html — libpng license; Ubuntu package libpng-dev. Used to decode user-selected PNG textures; RGB only, alpha is ignored. Preserve applicable notices for binary distribution.
- GLM: https://github.com/g-truc/glm — MIT or Happy Bunny license; Ubuntu package libglm-dev. Joint transformations and linear blend skinning.
- Bullet: https://github.com/bulletphysics/bullet3 — zlib license; Ubuntu package libbullet-dev. Rigid-body gravity and box collision; cloth and hair are not integrated.
- nlohmann/json: https://github.com/nlohmann/json — MIT; Ubuntu package nlohmann-json3-dev. Editable scene documents and animated settings.
- Vulkan: Khronos graphics API, loader and headers; keep component-specific notices.
- FFmpeg: video export; licensing varies with the configured build. Verify distribution obligations.
No Blender or Unreal runtime is required. No source from those engines or pretrained video models is integrated yet.

## Embree (optional)
Upstream RenderKit Embree, Apache-2.0: https://github.com/RenderKit/embree. The build can opt into its CPU triangle intersection kernels via -DFUSION3D_REQUIRE_EMBREE=ON; CI installs the system libembree-dev package. Fusion3D retains its own shading, material, camera and scene pipeline, sphere intersection and native BVH. Native BVH is the default when built without Embree and selectable per RayWorld via preferEmbree=false. No Blender or Unreal runtime is involved. The regression compares hit results and reports a small CPU traversal timing; this is not a production performance benchmark or a GPU integration.

## Engine source reuse policy
Blender's main source is GPL-2.0-or-later; standalone Cycles is Apache-2.0 according to https://www.blender.org/about/license/. Cycles is a candidate, not an integrated backend. Unreal Engine is subject to Epic's applicable EULA (https://www.unrealengine.com/eula/unrealengine); review the specific version before copying or redistributing any code. No Blender/Unreal source has been incorporated. Prefer permissively licensed standalone components and retain notices. No external Blender/Unreal runtime is required. Wan VACE Apache-2.0 model adapter is optional, unverified in real inference; see VIDEO_REFINEMENT.md.

## Open Image Denoise (optional)
Upstream RenderKit OIDN, Apache-2.0: https://github.com/RenderKit/oidn. Optional native CPU RT neural filter via C++ API, linear HDR color, optional normal/albedo guides for sharp single-time frames, color-only for motion blur and depth of field. Build with FUSION3D_REQUIRE_OIDN=ON and compatible SDK CMAKE_PREFIX_PATH. Set render.neuralDenoise=true; existing native bilateral filter remains available. Separate CI attempts upstream v2.5.1 release and tests synthetic error reduction and MP4 export. Real integration results pending. No Blender runtime required; OIDN is a standalone library, not Cycles itself. No temporal consistency guarantee.

Exact user-provided BlenderVR/blender and UnrealEngine/UnrealEngine repositories inspected; see docs/CYCLES_BRIDGE.md for findings and optional modern standalone Cycles interoperability. No entire engine fork copied. OIDN build and neural filter workflow passed (run 48952562835).

## MikkTSpace (optional)
The exact user-supplied BlenderVR/blender fork contains intern/mikktspace/mikktspace.h with the original permissive zlib-style notice. Use the independently published upstream https://github.com/mmikk/MikkTSpace pinned to 3e895b49d05ea07e4c2133156cfa94369e19e409, retaining its source notices. CMake fetches and compiles the actual C implementation when FUSION3D_REQUIRE_MIKKTSPACE=ON. The CPU document renderer uses per-corner tangent generation for UV-mapped normal-map meshes. Native fallback remains available; Vulkan and spheres use existing tangent calculation. No Unreal source copied; its MikkTSpace build file at the guessed path was not found. Actual new integration CI pending.

Optional OpenUSD usd-core==25.11 SDK used for limited USD scene export; see docs/USD_INTERCHANGE.md. No Unreal engine dependency or source redistribution. Actual SDK CI pending.

Optional MediaPipe Face Landmarker 0.10.21 local SDK and model adapter; see docs/FACE_CAPTURE.md. SDK and model distribution obligations must be checked separately. Actual inference CI pending. OpenUSD round-trip passed (48954601522).

Optional Rhubarb Lip Sync v1.13.0 release from https://github.com/DanielSWolf/rhubarb-lip-sync for phonetic mouth cues; use original upstream executable and retain included license notices if distributing. eSpeak NG is a CI fixture-only speech source. Actual speech integration CI pending. Facial model smoke passed 48954839815.
