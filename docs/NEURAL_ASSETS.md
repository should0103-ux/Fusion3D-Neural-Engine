# Optional neural image-to-3D adapter

The upstream TripoSR project (https://github.com/VAST-AI-Research/TripoSR) supports single-image mesh generation and texture baking. Fusion3D's scripts/neural_asset.py calls a separately installed local checkout with local model weights, requests OBJ and baked PNG, validates triangle and UV indices, strips external material-file references, and creates an editable normalized scene with an animated camera. It does not bundle or automatically download model code or weights. Use images you have permission to process.

Follow upstream installation instructions in an isolated Python environment; obtain its compatible config.yaml and model.ckpt locally. Then run:

```sh
python scripts/neural_asset.py input.png generated-project --checkout /path/to/TripoSR --model /path/to/weights --python /path/to/venv/bin/python --device cpu
build/FusionDocumentRender generated-project/scene.json generated-project/frames
```

CUDA is optional if available; CPU inference may be slow. Upstream reports approximately 6 GB VRAM for default settings. The adapter defaults to reduced extraction resolution 128 and a 1024 texture; actual speed, quality, memory consumption and model output orientation have not been measured. It assumes the exported asset's Y axis is up, so rotate assets manually if required. The native asset importer must support textured OBJ (Assimp build). The integration test mocks the model invocation and output contract; no real neural inference has been executed. No rig, guaranteed likeness or automatic video reconstruction is provided.

## Actual object-generation benchmark
Separate workflow triposr.yml now attempts real official MIT-licensed TripoSR weights on CPU with pinned upstream source and torchmcubes revisions. It uses an original prepared gray-background vase image (no background-removal network), 64 extraction resolution, 256 texture, software OpenGL through Xvfb, checks nonplanar geometry and texture decoding, and records the downloaded checkpoint SHA-256. The weight snapshot itself is not pinned to a specific upstream revision. The workflow must pass before claiming actual TripoSR execution. This is not a photorealistic human benchmark.
