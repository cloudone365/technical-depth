"""Narration for one chapter: python3 ../tts.py  (run inside chNN/, needs ../models/)."""
import json, os, sys, soundfile as sf
sys.path.insert(0, os.getcwd())
from script import SCENES, spoken
from kokoro_onnx import Kokoro
M = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
k = Kokoro(f"{M}/kokoro.onnx", f"{M}/voices.bin")
os.makedirs("wav", exist_ok=True); dur = {}
for sid, lines in SCENES:
    for i, line in enumerate(lines):
        f = f"wav/{sid}_{i}.wav"
        if not os.path.exists(f):
            s, sr = k.create(spoken(line), voice="am_puck", speed=1.0, lang="en-us")
            sf.write(f + ".tmp.wav", s, sr); os.rename(f + ".tmp.wav", f)
        dur[f"{sid}_{i}"] = sf.info(f).duration
json.dump(dur, open("durations.json", "w"), indent=1); print("DONE")
