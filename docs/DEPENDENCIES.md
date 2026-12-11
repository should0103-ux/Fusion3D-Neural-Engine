# Third-party components
- Assimp: https://github.com/assimp/assimp — modified BSD-3-Clause; use the installed library and preserve upstream license notices when distributing binaries. Ubuntu package: libassimp-dev. Fusion3D's adapter imports static triangle geometry and basic material colors; hierarchy, skinning, animations, UVs and textures are not imported by this adapter yet. Upstream supports additional formats; each requires separate integration tests.
- Vulkan: Khronos graphics API, loader and headers; keep component-specific notices.
- FFmpeg: video export; licensing varies with the configured build. Verify distribution obligations.
No Blender or Unreal runtime is required. No source from those engines or pretrained video models is integrated yet.
