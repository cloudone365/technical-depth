import json, math, os, subprocess, sys
import cairocffi as cairo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from script import SCENES

W, H, FPS = 1920, 1080, 30
LEAD, GAP, TAIL, FADE = 0.7, 0.45, 1.0, 0.35
SANS, MONO = "Inter", "DejaVu Sans Mono"

BG = (0.051, 0.067, 0.090)
PANEL = (0.086, 0.106, 0.133)
LINE = (0.188, 0.212, 0.239)
TXT = (0.902, 0.929, 0.953)
MUT = (0.545, 0.580, 0.620)
BLUE = (0.122, 0.435, 0.922)
TEAL = (0.055, 0.486, 0.525)
GREEN = (0.463, 0.725, 0.0)
PURP = (0.510, 0.314, 0.875)
AMBER = (0.749, 0.529, 0.0)
GRAY = (0.341, 0.376, 0.416)
RED = (0.855, 0.212, 0.200)
SPARKC = (0.463, 0.725, 0.0)   # terminal label colour for the Spark
MACC = (0.35, 0.62, 1.0)       # ... for the MacBook

def hexa(c, a=1.0): return (*c, a)

# ---------- timing ----------
def load_durations():
    try:
        return json.load(open("durations.json"))
    except Exception:
        return {}

def timeline():
    d = load_durations()
    out, g = [], 0.0
    for sid, lines in SCENES:
        t = LEAD; cues = []
        for i, s in enumerate(lines):
            dur = d.get(f"{sid}_{i}", len(s) / 15.0)
            cues.append((t, dur)); t += dur + GAP
        total = t - GAP + TAIL
        out.append(dict(id=sid, lines=lines, cues=cues, dur=total, start=g)); g += total
    return out, g

# ---------- drawing helpers ----------
def ease(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def ap(t, t0, d=0.45): return ease((t - t0) / d)

def font(ctx, size, bold=False, mono=False):
    ctx.select_font_face(MONO if mono else SANS, cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)

def tw(ctx, s): return ctx.text_extents(s)[4]

def text(ctx, x, y, s, size=26, col=TXT, a=1.0, bold=False, mono=False, align="l"):
    font(ctx, size, bold, mono)
    w = tw(ctx, s)
    if align == "c": x -= w / 2
    elif align == "r": x -= w
    ctx.set_source_rgba(*col, a); ctx.move_to(x, y); ctx.show_text(s)
    return w

def wrap(ctx, s, maxw, size, bold=False, mono=False):
    font(ctx, size, bold, mono)
    words, lines, cur = s.split(" "), [], ""
    for w in words:
        nxt = (cur + " " + w).strip()
        if tw(ctx, nxt) <= maxw or not cur: cur = nxt
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines

def para(ctx, x, y, s, maxw, size=24, col=TXT, a=1.0, lh=1.35, bold=False, mono=False, align="l"):
    for i, ln in enumerate(wrap(ctx, s, maxw, size, bold, mono)):
        text(ctx, x, y + i * size * lh, ln, size, col, a, bold, mono, align)
    return len(wrap(ctx, s, maxw, size, bold, mono))

def rrect(ctx, x, y, w, h, r=14):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0); ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi); ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()

def box(ctx, x, y, w, h, fill, a=1.0, stroke=None, r=14, lw=2, dash=None, fa=None):
    rrect(ctx, x, y, w, h, r)
    ctx.set_source_rgba(*fill, (fa if fa is not None else 1.0) * a); ctx.fill_preserve()
    if stroke:
        ctx.set_source_rgba(*stroke, a); ctx.set_line_width(lw)
        if dash: ctx.set_dash(dash)
        ctx.stroke(); ctx.set_dash([])
    else: ctx.new_path()

def node(ctx, x, y, w, h, col, title, sub=None, a=1.0, t=0, t0=0):
    if a <= 0: return
    dy = (1 - a) * 14
    box(ctx, x, y + dy, w, h, col, a, stroke=tuple(min(1, c * 1.35 + .05) for c in col), lw=2)
    fc = (0, 0, 0) if col == GREEN else (1, 1, 1)
    if sub:
        text(ctx, x + w / 2, y + dy + h / 2 - 4, title, 24, fc, a, bold=True, align="c")
        text(ctx, x + w / 2, y + dy + h / 2 + 26, sub, 18, fc, a * .85, mono=True, align="c")
    else:
        text(ctx, x + w / 2, y + dy + h / 2 + 9, title, 24, fc, a, bold=True, align="c")

def group(ctx, x, y, w, h, label, a=1.0, col=LINE, dash=None, fill=PANEL, bottom=False):
    if a <= 0: return
    box(ctx, x, y, w, h, fill, a, stroke=col, lw=2, dash=dash, fa=.7)
    text(ctx, x + 18, y + h - 16 if bottom else y + 30, label, 19, MUT, a, mono=True)

def polyline_len(pts):
    return [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]

def point_on(pts, f):
    seg = polyline_len(pts); L = sum(seg); d = f * L
    for i, s in enumerate(seg):
        if d <= s or i == len(seg) - 1:
            k = d / s if s else 0
            return (pts[i][0] + (pts[i + 1][0] - pts[i][0]) * k, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * k)
        d -= s

def arrow(ctx, pts, col=MUT, a=1.0, t=0, t0=0, label=None, lpos=None, dash=None, both=False, flow=True, lw=3):
    """Draws the polyline growing from t0, then a dot flowing along it."""
    if a <= 0 and t < t0: return
    grow = ease((t - t0) / 0.6)
    if grow <= 0: return
    seg = polyline_len(pts); L = sum(seg); d = grow * L
    ctx.set_source_rgba(*col, 0.95); ctx.set_line_width(lw)
    if dash: ctx.set_dash(dash)
    ctx.move_to(*pts[0]); rem = d
    for i, s in enumerate(seg):
        if rem >= s: ctx.line_to(*pts[i + 1]); rem -= s
        else:
            k = rem / s if s else 0
            ctx.line_to(pts[i][0] + (pts[i + 1][0] - pts[i][0]) * k, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * k); break
    ctx.stroke(); ctx.set_dash([])
    def head(p, q):
        ang = math.atan2(p[1] - q[1], p[0] - q[0]); s = 14
        ctx.move_to(*p)
        ctx.line_to(p[0] - s * math.cos(ang - .45), p[1] - s * math.sin(ang - .45))
        ctx.line_to(p[0] - s * math.cos(ang + .45), p[1] - s * math.sin(ang + .45))
        ctx.close_path(); ctx.set_source_rgba(*col, 1); ctx.fill()
    if grow >= 1:
        head(pts[-1], pts[-2])
        if both: head(pts[0], pts[1])
        if flow:
            f = ((t - t0 - 0.6) / 1.8) % 1.0
            px, py = point_on(pts, f)
            ctx.arc(px, py, 6, 0, 2 * math.pi); ctx.set_source_rgba(1, 1, 1, 0.9); ctx.fill()
    if label and grow > 0.5:
        la = ease((grow - .5) * 2)
        lx, ly = lpos if lpos else point_on(pts, .5)
        font(ctx, 17, mono=True); w = tw(ctx, label)
        box(ctx, lx - w / 2 - 8, ly - 17, w + 16, 26, BG, la, r=6, fa=.92)
        text(ctx, lx, ly + 2, label, 17, col if col != MUT else TXT, la, mono=True, align="c")

def check(ctx, x, y, col=GREEN, a=1.0, s=22):
    ctx.set_source_rgba(*col, a); ctx.set_line_width(4)
    ctx.move_to(x, y + s * .55); ctx.line_to(x + s * .38, y + s * .9); ctx.line_to(x + s, y + s * .1); ctx.stroke()

def square(ctx, x, y, col, s=22, a=1.0):
    box(ctx, x, y, s, s, col, a, r=4)


def where_badge(ctx, x, y, where, a=1.0, size=22):
    col = SPARKC if where == "spark" else MACC
    s = "▶ dgx-spark-1" if where == "spark" else "▶ MacBook"
    font(ctx, size, bold=True, mono=True); w = tw(ctx, s) + 24
    box(ctx, x, y, w, size + 18, col, a, fa=.18, stroke=col, r=8)
    text(ctx, x + 12, y + size + 3, s, size, col, a, bold=True, mono=True)
    return w


# ---------- terminal scenes ----------
def term_style(line):
    if line.startswith("[PASS]"): return GREEN
    if line.startswith("[WARN]"): return AMBER
    if line.startswith("[FAIL]"): return RED
    if line.startswith("[....]") or line.startswith("#") or line.startswith("…"): return MUT
    return (0.80, 0.83, 0.87)



# ---------- shoot-out scenes ----------
Q36 = (0.200, 0.549, 0.929)   # #338ced  validated dark-mode slot 1
Q4 = (0.906, 0.400, 0.141)    # #e76624  validated dark-mode slot 2
WHITE = (1, 1, 1)

def chip(ctx, x, y, s, col, a=1.0, size=24):
    font(ctx, size, bold=True); w = tw(ctx, s) + 40
    box(ctx, x, y, w, 52, col, a, fa=.22, stroke=col, r=26)
    text(ctx, x + 20, y + 35, s, size, TXT, a, bold=True)
    return w

def model_card(ctx, x, y, w, h, col, name, role, a):
    if a <= 0: return
    dy = (1 - a) * 14
    box(ctx, x, y + dy, w, h, PANEL, a, stroke=col, lw=3)
    box(ctx, x, y + dy, w, 70, col, a, fa=.9, r=14)
    text(ctx, x + 28, y + dy + 47, name, 32, WHITE, a, bold=True)
    para(ctx, x + 28, y + dy + 120, role, w - 56, 24, TXT, a)

def sc_title(ctx, t, c):
    a = ap(t, .2, .8)
    text(ctx, 140, 260, "03-DEEPSEEK  ·  LAB  ·  MODEL SHOOT-OUT", 24, GREEN, a, bold=True)
    text(ctx, 140, 365, "Qwen3.6  vs  Qwen4", 96, TXT, a, bold=True)
    text(ctx, 140, 440, "Which model should run the fast lane?", 44, MUT, ap(t, .6, .8))
    x = 140
    for i, (s, col) in enumerate([("35B-A3B · NVFP4 · vLLM", BLUE), ("8 kinds of test", TEAL),
                                  ("1 decision rule, written first", PURP), ("dgx-spark-1 · GB10 · 128 GB unified", GREEN)]):
        x += chip(ctx, x, 490, s, col, ap(t, 1.0 + i * .2)) + 18
    t1 = c[1][0]
    model_card(ctx, 140, 610, 700, 230, Q36, "Qwen3.6-35B-A3B", "today: the model behind fast and smart (vllm-next)", ap(t, t1 + .3))
    model_card(ctx, 1080, 610, 700, 230, Q4, "Qwen4-35B-A3B", "the candidate: newer, thinks less, reads text and images", ap(t, t1 + .9))
    b = ap(t, t1 + 1.6)
    text(ctx, 960, 745, "?", 90, AMBER, b, bold=True, align="c")

def sc_why(ctx, t, c):
    cu = [x[0] for x in c]
    b = ap(t, cu[0] + .2)
    box(ctx, 120, 130, 800, 360, PANEL, b, stroke=LINE)
    text(ctx, 160, 195, "Spec sheet  ·  the model card", 32, MUT, b, bold=True)
    for i, s in enumerate(["scores from other machines", "other settings", "other kinds of questions"]):
        k = ap(t, cu[0] + .8 + i * .6)
        text(ctx, 170, 265 + i * 60, "✗", 30, RED, k, bold=True); text(ctx, 215, 265 + i * 60, s, 28, TXT, k)
    b = ap(t, cu[1])
    box(ctx, 1000, 130, 800, 360, PANEL, b, stroke=GREEN)
    text(ctx, 1040, 195, "Test drive  ·  your own roads", 32, GREEN, b, bold=True)
    for i, s in enumerate(["your hardware: one DGX Spark", "the same settings for both", "prompts from your own work"]):
        k = ap(t, cu[1] + .8 + i * .6)
        check(ctx, 1045, 243 + i * 60, GREEN, k); text(ctx, 1090, 265 + i * 60, s, 28, TXT, k)
    b = ap(t, cu[2])
    box(ctx, 120, 540, 1680, 140, (0.06, 0.12, 0.2), b, stroke=BLUE, lw=3)
    text(ctx, 160, 600, "The shoot-out = both", 34, TXT, b, bold=True)
    text(ctx, 160, 645, "public benchmarks anyone can compare  +  your prompts only you care about", 26, MUT, b)
    b = ap(t, cu[3])
    box(ctx, 120, 720, 1680, 140, (0.20, 0.15, 0.0), b, stroke=AMBER, lw=3)
    text(ctx, 160, 780, "Decision rule written down BEFORE any result", 34, TXT, b, bold=True)
    text(ctx, 160, 825, "so the numbers can't be bent to fit a favourite", 26, MUT, b)

def sc_fair(ctx, t, c):
    cu = [x[0] for x in c]
    tools = ["lm-eval", "EvalPlus", "tool suite", "vision suite", "needle · load", "blind A/B"]
    for i, s in enumerate(tools):
        b = ap(t, cu[0] + .3 + i * .15)
        node(ctx, 80, 150 + i * 95, 270, 72, GRAY, s, a=b)
    b = ap(t, cu[1])
    node(ctx, 520, 330, 330, 130, PURP, "settings proxy", ":18100 · proxy.jsonl", a=b)
    for i in range(len(tools)):
        arrow(ctx, [(350, 186 + i * 95), (440, 186 + i * 95), (440, 395), (520, 395)], MUT, 1, t, cu[1] + .2 + i * .05, flow=(i == 0), lw=2)
    node(ctx, 980, 340, 260, 110, TEAL, "vLLM", ":18001 (port-forward)", a=ap(t, cu[1] + .6))
    arrow(ctx, [(850, 395), (980, 395)], PURP, 1, t, cu[1] + .8)
    node(ctx, 1340, 290, 300, 90, Q36, "Qwen3.6", a=ap(t, cu[1] + 1.0))
    node(ctx, 1340, 410, 300, 90, Q4, "Qwen4", a=ap(t, cu[1] + 1.1))
    text(ctx, 1490, 540, "one model at a time", 22, MUT, ap(t, cu[1] + 1.2), align="c")
    arrow(ctx, [(1240, 395), (1340, 335)], MUT, 1, t, cu[1] + 1.1, flow=False, lw=2)
    arrow(ctx, [(1240, 395), (1340, 455)], MUT, 1, t, cu[1] + 1.1, flow=False, lw=2)
    rows = [("temperature", "0.6"), ("top_p · top_k", "0.95 · 20"), ("max_tokens", "16,384"), ("thinking", "on (off: vision, load)")]
    b = ap(t, cu[2])
    box(ctx, 470, 600, 620, 270, PANEL, b, stroke=PURP)
    text(ctx, 500, 645, "forced on every request", 24, PURP, b, bold=True)
    for i, (k, v) in enumerate(rows):
        kk = ap(t, cu[2] + .4 + i * .5)
        text(ctx, 500, 695 + i * 46, k, 24, MUT, kk, mono=True); text(ctx, 760, 695 + i * 46, v, 24, TXT, kk, bold=True)
    b = ap(t, cu[3])
    box(ctx, 1130, 600, 700, 120, PANEL, b, stroke=LINE)
    text(ctx, 1160, 645, "stop strings dropped", 24, TXT, b, bold=True)
    text(ctx, 1160, 685, "they would cut the thinking short", 22, MUT, b)
    k = ap(t, cu[3] + 1.2)
    box(ctx, 1130, 740, 700, 130, PANEL, k, stroke=LINE)
    text(ctx, 1160, 785, "every request logged", 24, TXT, k, bold=True)
    text(ctx, 1160, 825, "time · tokens · reasoning share → the report", 22, MUT, k)
    b = ap(t, cu[4])
    if b > 0:
        box(ctx, 80, 150, 1760, 720, BG, b, fa=.88, r=14)
        box(ctx, 360, 330, 1200, 300, (0.06, 0.12, 0.2), b, stroke=BLUE, lw=3)
        text(ctx, 960, 410, "Analogy · a referee", 40, TXT, b, bold=True, align="c")
        text(ctx, 960, 480, "same shoes, same starting line, same distance", 30, TXT, b, align="c")
        text(ctx, 960, 540, "the runners differ, the rules don't", 28, MUT, b, align="c")

def card(ctx, x, y, w, h, col, title, n, sub, a):
    if a <= 0: return
    dy = (1 - a) * 14
    box(ctx, x, y + dy, w, h, PANEL, a, stroke=col, lw=2)
    text(ctx, x + 22, y + dy + 46, title, 26, TXT, a, bold=True)
    text(ctx, x + 22, y + dy + 100, n, 40, col, a, bold=True)
    para(ctx, x + 22, y + dy + 142, sub, w - 44, 20, MUT, a)

def sc_suites(ctx, t, c):
    cu = [x[0] for x in c]
    text(ctx, 100, 150, "Public benchmarks", 28, BLUE, ap(t, cu[1]), bold=True)
    pub = [("GPQA Diamond", "198", "hard science, multiple choice"), ("MMLU-Pro", "280", "broad knowledge, 14 subjects"),
           ("GSM8K-Platinum", "300", "multi-step math"), ("IFEval", "541", "follow exact instructions"), ("HumanEval+", "164", "write code that passes tests")]
    for i, (a_, n, s) in enumerate(pub):
        card(ctx, 100 + i * 348, 175, 328, 205, BLUE, a_, n, s, ap(t, cu[1] + .3 + i * .5))
    text(ctx, 100, 445, "Lab suites", 28, TEAL, ap(t, cu[2]), bold=True)
    lab = [("Tool calling", "40", "right tool, right arguments"), ("Vision", "14", "read charts, configs, photos"),
           ("Needle", "6", "find a fact in 8k–32k tokens"), ("Load", "1→16", "users at once: speed, TTFT")]
    for i, (a_, n, s) in enumerate(lab):
        card(ctx, 100 + i * 348, 470, 328, 205, TEAL, a_, n, s, ap(t, cu[2] + .3 + i * .5))
    text(ctx, 1500, 445, "Your work", 28, AMBER, ap(t, cu[3]), bold=True)
    card(ctx, 1492, 470, 328, 205, AMBER, "Blind A/B", "30", "prompts from your own domains", ap(t, cu[3] + .2))
    b = ap(t, cu[0] + .3)
    text(ctx, 100, 760, "all from one script on the Spark:", 26, MUT, b)
    text(ctx, 540, 760, "scripts/model_shootout.sh --quick", 26, GREEN, b, mono=True, bold=True)

def sc_bench(ctx, t, c):
    cu = [x[0] for x in c]
    text(ctx, 100, 150, "lm-eval  ·  GPQA, MMLU-Pro, GSM8K, IFEval", 30, TXT, ap(t, cu[0]), bold=True)
    steps = [("question", GRAY), ("lm-eval\nchat client", BLUE), ("proxy", PURP), ("model", Q36), ("answer", GRAY), ("benchmark's\nscorer", BLUE)]
    for i, (s, col) in enumerate(steps):
        b = ap(t, cu[1] + i * .45); x = 100 + i * 300
        box(ctx, x, 190 + (1 - b) * 12, 240, 100, col, b, fa=.9, stroke=col)
        ls = s.split("\n")
        for j, l in enumerate(ls):
            text(ctx, x + 120, 248 + (j - (len(ls) - 1) / 2) * 28, l, 24, WHITE, b, bold=True, align="c")
        if i: arrow(ctx, [(x - 58, 240), (x - 4, 240)], MUT, 1, t, cu[1] + i * .45, flow=False)
    k = ap(t, cu[1] + 2.9)
    check(ctx, 1830, 222, GREEN, k, 30)
    text(ctx, 100, 390, "EvalPlus  ·  HumanEval+", 30, TXT, ap(t, cu[2]), bold=True)
    st2 = [("write a function", GRAY), ("model", Q36), ("run it on the Spark", TEAL), ("hidden tests", BLUE)]
    for i, (s, col) in enumerate(st2):
        b = ap(t, cu[2] + .3 + i * .45); x = 100 + i * 450
        node(ctx, x, 420, 380, 90, col, s, a=b)
        if i: arrow(ctx, [(x - 66, 465), (x - 4, 465)], MUT, 1, t, cu[2] + .3 + i * .45, flow=False)
    b = ap(t, cu[3])
    text(ctx, 100, 610, "95% interval  ·  like a poll, a few hundred questions give a range", 30, TXT, b, bold=True)
    def bar(y, lo, hi, v, col, kk):
        x0, sc = 220, 30
        ctx.set_source_rgba(*col, kk); ctx.set_line_width(6); ctx.move_to(x0 + (lo - 60) * sc, y); ctx.line_to(x0 + (hi - 60) * sc, y); ctx.stroke()
        ctx.arc(x0 + (v - 60) * sc, y, 13, 0, 2 * math.pi); ctx.fill()
    k1 = ap(t, cu[3] + 1.2)
    bar(680, 69, 81, 75.3, Q36, k1); bar(720, 66, 78, 72.2, Q4, k1)
    text(ctx, 1130, 712, "ranges overlap → could be the same", 26, MUT, k1)
    k2 = ap(t, cu[3] + 3.0)
    bar(800, 86, 91, 88.7, Q36, k2); bar(840, 81, 87, 84.3, Q4, k2)
    text(ctx, 1130, 832, "little overlap → a real difference", 26, GREEN, k2, bold=True)

def sc_abhow(ctx, t, c):
    cu = [x[0] for x in c]
    steps = [("30 prompts", "voice · WxCC · ACI · AI networking · lab", GRAY, 1),
             ("both answer", "same settings, via the proxy", TEAL, 1),
             ("coin flip", "answer 1 / answer 2 · key.json hidden", PURP, 2),
             ("judge, blind", "correct → usable → clear · empty loses", AMBER, 3),
             ("reveal", "match picks to the key · sign test", GREEN, 4)]
    for i, (h, s, col, cue) in enumerate(steps):
        b = ap(t, cu[cue] + (0 if i != 1 else .9)); x = 80 + i * 360
        box(ctx, x, 190 + (1 - b) * 14, 330, 230, PANEL, b, stroke=col, lw=3)
        ctx.arc(x + 45, 245 + (1 - b) * 14, 24, 0, 2 * math.pi); ctx.set_source_rgba(*col, b); ctx.fill()
        text(ctx, x + 45, 254 + (1 - b) * 14, str(i + 1), 24, (0, 0, 0) if col in (GREEN, AMBER) else WHITE, b, bold=True, align="c")
        text(ctx, x + 85, 256 + (1 - b) * 14, h, 28, TXT, b, bold=True)
        para(ctx, x + 22, 320 + (1 - b) * 14, s, 290, 22, MUT, b)
        if i: arrow(ctx, [(x - 28, 305), (x - 4, 305)], MUT, b, t, cu[cue], flow=False)
    b = ap(t, cu[0] + .3)
    box(ctx, 360, 510, 1200, 350, (0.06, 0.12, 0.2), b, stroke=BLUE, lw=3)
    text(ctx, 960, 590, "Analogy · a blind taste test", 36, TXT, b, bold=True, align="c")
    for i, lab in enumerate(["cup 1", "cup 2"]):
        x = 760 + i * 400
        k = ap(t, cu[2] + .3)
        box(ctx, x - 70, 625, 140, 150, GRAY if k < 1 else (0.30, 0.33, 0.37), b, r=18)
        text(ctx, x, 720, lab, 26, WHITE, b, bold=True, align="c")
    k = ap(t, cu[4] + 1.0)
    text(ctx, 960, 830, "you only learn which is which after you've chosen", 24, MUT, b, align="c")

TERMS = {
 "run": dict(title="Running it on the Spark", where="spark", path="~/technical-depth/03-DeepSeek/lab", items=[
   (0, "cmd", "kubectl --context spark-root -n llm-serving port-forward svc/vllm-next 18001:8000 &"),
   (0, "cmd", "scripts/model_shootout.sh --label qwen3.6 --url http://localhost:18001 --model qwen3.6-35b-nvfp4 --quick"),
   (1, "out", ["settings proxy :18100 -> http://localhost:18001  thinking=on temp=0.6 top_p=0.95 top_k=20 max_tokens=16384",
               "== run 1/1 ==  …", "== tools ==  …", "== vision ==  …", "== needle ==  …", "== load ==  …", "== lm ==  …",
               "== code ==  …", "== ab ==  …"]),
   (2, "out", ["# later, both models, with the Hugging Face login: /tmp/gpqa.sh", "GPQA DONE Wed Dec 23 02:28:50 PM EST 2026"]),
   (3, "cmd", "python3 tools/shootout_report.py qwen4-think qwen3.6-think --candidate qwen4-think --out results/shootout/report.md"),
   (3, "out", ["…", "**Verdict: KEEP the current model**"])],
   side=[("port-forward …18001:8000", "makes vLLM inside Kubernetes reachable on the Spark"),
         ("model_shootout.sh --quick", "starts the proxy, then every suite for one model; results in results/shootout/<label>-think/"),
         ("tmux new -s shootout", "keeps it running if SSH drops (the runs took hours)"),
         ("shootout_report.py", "reads both folders, applies the decision rule")]),
}

BENCH = [("GPQA Diamond", 75.3, 69, 81, 72.2, 66, 78, -3.0), ("MMLU-Pro", 83.2, 78, 87, 82.5, 78, 87, -0.7),
         ("GSM8K-Platinum", 90.3, 86, 93, 88.3, 84, 91, -2.0), ("IFEval (strict)", 88.7, 86, 91, 84.3, 81, 87, -4.4),
         ("HumanEval+", 92.7, 88, 96, 89.6, 84, 93, -3.0)]

def legend(ctx, x, y, a):
    ctx.arc(x + 12, y - 8, 11, 0, 2 * math.pi); ctx.set_source_rgba(*Q36, a); ctx.fill()
    text(ctx, x + 34, y, "Qwen3.6", 24, TXT, a, bold=True)
    ctx.arc(x + 182, y - 8, 11, 0, 2 * math.pi); ctx.set_source_rgba(*Q4, a); ctx.fill()
    text(ctx, x + 204, y, "Qwen4", 24, TXT, a, bold=True)

def sc_acc(ctx, t, c):
    cu = [x[0] for x in c]
    a = ap(t, .2)
    text(ctx, 100, 150, "Accuracy · dot = score, line = 95% interval", 32, TXT, a, bold=True)
    legend(ctx, 1380, 148, a)
    X0, X1, Y0 = 420, 1500, 200
    sc = (X1 - X0) / 40.0
    xp = lambda v: X0 + (v - 60) * sc
    for g in (60, 70, 80, 90, 100):
        ctx.set_source_rgba(*LINE, a); ctx.set_line_width(1.5); ctx.move_to(xp(g), Y0 - 10); ctx.line_to(xp(g), Y0 + 5 * 110 - 30); ctx.stroke()
        text(ctx, xp(g), Y0 + 5 * 110, f"{g}%", 20, MUT, a, align="c")
    text(ctx, 1690, Y0 - 20, "Qwen4 − 3.6", 20, MUT, ap(t, cu[1]), align="c")
    for i, (n, va, alo, ahi, vb, blo, bhi, d) in enumerate(BENCH):
        y = Y0 + 30 + i * 110
        b = ap(t, cu[0] + .6 + i * .35)
        text(ctx, X0 - 30, y + 26, n, 26, TXT, b, align="r")
        for (v, lo, hi, col, dy) in [(va, alo, ahi, Q36, 0), (vb, blo, bhi, Q4, 44)]:
            ctx.set_source_rgba(*col, b); ctx.set_line_width(5)
            ctx.move_to(xp(lo), y + dy); ctx.line_to(xp(lo) + (xp(hi) - xp(lo)) * b, y + dy); ctx.stroke()
            ctx.arc(xp(v), y + dy, 11, 0, 2 * math.pi); ctx.fill()
            text(ctx, xp(hi) + 14, y + dy + 8, f"{v:.1f}", 20, MUT, b)
        sig = n.startswith("IFEval")
        k = ap(t, cu[1] + .3 + i * .25)
        col = AMBER if (sig and t > cu[2] + 1.5) else (TXT if sig else MUT)
        text(ctx, 1690, y + 30, f"{d:+.1f}", 30 if sig else 26, col, k, bold=sig, align="c")
    k = ap(t, cu[2] + 1.5)
    if k > 0:
        y = Y0 + 30 + 3 * 110
        rrect(ctx, 1610, y - 22, 160, 76, 12); ctx.set_source_rgba(*AMBER, k); ctx.set_line_width(3); ctx.stroke()
        text(ctx, 1690, y + 88, "real gap · p = 0.03", 18, AMBER, k, align="c")
    k = ap(t, cu[3])
    if k > 0:
        box(ctx, 100, 760, 1720, 110, PANEL, k, stroke=LINE)
        text(ctx, 130, 810, "Tool calling  100% vs 97.5%  ·  Vision  100% vs 92.9%  ·  one miss each for Qwen4", 26, TXT, k)
        text(ctx, 130, 850, "7 of 7 results point the same way → hard to explain by luck", 26, GREEN, ap(t, cu[3] + 2.5), bold=True)

def hbar(ctx, x, y, w, h, col, a, r=6):
    if w <= 0 or a <= 0: return
    box(ctx, x, y, w, h, col, a, r=min(r, w / 2))

def sc_speed(ctx, t, c):
    cu = [x[0] for x in c]
    a = ap(t, cu[0])
    text(ctx, 100, 150, "Median time to answer (all test requests, thinking on)", 30, TXT, a, bold=True)
    sc = 1300 / 50.0
    for i, (lab, v, col) in enumerate([("Qwen3.6", 47.9, Q36), ("Qwen4", 12.4, Q4)]):
        k = ap(t, cu[1] + i * .5, .8); y = 185 + i * 80
        text(ctx, 330, y + 42, lab, 26, TXT, a, bold=True, align="r")
        hbar(ctx, 350, y, v * sc * k, 56, col, a)
        text(ctx, 350 + v * sc * k + 16, y + 40, f"{v:.1f} s", 28, TXT, k, bold=True)
    k = ap(t, cu[1] + 1.4)
    text(ctx, 1500, 290, "≈ 4× faster", 40, Q4, k, bold=True)
    b = ap(t, cu[2])
    text(ctx, 100, 420, "GSM8K output per answer · thinking vs reply", 30, TXT, b, bold=True)
    sc2 = 1050 / 1450.0
    for i, (lab, tot, share, col) in enumerate([("Qwen3.6", 1399, .89, Q36), ("Qwen4", 240, .35, Q4)]):
        k = ap(t, cu[2] + .5 + i * .5, .8); y = 455 + i * 80
        text(ctx, 330, y + 42, lab, 26, TXT, b, bold=True, align="r")
        wt = tot * sc2 * k
        hbar(ctx, 350, y, wt * share - 2, 56, col, b)
        hbar(ctx, 350 + wt * share + 2, y, wt * (1 - share) - 2, 56, GRAY, b)
        text(ctx, 350 + wt + 16, y + 40, f"{tot:,} tokens · {int(share * 100)}% thinking", 24, TXT, k)
    k = ap(t, cu[2] + 1.6)
    square(ctx, 1320, 600, GRAY, 22, k); text(ctx, 1354, 619, "= the reply itself", 22, MUT, k)
    b = ap(t, cu[3])
    box(ctx, 100, 650, 820, 100, (0.20, 0.15, 0.0), b, stroke=AMBER)
    text(ctx, 130, 712, "less thinking → faster, but likely less accurate", 26, TXT, b, bold=True)
    b = ap(t, cu[4])
    box(ctx, 960, 650, 860, 220, PANEL, b, stroke=LINE)
    text(ctx, 990, 700, "16 users at once · total tokens per second", 24, TXT, b, bold=True)
    sc3 = 560 / 400.0
    for i, (lab, v, col) in enumerate([("Qwen3.6", 379, Q36), ("Qwen4", 219, Q4)]):
        k = ap(t, cu[4] + .4 + i * .4, .8); y = 725 + i * 62
        text(ctx, 1110, y + 33, lab, 22, TXT, b, bold=True, align="r")
        hbar(ctx, 1125, y, v * sc3 * k, 44, col, b)
        text(ctx, 1125 + v * sc3 * k + 12, y + 32, str(v), 24, TXT, k, bold=True)
    text(ctx, 990, 862, "Qwen4's test server: max 8 requests at a time (a setting, not the model)", 18, MUT, ap(t, cu[4] + 3))

def sc_abres(ctx, t, c):
    cu = [x[0] for x in c]
    a = ap(t, cu[0])
    text(ctx, 100, 150, "Blind A/B on your 30 prompts", 32, TXT, a, bold=True)
    X, Wd = 100, 1720; u = Wd / 30.0
    k = ap(t, cu[0] + .5, 1.2)
    hbar(ctx, X, 190, 27 * u * k - 3, 110, Q4, a, r=10)
    hbar(ctx, X + 27 * u + 3, 190, 3 * u * k - 3, 110, Q36, a, r=10)
    text(ctx, X + 30, 262, "Qwen4  27", 44, WHITE, k, bold=True)
    text(ctx, X + Wd - 20, 262, "3", 44, WHITE, k, bold=True, align="r")
    text(ctx, X + Wd, 340, "Qwen3.6", 24, Q36, k, bold=True, align="r")
    text(ctx, X, 345, "sign test p ≈ 0.000 → not luck", 26, GREEN, ap(t, cu[0] + 2.5), bold=True)
    b = ap(t, cu[1])
    for i, (h, s) in enumerate([("made-up CLI commands", "e.g. a 'show platform ha' that does not exist"),
                                ("2 empty answers", "the whole token budget spent on thinking")]):
        k = ap(t, cu[1] + .4 + i * 1.5)
        box(ctx, 100 + i * 880, 420, 840, 150, PANEL, k, stroke=RED)
        text(ctx, 130 + i * 880, 480, "✗  " + h, 30, TXT, k, bold=True)
        text(ctx, 130 + i * 880, 530, s, 24, MUT, k)
    b = ap(t, cu[2])
    box(ctx, 100, 620, 1720, 230, (0.20, 0.15, 0.0), b, stroke=AMBER, lw=3)
    text(ctx, 140, 685, "Who judged?  An AI model, on 30 prompts", 34, TXT, b, bold=True)
    text(ctx, 140, 740, "Qwen4 wrote more: a median 5,857 tokens per prompt vs 4,381, thinking included", 26, MUT, ap(t, cu[2] + 1.5))
    text(ctx, 140, 790, "judges tend to reward length and polish → a strong hint, not proof", 26, AMBER, ap(t, cu[2] + 3), bold=True)

def mark(ctx, x, y, ok, a):
    if ok: check(ctx, x, y - 22, GREEN, a, 28)
    else: text(ctx, x + 2, y + 2, "✗", 34, RED, a, bold=True)

def sc_rule(ctx, t, c):
    cu = [x[0] for x in c]
    text(ctx, 100, 150, "The decision rule · Qwen4 must pass every check", 32, TXT, ap(t, cu[0]), bold=True)
    rows = [("Wins the blind A/B at least as often as it loses", "27 vs 3", True, cu[1] + .3),
            ("Tool calling not significantly worse", "−2.5 pts, p = 0.31", True, cu[1] + 2.0),
            ("Lower median answer time", "12.4 s vs 47.9 s", True, cu[1] + 3.8)]
    for i, (h, d, ok, ts) in enumerate(rows):
        k = ap(t, ts); y = 200 + i * 90
        box(ctx, 100, y, 1720, 76, PANEL, k, stroke=LINE)
        mark(ctx, 130, y + 50, ok, k); text(ctx, 190, y + 49, h, 28, TXT, k)
        text(ctx, 1790, y + 49, d, 26, MUT, k, align="r")
    k = ap(t, cu[2]); y = 480
    box(ctx, 100, y, 1720, 240, PANEL, k, stroke=RED)
    mark(ctx, 130, y + 50, False, k); text(ctx, 190, y + 49, "Within 2 points on every public benchmark", 28, TXT, k)
    sub = [("GPQA", "−3.0", False), ("MMLU-Pro", "−0.7", True), ("GSM8K", "−2.0", True), ("IFEval", "−4.4", False), ("HumanEval+", "−3.0", False)]
    for j, (n, d, ok) in enumerate(sub):
        kk = ap(t, cu[2] + .6 + j * .35); x = 190 + j * 320
        box(ctx, x, y + 95, 290, 110, (0.12, 0.2, 0.0) if ok else (0.22, 0.08, 0.07), kk, stroke=GREEN if ok else RED, r=10)
        text(ctx, x + 145, y + 140, n, 24, TXT, kk, bold=True, align="c")
        text(ctx, x + 145, y + 182, d + ("  ✓" if ok else "  ✗"), 28, GREEN if ok else RED, kk, bold=True, align="c")
    k = ap(t, cu[3])
    box(ctx, 560, 760, 800, 110, (0.06, 0.12, 0.2), k, stroke=Q36, lw=4)
    text(ctx, 960, 830, "Verdict: KEEP Qwen3.6", 44, TXT, k, bold=True, align="c")

def sc_real(ctx, t, c):
    cu = [x[0] for x in c]
    steps = [("Switch to Qwen4", "speed + the A/B win", Q4, cu[0] + .3), ("Real questions", "everyday lab work", GRAY, cu[1]),
             ("False answers", "stated with confidence", RED, cu[1] + 1.6), ("git revert", "back to Qwen3.6 within an hour", Q36, cu[1] + 3.4)]
    for i, (h, s, col, ts) in enumerate(steps):
        b = ap(t, ts); x = 80 + i * 450
        box(ctx, x, 230 + (1 - b) * 14, 400, 200, PANEL, b, stroke=col, lw=3)
        text(ctx, x + 30, 300 + (1 - b) * 14, h, 34, TXT, b, bold=True)
        para(ctx, x + 30, 355 + (1 - b) * 14, s, 340, 24, MUT, b)
        if i: arrow(ctx, [(x - 46, 330), (x - 4, 330)], MUT, b, t, ts, flow=False)
    text(ctx, 100, 170, "Then the real test", 32, TXT, ap(t, .2), bold=True)
    b = ap(t, cu[2])
    box(ctx, 100, 520, 1720, 300, (0.06, 0.12, 0.2), b, stroke=BLUE, lw=3)
    text(ctx, 960, 600, "30 judged prompts  ≠  an hour of real questions", 40, TXT, b, bold=True, align="c")
    text(ctx, 960, 670, "the benchmarks measure accuracy, and they were right", 30, GREEN, ap(t, cu[2] + 2), bold=True, align="c")
    text(ctx, 960, 740, "faster answers are worth nothing if you can't trust them", 28, MUT, ap(t, cu[2] + 3.5), align="c")

def sc_end(ctx, t, c):
    cu = [x[0] for x in c]
    text(ctx, 120, 170, "Three lessons", 38, GREEN, ap(t, cu[0]), bold=True)
    items = [("Lock the settings", "compare models, not configurations", cu[0] + .4),
             ("Write the rule first, and follow it", "decide what counts before you see numbers", cu[1]),
             ("Score part of the A/B yourself", "you know which CUBE or ACI detail is really right", cu[1] + 3.2)]
    for i, (h, s, ts) in enumerate(items):
        b = ap(t, ts); y = 210 + i * 125
        box(ctx, 120, y, 1680, 105, PANEL, b, stroke=LINE)
        check(ctx, 150, y + 30, GREEN, b, 32); text(ctx, 210, y + 50, h, 32, TXT, b, bold=True)
        text(ctx, 210, y + 88, s, 24, MUT, b)
    b = ap(t, cu[2])
    box(ctx, 120, 620, 1680, 230, (0.06, 0.12, 0.2), b, stroke=BLUE, lw=3)
    text(ctx, 160, 685, "NEXT NEW MODEL", 26, MACC, b, bold=True)
    text(ctx, 160, 745, "scripts/model_shootout.sh --label <name> --url … --model … --quick", 28, TXT, b, mono=True, bold=True)
    text(ctx, 160, 800, "overnight on the Spark, then one shootout_report.py for the verdict", 26, MUT, b)

DRAW = dict(title=sc_title, why=sc_why, fair=sc_fair, suites=sc_suites, bench=sc_bench, abhow=sc_abhow,
            acc=sc_acc, speed=sc_speed, abres=sc_abres, rule=sc_rule, real=sc_real, end=sc_end)
SECTION = dict(title="Intro", why="Why test", fair="A fair race", suites="The tests", bench="Benchmarks", abhow="Blind A/B",
               run="On the Spark", acc="Results · accuracy", speed="Results · speed", abres="Results · A/B",
               rule="Decision", real="Real use", end="Wrap-up")

def build_term(spec, c):
    """Returns list of (start_time, kind, text, type_dur) with times from cue starts."""
    ev, cur, last_cue = [], 0, -1
    for cue, kind, val in spec["items"]:
        if cue != last_cue:
            cur = max(cur, c[cue][0] + (.4 if cue == 0 else 0)); last_cue = cue
        if kind == "cmd":
            d = min(1.6, .25 + len(val) * .018)
            ev.append((cur, "cmd", val, d)); cur += d + .35
        else:
            for ln in val:
                ev.append((cur, "out", ln, 0)); cur += .09
            cur += .35
    return ev

def sc_term(ctx, t, c, sid):
    spec = TERMS[sid]
    a = ap(t, .1)
    text(ctx, 60, 140, spec["title"], 36, TXT, a, bold=True)
    X, Y, Wt, Ht = 60, 170, 1200, 770
    box(ctx, X, Y, Wt, Ht, (0.03, 0.04, 0.055), a, stroke=LINE, r=12)
    box(ctx, X, Y, Wt, 48, PANEL, a, r=12)
    for i, col in enumerate([(1, .37, .34), (1, .74, .18), (.16, .79, .25)]):
        ctx.arc(X + 26 + i * 24, Y + 24, 7, 0, 2 * math.pi); ctx.set_source_rgba(*col, a); ctx.fill()
    wc = SPARKC if spec["where"] == "spark" else MACC
    hl = ("▶ dgx-spark-1 (ssh dgx-spark-1) · " if spec["where"] == "spark" else "▶ MacBook · ") + spec["path"]
    text(ctx, X + 110, Y + 31, hl, 19, wc, a, bold=True, mono=True)
    # Run badge
    square(ctx, X + Wt - 210, Y + 13, BLUE, 22, a); text(ctx, X + Wt - 178, Y + 31, "Run", 19, TXT, a, bold=True)
    ev = build_term(spec, c)
    shown_out = any(e[1] == "out" and t >= e[0] and not e[2].startswith("#") for e in ev)
    if shown_out:
        k = ap(t, min(e[0] for e in ev if e[1] == "out"))
        square(ctx, X + Wt - 130, Y + 13, GREEN, 22, k); text(ctx, X + Wt - 98, Y + 31, "Expected", 19, TXT, k, bold=True)
    FS, LH = 20, 29
    font(ctx, FS, mono=True); cw = tw(ctx, "M"); maxc = int((Wt - 50) / cw)
    rows = []
    for st, kind, val, d in ev:
        if t < st: break
        if kind == "cmd":
            n = int(len(val) * min(1, (t - st) / d)); s = "$ " + val[:n]
            parts = [s[i:i + maxc] for i in range(0, max(len(s), 1), maxc)]
            for p in parts: rows.append((p, (0.95, 0.96, 0.97), True))
            if (t - st) < d + .3 and int(t * 2.5) % 2 == 0: rows.append(("CURSOR", None, None))
        else:
            parts = [val[i:i + maxc] for i in range(0, len(val), maxc)] or [""]
            for p in parts: rows.append((p, term_style(val), False))
    maxrows = int((Ht - 80) / LH)
    rows = [r for r in rows if r[0] != "CURSOR"] if (rows and rows[-1][0] != "CURSOR") else rows
    cursor = rows and rows[-1][0] == "CURSOR"
    if cursor: rows = rows[:-1]
    vis = rows[-maxrows:]
    for i, (s, col, iscmd) in enumerate(vis):
        y = Y + 85 + i * LH
        if iscmd and s.startswith("$ "):
            text(ctx, X + 25, y, "$", FS, GREEN, a, bold=True, mono=True)
            text(ctx, X + 25 + 2 * cw, y, s[2:], FS, col, a, bold=True, mono=True)
        else:
            text(ctx, X + 25, y, s, FS, col, a, bold=iscmd, mono=True)
    if cursor and vis:
        y = Y + 85 + (len(vis) - 1) * LH
        x = X + 25 + len(vis[-1][0]) * cw
        box(ctx, x + 2, y - FS + 2, cw, FS + 4, (0.9, 0.9, 0.9), 1, r=1)
    # side panel
    PX = 1300
    text(ctx, PX, 140, "What each command does", 30, TXT, a, bold=True)
    cmd_times = [e[0] for e in ev if e[1] == "cmd"]
    y = 175
    for i, (cmd, what) in enumerate(spec["side"]):
        tt = cmd_times[min(i, len(cmd_times) - 1)] if cmd_times else 0
        if i >= len(cmd_times): tt = ev[-1][0] if ev else 0
        k = ap(t, tt)
        lines = wrap(ctx, what, 500, 22)
        hgt = 60 + len(lines) * 30
        box(ctx, PX, y, 560, hgt, PANEL, max(.25, k) * a, stroke=LINE)
        text(ctx, PX + 20, y + 36, cmd, 19, BLUE if cmd[0] != "[" else term_style(cmd), max(.35, k), bold=True, mono=True)
        for j, l in enumerate(lines): text(ctx, PX + 20, y + 70 + j * 30, l, 22, TXT, max(.25, k))
        y += hgt + 16


def frame(ctx, sc, t, gtot):
    ctx.set_source_rgb(*BG); ctx.paint()
    c = sc["cues"]
    if sc["id"] in TERMS: sc_term(ctx, t, c, sc["id"])
    else: DRAW[sc["id"]](ctx, t, c)
    # header
    ctx.set_source_rgba(*BG, 1); ctx.rectangle(0, 0, W, 78); ctx.fill()
    text(ctx, 60, 50, "03-DeepSeek · Lab · Model shoot-out: Qwen3.6 vs Qwen4", 22, MUT)
    s = SECTION[sc["id"]]; font(ctx, 22, bold=True); w = tw(ctx, s) + 36
    box(ctx, W - 60 - w, 20, w, 42, TEAL, 1, fa=.3, stroke=TEAL, r=21)
    text(ctx, W - 60 - w / 2, 49, s, 22, TXT, bold=True, align="c")
    ctx.set_source_rgba(*LINE, 1); ctx.rectangle(0, 78, W, 2); ctx.fill()
    g = (sc["start"] + t) / gtot
    ctx.set_source_rgba(*GREEN, 1); ctx.rectangle(0, 0, W * g, 5); ctx.fill()
    # caption
    cur = None
    for i, (st, d) in enumerate(c):
        if t >= st - .1: cur = i
    if cur is not None:
        lines = wrap(ctx, sc["lines"][cur], 1640, 31)
        hh = 26 + len(lines) * 42
        ka = ap(t, c[cur][0] - .1, .2)
        box(ctx, 120, H - 22 - hh, 1680, hh, (0, 0, 0), ka, r=12, fa=.78)
        for j, l in enumerate(lines):
            text(ctx, W / 2, H - 22 - hh + 46 + j * 42, l, 31, (1, 1, 1), ka, align="c")
    # fades
    f = min(1, t / FADE, (sc["dur"] - t) / FADE)
    if f < 1:
        ctx.set_source_rgba(*BG, 1 - max(0, f)); ctx.paint()

def still(sid, t, out):
    scenes, tot = timeline()
    sc = next(s for s in scenes if s["id"] == sid)
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); ctx = cairo.Context(surf)
    frame(ctx, sc, t, tot); surf.write_to_png(out)

def render_scene(sc, gtot, out):
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); ctx = cairo.Context(surf)
    n = int(round(sc["dur"] * FPS))
    tmp = out[:-4] + ".tmp.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-frames:v", str(n), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                          "-threads", "1", tmp], stdin=subprocess.PIPE)
    for i in range(n):
        frame(ctx, sc, i / FPS, gtot); surf.flush()
        p.stdin.write(bytes(surf.get_data()))
    p.stdin.close()
    if p.wait() == 0: os.rename(tmp, out)
    else: raise SystemExit("ffmpeg failed " + sc["id"])

if __name__ == "__main__":
    if sys.argv[1] == "still":
        still(sys.argv[2], float(sys.argv[3]), sys.argv[4])
    elif sys.argv[1] == "scene":
        scenes, tot = timeline()
        for sid in sys.argv[2:]:
            sc = next(s for s in scenes if s["id"] == sid)
            render_scene(sc, tot, f"scenes/{sid}.mp4"); print("done", sid, flush=True)
