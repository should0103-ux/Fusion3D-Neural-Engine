# Reference timing and image-plane motion analysis

For original or authorized videos, use an OpenCV-enabled Python environment to run:

```sh
python scripts/reference_analysis.py reference.mp4 analysis.json
python scripts/reference_timing.py authored-scene.json analysis.json cameras.json timed-scene.json
```

The analyzer decodes video sequentially, detects candidate hard cuts from frame and histogram differences, and estimates dominant 2D affine movement using sparse optical flow, forward/backward validation and RANSAC. Its translation is expressed as fractions of frame dimensions, with scale ratio, image-plane roll and a heuristic confidence score. It returns null motion at cuts and when the estimate is unreliable. A moving subject can dominate the fit; the estimates do not identify camera pan, dolly, zoom or physical motion in 3D. Dissolves, flashes, low-texture footage and fast motion may cause errors. Frame timing assumes constant frame rate, using nominal FPS; variable-rate and fractional-rate footage should be conformed before using the timing compiler.

Review candidate cut points and provide an ordered JSON array of authored camera objects, one per shot. The timing compiler copies the shot boundaries into an editable scene document and preserves camera choices, objects and other render settings, except timeline FPS, frame count and motionSpeed. It refuses incomplete reports and incompatible FPS. This does not recover camera poses, characters, hidden geometry or textures. The original input files are unchanged. Automated tests use synthetic footage only.
