#!/usr/bin/env bash
# One-time setup in a fresh workspace: Python packages + the local Kokoro voice (from GitHub releases).
set -euo pipefail
cd "$(dirname "$0")"
pip install -q --break-system-packages kokoro-onnx soundfile cairocffi numpy pillow
mkdir -p models
[ -s models/kokoro.onnx ] || curl -sL -o models/kokoro.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx
[ -s models/voices.bin ] || curl -sL -o models/voices.bin https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
which ffmpeg >/dev/null && echo "setup ok"
