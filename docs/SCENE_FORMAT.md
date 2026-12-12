# Editable scene format
FusionDocumentRender accepts a JSON scene and output directory. See assets/scenes/mesh-motion.json and assets/scenes/rig-motion.json.
- render: width, height, fps, frames, samples, motionSpeed.
- camera: position, target, fov (degrees), apertureRadius (world units; zero is pinhole), focusDistance (world units).
- Animate a scalar or vector using {"keys":[{"time":0,"value":...},{"time":1,"value":...}]} in strictly increasing time in seconds. Rotations are Euler radians.
- Objects: sphere, quad, mesh. Mesh accepts relative asset path or inline vertices and zero-based triangular faces. Position, rotation and scale are editable.
- Material: linear RGB albedo, metallic, roughness; all in [0,1].
- Explicit rig: parent-first joints with optional bindTranslation, bindRotation, bindScale, inverseBind (16 column-major numbers); pose translation, rotation and scale can be animated. Weights are one entry per vertex, 1–4 joint indices and corresponding nonnegative values.
- Morphs: per-vertex deltas and animated weights; applied before skinning. Explicit deformation of imported meshes currently requires one mesh part and matching vertex order.
- Lens blur is sampled with a thin-lens model and requires sufficient samples to reduce noise.
Limitations: rig data is manually specified, not automatically extracted from FBX/glTF; facial expressions need authored morph shapes. CPU path tracing uses simplified materials, not a production renderer. No AI generation yet.
