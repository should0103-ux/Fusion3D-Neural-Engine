# Dialogue and editable lip-sync workflow

Use a character mesh with authored, named mouth morph targets. Map the Rhubarb A–H/X shapes to those names using a JSON object, e.g. {"D":"open","F":"round"}. Unmapped cues are neutral.

1. Install an appropriate release of the optional upstream Rhubarb Lip Sync executable (https://github.com/DanielSWolf/rhubarb-lip-sync).
2. Run python3 scripts/dialogue.py scene.json Face map.json dialogue-scene.json --audio narration.wav . The default phonetic recognizer is language-independent in design, but accuracy for Hindi or any other language is not guaranteed. For existing cue JSON use --cues cues.json instead. Optional --offset and --fade control alignment and transition time.
3. Render dialogue-scene.json with FusionDocumentRender and encode the frames at the document's FPS.
4. Run python3 scripts/mux-dialogue.py silent.mp4 narration.wav final.mp4 . This pads short audio with silence and trims longer audio to the video duration. Align audio separately if a nonzero cue offset is used.

Morph tracks remain editable and non-mouth morphs are preserved. The converter replaces only explicitly mapped weights, creates a new project file, and never overwrites the input. Audio recognition requires the separately installed executable; no model is bundled. Tests use synthetic cues. This is not a face generator, automatic facial rig, speech synthesis, or a verified photorealistic speech model.
