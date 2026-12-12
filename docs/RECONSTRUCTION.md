# Calibrated silhouette reconstruction

FusionVisualHull builds editable triangular OBJ geometry by carving a voxel grid using the intersection of calibrated orthographic foreground masks. It does not use an external 3D application or neural inference.

Manifest: min and max world-space corners; resolution (4–96 cells per axis); views (2–16). Each view contains a relative PNG mask, center (world point projected to image center), unit orthogonal right and up vectors, spanX and spanY (world-space image extents), optional threshold (1–255, default 128). White opaque pixels are foreground; black or transparent pixels are background. At least two nonparallel viewing directions are required. The bounds and calibration must enclose and align the subject.

Run FusionVisualHull manifest.json reconstructed.obj, then use the OBJ as a mesh asset in a Fusion3D scene. Output must not already exist. The original masks remain unchanged.

The result is a voxel-surface visual hull with shared vertices and outward-facing triangles. Hidden concavities, textures, accurate anatomy, camera estimation, single-image reconstruction, segmentation and temporal reconstruction are not solved. The synthetic ellipsoid fixture tests multiple mask input, OBJ import and animated rendering. Real photographic validation remains pending.
