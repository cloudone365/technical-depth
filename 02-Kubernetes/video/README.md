# Chapter videos · 02-Kubernetes

Narrated explainer videos, one per chapter: animated diagrams, simulated terminal walkthroughs of each lab task, and a voice-over with burnt-in captions. 1920×1080, 30 fps, H.264 + AAC. Videos are **not** committed (`*.mp4` is ignored); only the source that makes them.

`ch01/` is the reference chapter, already approved: copy its structure and look for every new chapter.

## Layout

| Path | What it is |
|---|---|
| `setup.sh` | one-time: pip packages + the local Kokoro voice model (downloaded from GitHub releases into `models/`) |
| `tts.py` | narration: one WAV per caption line, voice **am_puck**, speed 1.0 → `wav/`, `durations.json` |
| `build.sh <out.mp4>` | renders every scene (two jobs in parallel), builds the voice track, joins everything |
| `chNN/script.py` | `SCENES` (scene id → list of caption lines) and `SAY` (pronunciation fixes) |
| `chNN/render.py` | the drawing code: shared helpers + one draw function per scene, and `TERMS` for terminal scenes |

## Make a chapter

```bash
cd 02-Kubernetes/video
./setup.sh
cp -r ch01 ch02 && cd ch02          # then rewrite script.py + render.py for the chapter
python3 ../tts.py                   # ~1.6x real time on 2 CPUs
python3 render.py still <scene> <seconds> /tmp/x.png   # check the busiest moments first
../build.sh ch02-etcd-database-deep-dive.mp4
```

In `render.py` change the header string (`02-Kubernetes · Chapter 01 · …`), `DRAW`, `SECTION`, `TERMS`, and the scene functions. `timeline()` reads `durations.json`, so animations are keyed to the start time of each caption line (`c[i][0]`).

## Structure of every video (follow ch01)

1. **Title**: module/part label, "Chapter NN", title, chips (time, risk, clusters, hardware), one small visual of what the chapter does.
2. **The big idea** in plain language, with an **analogy**.
3. **Concept scenes** from the chapter's HLD/LLD: diagrams that build up in sync with the narration (boxes appear on the cue, arrows grow, a dot flows along them).
4. **Lab intro**: the tasks as cards, each with a where-badge (▶ dgx-spark-1 or ▶ MacBook).
5. **One terminal scene per task** (or two small tasks together): window titled with the host and folder exactly as the chapter's `# ▶` line, 🟦 Run / 🟩 Expected markers, commands typed out, expected output from the chapter, and a **"What each command does"** panel on the right.
6. **Wrap-up**: "If something's off", a ✓ checklist, and the next chapter.

Aim for 5–8 minutes. 1–2 short sentences per caption line.

## Rules learned on ch01 (keep these)

- **Abbreviations: write them normally** (API, GPU, CPU, DGX, LLM, HTTPS, SQLite, GB10, PVC, RBAC, NVMe). The voice reads capital letters correctly. **Never** space letters out ("A P I" is read as the word "a"). Put a word in `SAY` only when its phonemes are wrong; check with
  `python3 -c "from kokoro_onnx import Kokoro; k=Kokoro('../models/kokoro.onnx','../models/voices.bin'); print(k.tokenizer.phonemize('etcd','en-us'))"`.
  Known fixes: etcd→et-see-dee, kubectl→cube control, kubelet→cube-let, containerd→container-D, crictl→C.R.I. control, readyz→ready-zee, runc→run-C, nvidia-smi→NVIDIA S.M.I., N/A→N.A., GiB→gibibytes, port numbers spelled as spoken ("sixty-four forty-three").
- Write **ARM64** in captions and on-screen text, not aarch64/arm64. Keep `aarch64` only inside real command output.
- Terminal output comes from the chapter's Expected blocks. Where the chapter shows none, write realistic lines and use `…` for machine-specific values (IDs, UUIDs, ages). Never invent version numbers the chapter doesn't state.
- Lab facts: dgx-spark-1 192.168.0.100, user dgxadmin, contexts spark-root / dev-lab / dev-llms, one Spark only.
- Before the full render, render stills of the busiest frames and look for overlapping text and arrows crossing labels.
- No personal data (names, addresses, account numbers) in scripts or frames.
