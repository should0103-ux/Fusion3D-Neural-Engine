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
Limitations: explicit editable rig data is manually specified; imported clips can be played through the separate Assimp animation adapter; facial expressions need authored morph shapes. CPU path tracing uses simplified materials, not a production renderer. No AI generation yet.

## Ray traced texture maps
Materials optionally accept colorMap, roughnessMap and metallicMap with PNG paths relative to the scene file. Color maps multiply the albedo after sRGB decoding; roughness and metallic maps use the red channel and multiply the scalar parameter. Inline meshes accept one UV pair per vertex, imported meshes use UV channel zero, quads have default UVs and spheres use spherical projection. Nearest-neighbor repeat sampling is used. Maps are explicit; automatic material discovery and full PBR remain pending.

## Lighting and surface detail
Materials accept normalMap (tangent-space PNG, linear channels), normalStrength (0 to 4), and emission (nonnegative linear RGB). The primary light and optional lights array support position, power and radius. A positive radius samples a disk facing the shaded point to approximate soft shadows. Direct illumination uses a GGX-based BRDF; indirect bounces remain simplified. Emissive surfaces do not yet have explicit light sampling.

## Browser editor
Serve the repository locally using python3 -m http.server 8000 --bind 127.0.0.1, then open /editor/. The editor opens and saves native scene JSON, supports adding spheres, editing selected objects, camera lens settings, animation keyframes and timeline playback. Preview is a simplified canvas visualization; native rendering still uses FusionDocumentRender. Imported models are represented by placeholders. Static hosting mode does not start renders, and relative mesh/texture assets must be kept with the scene.

## Imported animation clips
A mesh with asset and clip (zero-based index) uses the cached Assimp animation adapter. clipSpeed, clipOffset (seconds) and loop control playback. Node transformations and weighted bone deformation are evaluated for each frame. The original test glTF fixture is assets/scenes/skinned-test.gltf. This does not automatically rig unrigged characters or convert imported skeletons into manually editable joint channels. Imported morph animation, multiple skinned instances with independent skeletons, and combining clips with explicit rig overrides are not supported yet.

## Local native render bridge
After building, run python3 editor/server.py --renderer build/FusionDocumentRender and open http://127.0.0.1:8000 on the same host. The quick MP4 button uses a bounded copy of the current scene, renders it with the native CPU engine, encodes it with FFmpeg and plays the result. Saved project settings are not reduced. The bridge is loopback-only, checks origin and a session token, limits scene size and render workload, and accepts inline geometry without external asset files or textures. Full asset and resolution support remains in the native CLI. Do not expose this development bridge as a public service. Remote phone access is not deployed.

## Shot sequence and easing
Optional shots is an ordered non-overlapping array of {start,end,camera} entries in scene seconds, end exclusive. Each camera is a complete camera object and its keyframes use local shot time. Outside shots the default camera is active. A scalar/vector key may specify interpolation: linear (default), smooth (smoothstep), or step (hold until the next key). The browser previews imported shots and edits the active camera; shot creation currently requires JSON editing.

## Optional prompt-to-scene adapter
The editor can request a bounded JSON scene plan from a separately running local llama.cpp-compatible server at http://127.0.0.1:8080/v1/chat/completions. Start the editor bridge with --model-endpoint followed by that URL and --model-name matching the served model. No hosted API is used. Model output is validated and compiled to editable spheres, boxes, cylinders, materials and motion tracks. The model is not bundled; weights, hardware and model licensing must be evaluated separately. Automated tests use a mock model response, not actual inference. See https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md. This is scene planning, not neural 3D or video diffusion.

## Advanced motion curves and precise rerendering
A key with interpolation: cubic uses Hermite interpolation. The outgoing outTangent and next key's inTangent are derivatives in value units per second, scalar or three-component vector matching the track. Default tangents are zero. Camera up and roll (radians) are animatable; for a vertical shot choose a nonparallel up vector. The browser previews these tracks; tangent editing currently requires JSON. Native CLI accepts optional firstFrame lastFrameInclusive arguments; frame indices are zero-based and filenames preserve original indices. An isolated rerender must match the corresponding full render frame byte-for-byte for a deterministic scene. CI checks this using the cinematic-motion fixture.

## Shutter and inverse kinematics
Render settings shutter (0–1 fraction of frame exposure) and temporalSteps (1–64, no greater than total samples) control deterministic temporal sampling. The renderer evaluates complete geometry, pose, camera and lighting at subframe times, accumulates linear radiance, then tone maps once. Exposure is clipped at camera shot boundaries. This is discrete temporal integration, not continuous motion-vector rendering.
Explicit rigs accept ik constraints with root and tip joint indices, target (mesh-local vector or animated track), strength (0–1 or animated), and iterations (1–128). The CCD solver preserves bone lengths for unit-scale ancestor chains and blends solved rotations into the authored pose. Unreachable targets are approximated. Pole vectors, joint angle limits, collision constraints and retargeting remain pending.

## Layered character animation
Explicit rig joints may define bindQuaternion and quaternion using normalized [w,x,y,z] values or keyframes (linear/smooth/step via shortest-path quaternion slerp). Quaternion takes precedence over Euler rotation. Optional limits has min and max Euler triples in radians relative to the bind rotation. Limits apply to authored poses, layered blending and each CCD iteration. Euler boxes are an approximation, not anatomically accurate swing-twist constraints.
Optional rig.layers is an ordered array of override layers with weight (scalar/track, 0–1), speed, offset (seconds) and channels. Each channel specifies joint index, optional mask (0–1), and translation, rotation/quaternion or scale tracks. Only listed joints are affected. Layers are evaluated before IK. Imported clip blending, additive blending, automatic retargeting and anatomical constraints remain open requirements.

## Automatic binding and camera tracking
Explicit rigs may omit weights and set autoWeights: true, with weightFalloff (1–8, default 2). Up to four nearest rest-bone segments receive normalized inverse-distance weights. The skeleton must still be supplied; this is not automatic anatomical skeleton discovery, and proximity weights may need manual correction.
Camera trackObject selects one uniquely named sphere or mesh. trackOffset shifts the look target in world space; optional followOffset places the camera relative to the animated object origin. Both offsets support tracks. autoFocus sets focus distance to target distance. Tracking uses object origin rather than deforming vertices; collision avoidance is not implemented.
## Cloth
A mesh may include cloth with pins (vertex indices), gravity, damping, stiffness, ground, wind (constant acceleration), and iterations. Simulation runs at 120 Hz in mesh-local coordinates with fixed anchors, triangle edge constraints and a flat ground plane. Subframes interpolate adjacent states. Results are deterministic but recomputed from time zero (up to 30 seconds); baking, self-collision, bending constraints, moving character attachment and realistic garments remain pending. Cloth cannot currently be combined with a rig or morphs.

The browser now previews inline triangle geometry with animated position, Euler rotation and scale, and evaluates subject-follow camera pose and autofocus. It exposes rotation, scale, camera target, roll and shutter settings. Inline mesh preview is flat shaded and does not evaluate rig or cloth deformation; use the native renderer to inspect those results.

## Smooth surfaces and dielectric transmission
Materials support smooth (boolean; default false) to interpolate area-weighted vertex normals computed from transformed, deformed mesh geometry. Use shared vertices for smooth connections and split vertices for hard edges. This does not preserve custom imported normals yet.
Transmission (0–1) and ior (1.001–3) are animatable. Ideal dielectric rays use Fresnel reflection, Snell refraction and total internal reflection, with entry tint from albedo. This is an ideal interface model, not rough transmission or volume absorption. Closed meshes require consistent outward winding; nested media, transparent direct shadows and caustic sampling are not supported.

## Environment illumination
An optional environment object supports horizon and zenith (linear RGB), strength (0–100), rotation (radians), and map (equirectangular PNG relative to scene). Gradient colors, strength and rotation are animatable. Environment light is used for background and indirect rays. PNG maps are low-dynamic-range, not HDR/EXR, and importance sampling remains pending.

## Approximate subsurface backlighting and denoising
Materials support animated subsurface (0–1), scatterColor (linear RGB channel attenuation factors, 0–1), and scatterDistance (positive scene units, at most 100). The renderer estimates thickness along backlight rays and applies exponential attenuation. This is a thin-layer backlighting approximation, not a volumetric random walk or diffusion BSSRDF. It assumes closed, isolated surfaces; overlapping geometry can give incorrect thickness.
Render denoiseRadius (0–4 pixels, default 0) enables optional linear-radiance bilateral filtering. Sharp single-time pinhole renders use primary depth, normal and albedo guides; temporal and aperture-blurred renders use color-only filtering to avoid forcing sharp guide boundaries. No AI denoiser or temporal consistency guarantee is implied. Fine texture detail may be softened.

## Hair geometry
A hair object defines strands (arrays of mesh-local 3D guide points, at least two per strand), radius (animated), tipRatio (0–1 excluding zero), sides (3–12), wind (animated displacement vector) and frequency (Hz). Position, rotation and scale accept existing transform tracks. Guide curves are swept into tapered tubes with UVs and smooth normals. Procedural wind preserves roots and is deterministic at subframes. This is not a physical strand solver, follicle generator, character attachment system, or specialized anisotropic hair BSDF. Native CLI supports the type. The editor previews guide lines (not tube shading), edits radius, wind, taper and frequency, and can render small inline grooms through the loopback bridge within its 20,000-triangle total preview budget. Larger grooms such as hair-study.json require the native CLI. Geometry limits are 20,000 guides and one million generated vertices.
