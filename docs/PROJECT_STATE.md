# Project continuity and acceptance

Goal: original realistic cinematic 3D short videos with editable geometry, characters, rigs, expressions, motion, camera, lighting, timing and frame-level control. Target reference-quality benchmark is Zack D. Films or better, not a claim of achieved parity. Do not discard requirements to claim completion. Use authorized reference media only. Do not claim that exact reconstruction or photorealism is guaranteed.

## Current foundations
Native C++ scene evaluation, ray rendering, Vulkan compute/BVH, editable materials, imported static and animated meshes, rig/morph/IK, cloth/hair foundations, camera tracks/cuts, asset reconstruction and MP4 export. The local browser editor is incomplete. See the individual docs and CI logs. A synthetic multi-shot integration benchmark is not a realistic human benchmark.

## Immediate priorities in dependency order
1. Integrated synthetic scene and Release assertion checks passed (run 48946874624).
2. One-command export passed (run 48947200807).
3. Execute real local neural inference using compatible model weights and hardware; protocol mocks do not count.
4. Integrate detailed, licensed character assets and automatic rigging, facial and speech motion; validate multi-character shots.
5. Add real neural rendering/video diffusion, preserve scene and frame-level control, expand editor, evaluate authorized reference quality and physical GPU performance.

## Blockers
No verified physical GPU, no confirmed installed neural weights, no measured real human generation, no native Android deployment. Free compute cannot be guaranteed. Open-source libraries reduce implementation cost but still need compatibility, license and regression checks.

## Verification
Check main's latest GitHub Actions result and inspect video artifacts. A commit or running CI is not a pass. Keep old failed runs visible. Update this file at meaningful milestones; keep all final requirements in ROADMAP.md.

Pretrained relative-depth inference workflow added; actual model execution remains pending until its separate CI job passes.
