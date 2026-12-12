# Facial expression capture
Optional local MediaPipe Face Landmarker (0.10.21) with a separately supplied official .task model. Uses 52 blendshape scores from an image or a nominal constant-frame-rate video of one consenting subject. Video input is bounded to 240 frames, requires exactly one detected face on every decoded frame, and is not identity tracking. No image or video is sent to an API. Use authorized input only. Capture produces expression scores and model hash, not a 3D face model or automatic facial rig. Explicit mapping connects scores to existing authored morph targets; only mapped tracks are changed, existing animated tracks are rejected to prevent overwrite, source file is preserved. Model output is an estimate and must be artist-reviewed. Still-image smoke workflow uses an official example, maps one score to synthetic geometry and renders a native frame. Actual model test pending. Video temporal quality and photorealistic character retargeting not verified.

python scripts/face_capture.py capture image.png face.task capture.json

python scripts/face_capture.py apply scene.json Face capture.json mapping.json edited.json

Example mapping: {"jawOpen":"open","eyeBlinkLeft":"blinkLeft"} where named morph targets already exist.
