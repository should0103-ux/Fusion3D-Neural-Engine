#!/usr/bin/env bash
set -euo pipefail
build="${1:-build}"
frames="$(mktemp -d)"
trap 'rm -rf "$frames"' EXIT
"$build/FusionSequence" "$frames"
ffmpeg -hide_banner -loglevel error -n -framerate 24 -i "$frames/frame%04d.ppm" -c:v libx264 -pix_fmt yuv420p "${2:-fusion-preview.mp4}"
