#!/usr/bin/env bash
# Usage (inside chNN/):  ../build.sh <output.mp4>
# Needs: render.py (with SCENE_ORDER implied by script.SCENES) + durations.json from ../tts.py
set -euo pipefail
OUT=${1:?output name}
mkdir -p scenes
IDS=$(python3 -c "from script import SCENES; print(' '.join(s for s,_ in SCENES))")
set -- $IDS; HALF=$(( ($# + 1) / 2 ))
A=$(echo $IDS | cut -d' ' -f1-$HALF); B=$(echo $IDS | cut -d' ' -f$((HALF+1))-)
python3 render.py scene $A & P1=$!
[ -n "$B" ] && python3 render.py scene $B
wait $P1
: > list.txt; for s in $IDS; do echo "file 'scenes/$s.mp4'" >> list.txt; done
python3 - <<'PY'
import numpy as np, soundfile as sf, render as r
sc, tot = r.timeline(); SR = 24000; parts = []
for s in sc:
    n = int(round(s['dur'] * r.FPS)); buf = np.zeros(int(round(n / r.FPS * SR)), dtype=np.float32)
    for i, (st, d) in enumerate(s['cues']):
        a, _ = sf.read(f"wav/{s['id']}_{i}.wav", dtype='float32'); k = int(st * SR); buf[k:k + len(a)] = a[:len(buf) - k]
    parts.append(buf)
sf.write('voice.wav', np.concatenate(parts), SR)
PY
ffmpeg -y -loglevel error -f concat -safe 0 -i list.txt -c copy v.mp4
ffmpeg -y -loglevel error -i v.mp4 -i voice.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 160k -shortest -movflags +faststart "$OUT"
ffprobe -v error -show_entries format=duration -of default=nw=1 "$OUT"
