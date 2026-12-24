# Explainer videos · 03-DeepSeek

Narrated explainers made with the toolkit in `02-Kubernetes/video` (Kokoro voice **am_puck**, cairo drawings, ffmpeg). Videos are **not** committed; only the source that makes them.

| Folder | Video |
|---|---|
| `shootout/` | Model shoot-out: Qwen3.6 vs Qwen4 on the DGX Spark (`lab/shootout/`) |

```bash
cd 03-DeepSeek/video/shootout
../../../02-Kubernetes/video/setup.sh          # once: packages + voice model
python3 ../../../02-Kubernetes/video/tts.py     # narration → wav/, durations.json
python3 stills_tool.py acc:1 rule:1             # look at the busiest frames first
../../../02-Kubernetes/video/build.sh shootout-qwen36-vs-qwen4.mp4
```
