#!/usr/bin/env python3
"""Model shoot-out report: puts two (or more) runs side by side and applies the decision rule.

Reads results/shootout/<label>/ for each label (written by scripts/model_shootout.sh):
  run*/lm/<task>/**/results_*.json   lm-evaluation-harness (GPQA Diamond, MMLU-Pro, GSM8K-Platinum, IFEval)
  run*/evalplus/**/*eval_results.json EvalPlus (HumanEval+, MBPP+)
  run*/tools.json, vision.json, needle.json, load.json   our suites
  proxy.jsonl                        tokens and answer time per request, per suite
and results/shootout/ab/ab_result.json for the blind A/B.

Accuracy is pooled over runs with a 95% Wilson interval; the difference between the first two labels
gets a two-proportion z-test. "sig" = p < 0.05.

  python3 tools/shootout_report.py qwen4-think qwen3.6-think --candidate qwen4-think \
      --out results/shootout/report.md
Decision rule (candidate vs. the other label), all must hold:
  1. blind A/B: candidate wins at least as many prompts as it loses
  2. tool calling: candidate not significantly worse
  3. every public benchmark: candidate no more than --max-drop points (default 2) below
  4. median answer time over the text suites: candidate lower
Stdlib only.
"""
import argparse
import glob
import json
import math
import pathlib
import statistics

ROOT = pathlib.Path(__file__).resolve().parent.parent / "results" / "shootout"
LM = {  # task -> (display name, metric preference)
    "gpqa_diamond_cot_zeroshot": ("GPQA Diamond", ["exact_match,flexible-extract", "exact_match,strict-match"]),
    "mmlu_pro": ("MMLU-Pro", ["exact_match,custom-extract"]),
    "gsm8k_platinum_cot_zeroshot": ("GSM8K-Platinum", ["exact_match,flexible-extract", "exact_match,strict-match"]),
    "ifeval": ("IFEval (prompt strict)", ["prompt_level_strict_acc,none"]),
}
PUBLIC = [v[0] for v in LM.values()] + ["HumanEval+", "MBPP+"]


def wilson(k, n, z=1.96):
    if not n:
        return (float("nan"),) * 2
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def ztest(k1, n1, k2, n2):
    if not n1 or not n2:
        return float("nan")
    p = (k1 + k2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    if se == 0:
        return 1.0
    z = (k1 / n1 - k2 / n2) / se
    return math.erfc(abs(z) / math.sqrt(2))


def lm_scores(d):
    out = {}
    for task, (name, metrics) in LM.items():
        k = n = 0
        for f in glob.glob(str(d / "run*" / "lm" / task / "**" / "results_*.json"), recursive=True):
            r = json.load(open(f))
            res = r.get("results", {}).get(task, {})
            m = next((x for x in metrics if x in res), None)
            if m is None:
                continue
            ns = r.get("n-samples", {})
            cnt = (ns.get(task, {}).get("effective") or
                   sum(v.get("effective", 0) for t, v in ns.items() if t.startswith(task + "_") or t == task))
            if not cnt:
                continue
            k += round(res[m] * cnt)
            n += cnt
        if n:
            out[name] = (k, n)
    return out


def evalplus_scores(d):
    out = {}
    for ds, name in (("humaneval", "HumanEval+"), ("mbpp", "MBPP+")):
        k = n = 0
        for f in glob.glob(str(d / "run*" / "evalplus" / ds / "*eval_results.json")):
            ev = json.load(open(f)).get("eval", {})
            for task_id, res in ev.items():
                r0 = res[0] if isinstance(res, list) else res
                n += 1
                k += r0.get("base_status") == "pass" and r0.get("plus_status") == "pass"
        if n:
            out[name] = (k, n)
    return out


def own_scores(d):
    out = {}
    for suite, name in (("tools", "Tool calling"), ("vision", "Vision"), ("needle", "Needle (long context)")):
        k = n = 0
        for f in glob.glob(str(d / "run*" / f"{suite}.json")):
            r = json.load(open(f))
            k += r["correct"]
            n += r["n"]
        if n:
            out[name] = (k, n)
    return out


def proxy_stats(d):
    f = d / "proxy.jsonl"
    if not f.exists():
        return {}
    rows = [json.loads(l) for l in open(f) if l.strip()]
    by = {}
    for r in rows:
        if r.get("status") == 200:
            by.setdefault(r["suite"], []).append(r)
    out = {}
    for s, rs in by.items():
        ct = sum(r["completion_tokens"] for r in rs)
        out[s] = {"requests": len(rs), "median_s": statistics.median(r["seconds"] for r in rs),
                  "mean_out_tokens": ct / len(rs),
                  "reasoning_share": sum(r["reasoning_tokens"] for r in rs) / ct if ct else 0}
    return out


def load_stats(d):
    fs = sorted(glob.glob(str(d / "run*" / "load.json")))
    return json.load(open(fs[-1]))["levels"] if fs else []


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("labels", nargs="+")
    ap.add_argument("--candidate", help="label being considered as the replacement (rule is applied to it)")
    ap.add_argument("--max-drop", type=float, default=2.0, help="points a public benchmark may drop")
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--out")
    a = ap.parse_args()
    root = pathlib.Path(a.root)
    data = {}
    for lb in a.labels:
        d = root / lb
        sc = {**lm_scores(d), **evalplus_scores(d), **own_scores(d)}
        data[lb] = {"scores": sc, "proxy": proxy_stats(d), "load": load_stats(d)}
    L = a.labels
    md = [f"# Model shoot-out: {' vs '.join(L)}", ""]
    md += ["## Accuracy (pooled over runs, 95% interval)", "",
           "| Test | " + " | ".join(L) + (" | Δ (pts) | p |" if len(L) == 2 else " |"),
           "|---|" + "---|" * len(L) + ("---|---|" if len(L) == 2 else "")]
    names = []
    for lb in L:
        for k in data[lb]["scores"]:
            if k not in names:
                names.append(k)
    deltas = {}
    for nm in names:
        cells = []
        for lb in L:
            if nm in data[lb]["scores"]:
                k, n = data[lb]["scores"][nm]
                lo, hi = wilson(k, n)
                cells.append(f"{100*k/n:.1f}% ({100*lo:.0f}–{100*hi:.0f}) n={n}")
            else:
                cells.append("—")
        row = f"| {nm} | " + " | ".join(cells)
        if len(L) == 2 and all(nm in data[lb]["scores"] for lb in L):
            (k1, n1), (k2, n2) = data[L[0]]["scores"][nm], data[L[1]]["scores"][nm]
            dlt = 100 * (k1 / n1 - k2 / n2)
            p = ztest(k1, n1, k2, n2)
            deltas[nm] = (dlt, p)
            row += f" | {dlt:+.1f} | {p:.3f}{' sig' if p < 0.05 else ''} |"
        elif len(L) == 2:
            row += " | — | — |"
        else:
            row += " |"
        md.append(row)
    md += ["", f"Δ = {L[0]} minus {L[1]}." if len(L) == 2 else "", "",
           "## Cost and speed per suite (from the settings proxy)", "",
           "| Suite | " + " | ".join(f"{lb}: median s · out tok · reasoning" for lb in L) + " |",
           "|---|" + "---|" * len(L)]
    suites = sorted({s for lb in L for s in data[lb]["proxy"]})
    for s in suites:
        cells = []
        for lb in L:
            p = data[lb]["proxy"].get(s)
            cells.append(f"{p['median_s']:.1f} s · {p['mean_out_tokens']:.0f} · {100*p['reasoning_share']:.0f}%" if p else "—")
        md.append(f"| {s} | " + " | ".join(cells) + " |")
    md += ["", "## Load (thinking off, fixed 256-token answers)", "",
           "| Users | " + " | ".join(f"{lb}: TTFT p50 / p95 · tok/s per user · total tok/s" for lb in L) + " |",
           "|---|" + "---|" * len(L)]
    lv = sorted({x["users"] for lb in L for x in data[lb]["load"]})
    for u in lv:
        cells = []
        for lb in L:
            x = next((y for y in data[lb]["load"] if y["users"] == u), None)
            cells.append(f"{x['ttft_p50']:.2f} / {x['ttft_p95']:.2f} s · {x['decode_tps_p50']:.0f} · {x['total_tps']:.0f}" if x else "—")
        md.append(f"| {u} | " + " | ".join(cells) + " |")
    ab = root / "ab" / "ab_result.json"
    abr = json.load(open(ab)) if ab.exists() else None
    if abr:
        md += ["", "## Blind A/B on your prompts", "",
               ", ".join(f"{k}: {v} wins" for k, v in abr["wins"].items()) +
               f", {abr['ties']} ties, {abr['unscored']} unscored · sign test p = {abr['p_value']:.3f}"]
    if a.candidate and len(L) == 2:
        c = a.candidate
        o = L[1] if c == L[0] else L[0]
        sign = 1 if c == L[0] else -1
        md += ["", f"## Decision: switch to {c}?", ""]
        checks = []
        if abr and c in abr["wins"] and o in abr["wins"]:
            checks.append(("Blind A/B: wins ≥ losses", abr["wins"][c] >= abr["wins"][o],
                           f"{abr['wins'][c]} vs {abr['wins'][o]}"))
        else:
            checks.append(("Blind A/B: wins ≥ losses", None, "not scored yet"))
        if "Tool calling" in deltas:
            dlt, p = deltas["Tool calling"]
            worse = sign * dlt < 0 and p < 0.05
            checks.append(("Tool calling not significantly worse", not worse, f"Δ {sign*dlt:+.1f} pts, p={p:.3f}"))
        for nm in PUBLIC:
            if nm in deltas:
                dlt = sign * deltas[nm][0]
                checks.append((f"{nm} within {a.max_drop:g} pts", round(dlt, 1) >= -a.max_drop, f"Δ {dlt:+.1f} pts"))
        text = [s for s in suites if s not in ("vision", "load")]

        def med(lb):
            v = [data[lb]["proxy"][s]["median_s"] for s in text if s in data[lb]["proxy"]]
            return statistics.median(v) if v else None
        mc, mo = med(c), med(o)
        checks.append(("Median answer time lower", (mc < mo) if mc and mo else None,
                       f"{mc:.1f} s vs {mo:.1f} s" if mc and mo else "no proxy data"))
        md += ["| Check | Result | Detail |", "|---|---|---|"]
        for nm, ok, det in checks:
            md.append(f"| {nm} | {'PASS' if ok else 'FAIL' if ok is False else 'pending'} | {det} |")
        verdict = ("SWITCH" if all(x[1] for x in checks) else
                   "KEEP the current model" if any(x[1] is False for x in checks) else "PENDING (finish the missing checks)")
        md += ["", f"**Verdict: {verdict}**"]
    text_out = "\n".join(md)
    print(text_out)
    if a.out:
        pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        pathlib.Path(a.out).write_text(text_out + "\n")


if __name__ == "__main__":
    main()
