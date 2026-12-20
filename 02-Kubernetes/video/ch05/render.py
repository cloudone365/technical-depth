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


# ---------- extra helpers (database cylinder, sequence diagram, lab intro) ----------
def cyl(ctx, x, y, w, h, col, title, sub=None, a=1.0):
    """A database cylinder (same colours and fonts as node())."""
    if a <= 0: return
    dy = (1 - a) * 14; y += dy; e = 16
    st = tuple(min(1, c * 1.35 + .05) for c in col)
    ctx.save(); ctx.translate(x + w / 2, y + e); ctx.scale(w / 2, e); ctx.arc(0, 0, 1, 0, math.pi); ctx.restore()
    ctx.line_to(x, y + h - e)
    ctx.save(); ctx.translate(x + w / 2, y + h - e); ctx.scale(w / 2, e); ctx.arc(0, 0, 1, math.pi, 2 * math.pi); ctx.restore()
    ctx.close_path()
    # body: draw as rect + two ellipses for a clean fill
    ctx.new_path()
    ctx.rectangle(x, y + e, w, h - 2 * e); ctx.set_source_rgba(*col, a); ctx.fill()
    for yy in (y + h - e,):
        ctx.save(); ctx.translate(x + w / 2, yy); ctx.scale(w / 2, e); ctx.arc(0, 0, 1, 0, 2 * math.pi); ctx.restore()
        ctx.set_source_rgba(*col, a); ctx.fill()
    ctx.save(); ctx.translate(x + w / 2, y + e); ctx.scale(w / 2, e); ctx.arc(0, 0, 1, 0, 2 * math.pi); ctx.restore()
    ctx.set_source_rgba(*st, a); ctx.fill_preserve(); ctx.set_source_rgba(*col, a * .6); ctx.set_line_width(2); ctx.stroke()
    fc = (0, 0, 0) if col == GREEN else (1, 1, 1)
    if sub:
        text(ctx, x + w / 2, y + h / 2 + 6, title, 24, fc, a, bold=True, align="c")
        text(ctx, x + w / 2, y + h / 2 + 34, sub, 17, fc, a * .85, mono=True, align="c")
    else:
        text(ctx, x + w / 2, y + h / 2 + 16, title, 24, fc, a, bold=True, align="c")

def seqdiag(ctx, t, c, lanes, msgs, lx, top=110, bottom=940, y0=215, step=48, lane_w=210):
    """Sequence diagram as in ch01's pod-lifecycle scene. msgs: (cue, from, to, label)."""
    for i, (n, col) in enumerate(lanes):
        b = ap(t, .2 + i * .08)
        box(ctx, lx[i] - lane_w / 2, top, lane_w, 66, col, b, fa=.9, r=10)
        ls = n.split("\n"); fc = (0, 0, 0) if col == GREEN else (1, 1, 1)
        for j, l in enumerate(ls):
            text(ctx, lx[i], top + 40 + (j - (len(ls) - 1) / 2) * 24, l, 21, fc, b, bold=True, align="c")
        ctx.set_source_rgba(*LINE, b); ctx.set_line_width(2); ctx.set_dash([6, 6])
        ctx.move_to(lx[i], top + 66); ctx.line_to(lx[i], bottom); ctx.stroke(); ctx.set_dash([])
    by = {}
    for m in msgs: by.setdefault(m[0], []).append(m)
    n = 0
    for cue, ms in sorted(by.items()):
        t0, d = c[cue]
        for j, (cu, f, to, lab) in enumerate(ms):
            ts = t0 + j * max(.6, d / len(ms) * .85)
            y = y0 + n * step; n += 1
            if t < ts: continue
            col = lanes[f][1] if lanes[f][1] != GRAY else (0.75, 0.78, 0.82)
            num_a = ap(t, ts)
            ctx.arc(lx[0] - lane_w / 2 - 30, y, 16, 0, 2 * math.pi); ctx.set_source_rgba(*col, num_a); ctx.fill()
            text(ctx, lx[0] - lane_w / 2 - 30, y + 7, str(n), 18, (0, 0, 0) if col == GREEN else (1, 1, 1), num_a, bold=True, align="c")
            if f == to:
                x = lx[f]
                arrow(ctx, [(x, y - 8), (x + 40, y - 8), (x + 40, y + 10), (x + 4, y + 10)], col, 1, t, ts, flow=False, lw=2)
                font(ctx, 18, mono=True); w = tw(ctx, lab); k = ap(t, ts + .3)
                box(ctx, x + 46, y - 12, w + 12, 26, BG, k, r=4, fa=.9)
                text(ctx, x + 52, y + 7, lab, 18, TXT, k, mono=True)
            else:
                x1, x2 = lx[f], lx[to]; sgn = 1 if x2 > x1 else -1
                arrow(ctx, [(x1, y), (x2 - sgn * 4, y)], col, 1, t, ts, flow=False, lw=2)
                font(ctx, 18, mono=True); w = tw(ctx, lab)
                mx = (x1 + x2) / 2
                mx = max(70 + w / 2, min(W - 20 - w / 2, mx))
                k = ap(t, ts + .3)
                box(ctx, mx - w / 2 - 6, y - 26, w + 12, 22, BG, k, r=4, fa=.9)
                text(ctx, mx, y - 9, lab, 18, TXT, k, mono=True, align="c")

def sc_labintro(ctx, t, c):
    text(ctx, 120, 190, LAB_TITLE, 44, TXT, ap(t, .2), bold=True)
    text(ctx, 120, 240, LAB_SUB, 26, MUT, ap(t, .4))
    per = 4
    for i, (n, name, wh) in enumerate(TASKS):
        b = ap(t, .6 + i * .25); x = 120 + (i % per) * 430; y = 300 + (i // per) * 280
        box(ctx, x, y + (1 - b) * 14, 400, 240, PANEL, b, stroke=LINE)
        text(ctx, x + 28, y + 80, "Task " + n, 26, MUT, b, bold=True)
        text(ctx, x + 28, y + 130, name, 34, TXT, b, bold=True)
        k = ap(t, c[1][0] + .3 + i * .2)
        bx = x + 28
        for wh1 in wh.split("+"):
            bx += where_badge(ctx, bx, y + 165, wh1, max(b * .35, k)) + 10
    b = ap(t, c[1][0] + 2)
    if len(TASKS) <= 7:
        square(ctx, 1430, 615, BLUE, 26, b); text(ctx, 1470, 637, "Run  = a command block", 24, TXT, b)
        square(ctx, 1430, 665, GREEN, 26, b); text(ctx, 1470, 687, "Expected = what you should see", 24, TXT, b)
    else:
        square(ctx, 1240, 150, BLUE, 26, b); text(ctx, 1280, 172, "Run  = a command block", 24, TXT, b)
        square(ctx, 1240, 200, GREEN, 26, b); text(ctx, 1280, 222, "Expected = what you should see", 24, TXT, b)

# ---------- scene drawings · Chapter 05 ----------
HEADER = "02-Kubernetes · Chapter 05 · DGX Spark Datacenter Simulation Lab"
LGRAY = (0.75, 0.78, 0.82)

def chip(ctx, x, y, s, col, a=1.0, size=20, h=40):
    font(ctx, size, bold=True); w = tw(ctx, s) + 28
    box(ctx, x, y, w, h, col, a, fa=.22, stroke=col, r=h / 2)
    text(ctx, x + 14, y + h / 2 + size * .36, s, size, TXT, a, bold=True)
    return w

def chips_wrap(ctx, x, y, maxw, items, col, t, t0, step=.25, size=20, h=40, gap=12):
    cx, cy = x, y
    for i, s in enumerate(items):
        font(ctx, size, bold=True); w = tw(ctx, s) + 28
        if cx + w > x + maxw: cx = x; cy += h + 14
        cx += chip(ctx, cx, cy, s, col, ap(t, t0 + i * step), size, h) + gap
    return cy + h

GATES = [("0", "Toolchain", "run-local-checks", BLUE), ("1", "Root", "Semaphore 19.1 + 20.1", BLUE), ("2", "Control plane", "etcd · audit · encryption", BLUE),
         ("3", "Platform + vClusters", "storage · kps · dev-lab · dev-llms", BLUE), ("4", "Tenancy", "quotas · RBAC · CEL · APF", BLUE),
         ("5", "Workloads", "networking · Traefik · Qdrant", BLUE), ("6", "GPU", "smoke · baseline", GREEN), ("7", "Serving", "vLLM · Triton", GREEN),
         ("8", "Batch", "Kueue gangs · DDP", GREEN), ("9", "Ops", "backups · drills · dashboard", BLUE)]

def sc_title(ctx, t, c):
    a = ap(t, .2, .8)
    text(ctx, 140, 300, "02-KUBERNETES  ·  PART I  ·  CONTROL PLANE & THE NESTED LAB", 24, GREEN, a, bold=True)
    text(ctx, 140, 400, "Chapter 05", 92, TXT, a, bold=True)
    text(ctx, 140, 480, "DGX Spark Datacenter Simulation Lab", 52, TXT, ap(t, .5, .8))
    text(ctx, 140, 545, "end-to-end build, gates and day-2 operations", 52, MUT, ap(t, .7, .8))
    chips = [("4–6 h · ~45 min practised", BLUE), ("Risk: medium (all rebuildable)", TEAL),
             ("Clusters: spark-root · dev-lab · dev-llms", PURP), ("1 DGX Spark · GB10", GREEN)]
    x = 140
    for i, (s, col) in enumerate(chips):
        b = ap(t, 1.0 + i * .2)
        font(ctx, 24, bold=True); w = tw(ctx, s) + 40
        box(ctx, x, 610, w, 52, col, b, fa=.22, stroke=col, r=26)
        text(ctx, x + 20, 645, s, 24, TXT, b, bold=True); x += w + 18
    t1 = c[1][0]
    for i, (n, name, sub, col) in enumerate(GATES):
        b = ap(t, t1 + .3 + i * .45); x = 140 + i * 166
        box(ctx, x, 750 + (1 - b) * 14, 140, 110, col, b, fa=.85, r=10)
        fc = (0, 0, 0) if col == GREEN else (1, 1, 1)
        text(ctx, x + 70, 795, n, 30, fc, b, bold=True, align="c")
        text(ctx, x + 70, 835, name.split(" ")[0], 18, fc, b, bold=True, align="c")
        if i: arrow(ctx, [(x - 24, 805), (x - 4, 805)], MUT, b, t, t1 + .3 + i * .45, flow=False, lw=2)

def sc_idea(ctx, t, c):
    cu = [x[0] for x in c]
    b = ap(t, cu[0] + .2)
    text(ctx, 100, 165, "Not scale: the same shape and the same failure modes", 36, TXT, b, bold=True)
    # flight simulator
    b = ap(t, cu[1])
    box(ctx, 80, 210, 760, 660, (0.10, 0.09, 0.06), b, stroke=AMBER)
    text(ctx, 120, 262, "Analogy · a flight simulator", 30, TXT, b, bold=True)
    k = ap(t, cu[1] + .5)
    ctx.move_to(170, 310); ctx.line_to(750, 310); ctx.line_to(700, 500); ctx.line_to(220, 500); ctx.close_path()
    ctx.set_source_rgba(*BLUE, .28 * k); ctx.fill_preserve(); ctx.set_source_rgba(*BLUE, k); ctx.set_line_width(3); ctx.stroke()
    text(ctx, 460, 415, "the sky is pretend: one box", 26, TXT, k, bold=True, align="c")
    box(ctx, 140, 520, 640, 150, PANEL, k, stroke=LINE, r=10)
    for i, lab in enumerate(["cockpit", "checklists", "failures"]):
        kk = ap(t, cu[1] + 1.2 + i * .6); cx = 250 + i * 210
        ctx.new_path(); ctx.arc(cx, 585, 42, 0, 2 * math.pi); ctx.set_source_rgba(*GREEN, .25 * kk); ctx.fill_preserve()
        ctx.set_source_rgba(*GREEN, kk); ctx.set_line_width(3); ctx.stroke()
        ctx.move_to(cx, 585); ctx.line_to(cx + 26 * math.cos(-.8 + i), 585 + 26 * math.sin(-.8 + i)); ctx.stroke()
        text(ctx, cx, 655, lab, 21, TXT, kk, bold=True, align="c")
    for i, s in enumerate(["real shape: 3 clusters, tiers, budgets", "real checklists: a gate after every layer", "real failures: break/fix drills"]):
        kk = ap(t, cu[1] + 1.4 + i * .6)
        check(ctx, 125, 712 + i * 48, GREEN, kk); text(ctx, 165, 732 + i * 48, s, 23, TXT, kk)
    # mapping table
    b = ap(t, cu[2])
    box(ctx, 880, 210, 960, 660, PANEL, b, stroke=LINE)
    text(ctx, 910, 262, "datacenter", 24, MUT, b, bold=True)
    text(ctx, 1360, 262, "simulated here by", 24, GREEN, b, bold=True)
    rows = [("platform cluster", "kubeadm root cluster"), ("a cluster per team", "vCluster dev-lab · dev-llms"),
            ("hard budgets per cluster", "root ResourceQuotas"), ("production tier", "LLM stack · llm-serving"),
            ("batch / training tier", "batch · Kueue gangs"), ("API gateway", "Traefik on .115")]
    for i, (dc, sim) in enumerate(rows):
        k = ap(t, cu[2] + .4 + i * .8); y = 290 + i * 94
        box(ctx, 900, y, 920, 80, (0.03, 0.04, 0.055), k, stroke=LINE, r=10)
        text(ctx, 925, y + 50, dc, 24, TXT, k, bold=True)
        text(ctx, 1320, y + 50, "→", 26, MUT, k)
        text(ctx, 1360, y + 50, sim, 24, GREEN, k, bold=True)

def sc_whole(ctx, t, c):
    cu = [x[0] for x in c]
    b = ap(t, cu[0] + .2)
    group(ctx, 360, 110, 1500, 810, "dgx-spark-1 · DGX OS 7 · GB10 · 128 GB UMA (~121.7 GiB usable)", b, col=TEAL, bottom=True)
    group(ctx, 385, 130, 1450, 650, "root cluster · kubeadm v1.36 · master + worker", b, col=BLUE, bottom=True)
    node(ctx, 385, 800, 1450, 70, GREEN, "GB10 · 15 time-slices  ·  NVMe 4 TB /data/k8s · model-cache", a=b)
    k = ap(t, cu[0] + .5)
    node(ctx, 30, 130, 300, 110, GRAY, "MacBook", "kubectl · 3 contexts", a=k)
    arrow(ctx, [(330, 205), (410, 205)], LGRAY, 1, t, cu[0] + .9, flow=False)
    # management plane
    k = ap(t, cu[1])
    group(ctx, 20, 280, 320, 360, "management plane", k, col=AMBER, dash=[8, 5], bottom=True)
    node(ctx, 40, 300, 280, 100, AMBER, "sema01", ".210 · Semaphore", a=ap(t, cu[1] + .3))
    node(ctx, 40, 450, 280, 100, AMBER, "vault01", ".211 · SSH CA", a=ap(t, cu[1] + 1.2))
    arrow(ctx, [(180, 400), (180, 446)], AMBER, 1, t, cu[1] + 1.5, flow=False, lw=2)
    text(ctx, 180, 585, "15-min certs", 19, AMBER, ap(t, cu[1] + 1.8), mono=True, align="c")
    arrow(ctx, [(320, 350), (372, 350), (372, 300), (410, 300)], AMBER, 1, t, cu[1] + 2.2, flow=False, lw=2)
    # root contents
    k = ap(t, cu[2])
    node(ctx, 410, 160, 330, 95, BLUE, "API server", "RBAC · APF · audit", a=k)
    cyl(ctx, 770, 152, 220, 110, AMBER, "etcd", "snapshots / 6 h", a=ap(t, cu[2] + .3))
    node(ctx, 1020, 160, 330, 95, GREEN, "GPU Operator", "device plugin × 15 slices", a=ap(t, cu[2] + .5))
    group(ctx, 410, 285, 940, 175, "platform · 3 CPU · ~11.7 GiB · 2 slices", ap(t, cu[2] + .7), col=PURP)
    chips_wrap(ctx, 430, 330, 900, ["Cilium · kube-proxy", "MetalLB .110–.119", "Prometheus · Grafana", "metrics-server", "Kueue · KEDA", "platform-tools"],
               PURP, t, cu[2] + .9, .2)
    group(ctx, 410, 480, 940, 255, "LLM stack · root namespaces · shared pool ~90 GiB", ap(t, cu[2] + 1.8), col=GREEN)
    node(ctx, 435, 530, 270, 110, PURP, "Traefik .115", "Ingress + Gateway API", a=ap(t, cu[2] + 2.2))
    node(ctx, 735, 530, 290, 110, GREEN, "llm-serving", "8 CPU · 6 slices", a=ap(t, cu[2] + 2.5))
    node(ctx, 1055, 530, 270, 110, GREEN, "batch", "Kueue spark-cq", a=ap(t, cu[2] + 2.8))
    arrow(ctx, [(705, 585), (731, 585)], PURP, 1, t, cu[2] + 2.7, flow=False, lw=2)
    text(ctx, 880, 695, "mock-llm · vLLM · Triton · Qdrant", 20, TXT, ap(t, cu[2] + 3), mono=True, align="c")
    # vClusters
    for j, (nm, ip, pods) in enumerate([("dev-lab", ".111", "tenant-alpha · beta · lab-tools"), ("dev-llms", ".112", "llm-sandbox")]):
        k = ap(t, cu[3] + j * .6); y = 160 + j * 300
        group(ctx, 1368, y, 457, 280, "vc-" + nm + " · 2 CPU · 4Gi · 2 slices", k, dash=[8, 5], bottom=True)
        node(ctx, 1390, y + 20, 412, 90, GRAY, "vCluster " + nm, "API + SQLite + syncer · " + ip, a=k)
        node(ctx, 1390, y + 125, 412, 80, (0.30, 0.33, 0.37), "tenant pods", pods, a=ap(t, cu[3] + .4 + j * .6))
    arrow(ctx, [(1390, 225), (1358, 225), (1358, 140), (575, 140), (575, 158)], LGRAY, 1, t, cu[3] + 1.3, "syncers → root API", (960, 140))
    # second Spark
    k = ap(t, cu[4])
    group(ctx, 20, 680, 320, 200, "optional", k, col=GREEN, dash=[8, 5], bottom=True)
    text(ctx, 40, 730, "dgx-spark-2", 26, TXT, k, bold=True)
    text(ctx, 40, 770, "kubeadm join · +15 slices", 20, MUT, k)
    text(ctx, 40, 805, "CX-7 200 GbE", 20, MUT, k)
    arrow(ctx, [(340, 780), (382, 780)], GREEN, k, t, cu[4] + .5, flow=False, dash=[6, 4], lw=2)

BLANES = [("MacBook", (0.24, 0.26, 0.29)), ("sema01\nSemaphore", AMBER), ("vault01", AMBER), ("dgx-spark-1", TEAL),
          ("root API\n:6443", BLUE), ("dev-lab-0\n.111", GRAY)]
BMSGS = [(1, 0, 1, "run template 19.1 Kubernetes"), (1, 1, 2, "AppRole → sign SSH key (15 min)"), (1, 1, 3, "SSH svc-ansible: containerd · kubeadm init"),
         (2, 1, 4, "helm: Cilium · MetalLB .110–.119"), (2, 1, 1, "kubeconfig: context spark-root"),
         (3, 0, 1, "run 20.1 GPU Operator · 20.2 vClusters"), (3, 1, 4, "GPU Operator · helm loft/vcluster 0.37.1 ×2"),
         (3, 4, 5, "dev-lab-0 · LB .111"), (3, 1, 1, "merge contexts dev-lab, dev-llms"),
         (4, 0, 1, "tools/fetch-kubeconfig.sh sema01"), (4, 0, 4, "install-addons.sh · apply-lab.sh root"), (4, 0, 5, "apply-lab.sh dev-lab · verify.sh")]

def sc_build(ctx, t, c):
    lx = [210 + i * 300 for i in range(6)]
    seqdiag(ctx, t, c, BLANES, BMSGS, lx, top=110, bottom=900, y0=235, step=54, lane_w=230)

CAP = [("CPU", 20, "20 cores", [3, 3, 2, 2, 10], ["3", "3", "2", "2", "10"]),
       ("memory GiB", 121.7, "~121.7 GiB usable", [12, 11.7, 4, 4, 90], ["12", "11.7", "4", "4", "~90 shared"]),
       ("GPU slices", 15, "15 time-slices", [0, 2, 2, 2, 9], ["", "2", "2", "2", "9"])]
CAPC = [(0.24, 0.26, 0.29), PURP, GRAY, (0.36, 0.40, 0.45), GREEN]
CAPCUE = [1, 1, 1, 1, 2]

def sc_capacity(ctx, t, c):
    cu = [x[0] for x in c]
    X, Wd = 360, 1460
    b = ap(t, cu[0] + .3)
    lg = ["kubelet reserve", "platform", "vc-dev-lab", "vc-dev-llms", "LLM stack (serving + batch)"]
    lx = 360
    for i, n in enumerate(lg):
        k = max(ap(t, cu[CAPCUE[i]]), b * .3)
        square(ctx, lx, 140, CAPC[i], 26, k); lx += 38
        lx += text(ctx, lx, 162, n, 23, TXT, k, bold=True) + 34
    for r, (lab, tot, tl, vals, labs) in enumerate(CAP):
        y = 230 + r * 175
        text(ctx, 110, y + 55, lab, 28, TXT, b, bold=True)
        box(ctx, X, y, Wd, 90, (0.03, 0.04, 0.055), b, stroke=LINE, r=8)
        text(ctx, X + Wd, y - 14, tl, 22, MUT, b, align="r")
        x = X; sc_ = Wd / tot
        for i, v in enumerate(vals):
            w = v * sc_
            k = ap(t, cu[CAPCUE[i]] + .3 + i * .4, .6)
            if v and k > 0:
                box(ctx, x + 2, y + 4, w - 4, 82, CAPC[i], k, r=6)
                fc = (0, 0, 0) if CAPC[i] == GREEN else (1, 1, 1)
                text(ctx, x + w / 2, y + 56, labs[i], 26, fc, k, bold=True, align="c")
            x += w
    k = ap(t, cu[2] + 1.5)
    text(ctx, X + Wd - 5, 230 + 90 + 32, "llm-serving 8 · batch 2", 21, GREEN, k, align="r")
    text(ctx, X + Wd - 5, 230 + 350 + 90 + 32, "llm-serving 6 · batch 3", 21, GREEN, k, align="r")
    k = ap(t, cu[3])
    box(ctx, 110, 760, 1710, 100, (0.20, 0.07, 0.07), k, stroke=RED)
    text(ctx, 150, 806, "CPU and slices: split exactly · memory: one shared pool, request = limit", 27, TXT, k, bold=True)
    text(ctx, 150, 842, "a pod that doesn't fit waits Pending; it never squeezes a running model", 22, AMBER, k)

def sc_gates(ctx, t, c):
    cu = [x[0] for x in c]
    text(ctx, 100, 165, "Build order: every layer ends with a gate", 38, TXT, ap(t, cu[0] + .2), bold=True)
    pos = []
    for i in range(10):
        r = i // 5; j = i % 5 if r == 0 else 4 - i % 5
        pos.append((110 + j * 350, 220 + r * 270))
    for i, (n, name, sub, col) in enumerate(GATES):
        x, y = pos[i]; k = ap(t, cu[1] + .1 + i * .6)
        box(ctx, x, y + (1 - k) * 14, 290, 200, PANEL, k, stroke=col, lw=3)
        ctx.arc(x + 40, y + 45, 22, 0, 2 * math.pi); ctx.set_source_rgba(*col, k); ctx.fill()
        text(ctx, x + 40, y + 54, n, 24, (0, 0, 0) if col == GREEN else (1, 1, 1), k, bold=True, align="c")
        para(ctx, x + 75, y + 54, name, 200, 24, TXT, k, lh=1.2, bold=True)
        para(ctx, x + 22, y + 130, sub, 250, 19, MUT, k, mono=True)
        g = ap(t, cu[1] + .5 + i * .6)
        check(ctx, x + 250, y + 160, GREEN, g, 20)
        if i:
            px, py = pos[i - 1]
            if i == 5: arrow(ctx, [(px + 145, py + 200), (x + 145, y - 4)], MUT, k, t, cu[1] + .1 + i * .6, flow=False, lw=2)
            elif i < 5: arrow(ctx, [(px + 290, py + 100), (x - 4, y + 100)], MUT, k, t, cu[1] + .1 + i * .6, flow=False, lw=2)
            else: arrow(ctx, [(px, py + 100), (x + 294, y + 100)], MUT, k, t, cu[1] + .1 + i * .6, flow=False, lw=2)
    k = ap(t, cu[2])
    box(ctx, 110, 760, 1690, 100, (0.20, 0.07, 0.07), k, stroke=RED)
    text(ctx, 150, 806, "a gate fails → stop and fix it", 28, TXT, k, bold=True)
    text(ctx, 150, 842, "later layers hide earlier faults · §8 lists the usual cause for every gate", 22, AMBER, k)

TASKS = [("0", "Toolchain", "mac"), ("1", "Root cluster", "mac+spark"), ("2", "Hardening", "mac+spark"), ("3", "Add-ons + vClusters", "mac"),
         ("4–5", "Tenancy + workloads", "mac"), ("6", "GPU", "mac"), ("7", "Serving", "mac"), ("8", "Batch", "mac"), ("9", "Operations", "mac")]
LAB_TITLE = "Lab · build the whole platform, gate by gate"
LAB_SUB = "medium risk: everything is rebuildable (19.2 Reset → 19.1 → 20.1 → 20.2)"

def sc_labintro(ctx, t, c):
    text(ctx, 120, 190, LAB_TITLE, 44, TXT, ap(t, .2), bold=True)
    text(ctx, 120, 240, LAB_SUB, 26, MUT, ap(t, .4))
    for i, (n, name, wh) in enumerate(TASKS):
        b = ap(t, .6 + i * .2); x = 120 + (i % 5) * 340; y = 290 + (i // 5) * 265
        box(ctx, x, y + (1 - b) * 14, 315, 245, PANEL, b, stroke=LINE)
        text(ctx, x + 24, y + 55, "Task " + n, 24, MUT, b, bold=True)
        para(ctx, x + 24, y + 98, name, 270, 28, TXT, b, lh=1.15, bold=True)
        k = ap(t, c[1][0] + .3 + i * .15)
        for j, wh1 in enumerate(wh.split("+")):
            where_badge(ctx, x + 24, y + 150 + j * 44, wh1, max(b * .35, k), size=18)
    b = ap(t, c[1][0] + 2)
    square(ctx, 1500, 630, BLUE, 26, b); text(ctx, 1540, 652, "Run", 24, TXT, b)
    square(ctx, 1500, 680, GREEN, 26, b); text(ctx, 1540, 702, "Expected", 24, TXT, b)

TERMS = {
 "t0": dict(title="Task 0 · Toolchain", where="mac", path="any folder", items=[
   (0, "cmd", "git clone https://github.com/cloudone365/technical-depth.git && cd \"technical-depth/02-Kubernetes/lab\""),
   (0, "where", ("mac", "02-Kubernetes/lab")),
   (0, "cmd", "pip install yamllint shellcheck-py pyyaml     # in a venv; plus kubectl, helm, kubeconform, promtool"),
   (0, "cmd", "tests/run-local-checks.sh"),
   (0, "out", ["== yamllint …", "== kustomize build + kubeconform …", "== budgets add up", "…", "budget check OK", "== mock-llm functional …"]),
   (1, "out", ["== helm template", "vclusters/dev-lab.yaml OK", "vclusters/dev-llms.yaml OK", "…", "ALL LOCAL CHECKS PASSED"])],
   side=[("git clone … && cd …", "the lab folder on your MacBook", 0), ("pip install …", "linters in a venv; kubectl, helm, kubeconform, promtool too", 1),
         ("tests/run-local-checks.sh", "lint, kubeconform, budgets, mock LLM, helm template; nothing installed", 2),
         ("[PASS] gate", "ALL LOCAL CHECKS PASSED · stops at the first failing step", 3)]),
 "t1": dict(title="Task 1 · Root cluster (01-Ansible, from Semaphore)", where="mac", path="01-Ansible/lab (venv active)", items=[
   (0, "out", ["# Semaphore · project spark-lab: run 19.1 Kubernetes, then 20.1 GPU Operator", "# both task logs end in failed=0"]),
   (0, "cmd", "tools/fetch-kubeconfig.sh sema01                    # → .cache/"),
   (0, "cmd", "export KUBECONFIG=$PWD/.cache/kubeconfig-spark-lab.yaml"),
   (1, "where", ("spark", "~/technical-depth/02-Kubernetes/lab")),
   (1, "cmd", "cd ~/technical-depth/02-Kubernetes/lab"),
   (1, "cmd", "scripts/preflight.sh"),
   (1, "out", ["[PASS] kubeadm v1.36.8", "[PASS] dgx-spark-1 schedulable (no control-plane taint)", "[PASS] dgx-spark-1 allocatable nvidia.com/gpu=15 (time-slices)",
               "[PASS] MetalLB pool lab-pool (192.168.0.110–119)", "[PASS] MemTotal 121 GiB (unified CPU+GPU pool)", "[....] dev-lab: not reachable yet", "…",
               "… passed, … warnings, 0 failed"])],
   side=[("19.1 + 20.1 (Semaphore)", "kubeadm root, Cilium, MetalLB, GPU Operator: 15 slices", 0), ("fetch-kubeconfig.sh sema01", "kubeconfig with context spark-root", 0),
         ("export KUBECONFIG=…", "kubectl now talks to the root", 1), ("scripts/preflight.sh (Spark)", "read-only host + cluster checks; vCluster lines are info", 3)]),
 "t2": dict(title="Task 2 · Control plane hardening", where="mac", path="any folder", items=[
   (0, "cmd", "kubectl --context spark-root get secrets -A -o json | kubectl --context spark-root replace -f - >/dev/null"),
   (0, "out", ["# no output, no error"]),
   (1, "where", ("spark", "~/technical-depth/02-Kubernetes/lab")),
   (1, "cmd", "scripts/etcd-drill.sh status && scripts/etcd-drill.sh snapshot"),
   (1, "out", ["…   dgx-spark-1   …   IS LEADER   true   …", "# alarms: none", "…   TOTAL KEYS   …", "saved /var/lib/etcd-snapshots/etcd-dgx-spark-1-…-drill.db"]),
   (1, "cmd", "systemctl list-timers etcd-snapshot.timer"),
   (1, "out", ["NEXT   …   UNIT                  ACTIVATES", "…      …   etcd-snapshot.timer   etcd-snapshot.service    # ≤ 6 h away"])],
   side=[("get secrets | replace -f -", "rewrites every Secret with the current encryption key", 0), ("etcd-drill.sh status", "1 member, leader, no alarms", 1),
         ("etcd-drill.sh snapshot", "one on-demand …-drill.db", 1), ("list-timers etcd-snapshot.timer", "the next snapshot is at most 6 h away", 2)]),
 "t3": dict(title="Task 3 · Platform add-ons and vClusters", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "scripts/install-addons.sh all          # storage metrics-server kps vclusters traefik kueue keda"),
   (0, "out", ["…", "192.168.0.115", "…", "deployment \"keda-operator\" successfully rolled out"]),
   (1, "cmd", "kubectl --context spark-root get pods -A | grep -vE 'Running|Completed|^NAMESPACE' || echo 'root: all pods Running/Completed'"),
   (1, "out", ["root: all pods Running/Completed"]),
   (1, "cmd", "scripts/verify.sh vclusters"),
   (1, "out", ["[PASS] dev-lab root budget: 2 4Gi 2", "[PASS] dev-llms root budget: 2 4Gi 2", "…", "[FAIL] dev-lab RuntimeClass nvidia missing",
               "[FAIL] dev-llms RuntimeClass nvidia missing", "9 passed, 0 warnings, 2 failed      # expected until Task 4–5"])],
   side=[("install-addons.sh all", "seven add-ons on the root, storage first; safe to re-run", 0), ("get pods -A | grep -vE …", "nothing outside Running/Completed", 1),
         ("verify.sh vclusters", "budgets 2 4Gi 2; only RuntimeClass fails", 2), ("also check", "Traefik on 192.168.0.115 · Grafana on :32000", 2)]),
 "t45": dict(title="Task 4–5 · Tenancy, policies and workloads", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "scripts/apply-lab.sh                   # root (incl. root-llms) → dev-lab → dev-llms"),
   (0, "out", ["…", "… passed, … warnings, 0 failed"]),
   (1, "cmd", "scripts/verify.sh platform vclusters llm-budget tenancy admission storage"),
   (1, "out", ["[PASS] llm-serving serving-budget: 8 90Gi 6", "[PASS] batch batch-budget: 2 12Gi 3", "[PASS] Kueue spark-cq: 2 12Gi 3",
               "[PASS] tenant-alpha quota limits.cpu: 500m", "[PASS] admission: … allowed   (12 lines, all PASS)", "[PASS] StorageClasses: local-path local-nvme local-nvme-retain",
               "[....] model-cache is 'Pending'", "… passed, … warnings, 0 failed"])],
   side=[("apply-lab.sh", "root + LLM stack, then dev-lab, then dev-llms; [WARN] skip if CRDs are missing", 0),
         ("verify.sh … admission …", "budgets, tenancy, server-side dry runs: nothing created", 1),
         ("[....] model-cache Pending", "binds on first use (Task 7): information, not a failure", 1)]),
 "t6": dict(title="Task 6 · GPU", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "scripts/verify.sh gpu                  # gpu-smoke from inside dev-lab"),
   (0, "out", ["[PASS] …", "[PASS] …", "[PASS] …", "[PASS] gpu-smoke: GPU 0: NVIDIA GB10 (UUID: GPU-…)", "… passed, … warnings, 0 failed"]),
   (1, "cmd", "kubectl --context spark-root apply -f manifests/root/70-gpu/gemm-solo.yaml"),
   (1, "cmd", "kubectl --context spark-root -n platform-tools logs -f job/gemm-solo"),
   (1, "out", ["{\"device\": \"NVIDIA GB10\", \"cc\": \"12.1\", \"tflops\": …, \"mem_total_gib\": 121.7, \"mem_free_gib\": …}",
               "# record tflops: tens; ≈ 46.6 host baseline on this lab's Spark"])],
   side=[("verify.sh gpu", "gb10 label, 15 slices, validator, gpu-smoke in tenant-beta", 0), ("apply -f gemm-solo.yaml", "8192 × 8192 bf16 matmul ×50 on one slice", 1),
         ("logs -f job/gemm-solo", "one JSON line; the first run pulls ~10 GB", 2)]),
 "t7": dict(title="Task 7 · Serving", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "kubectl --context spark-root apply -f manifests/root-llms/60-storage/model-prefetch-job.yaml"),
   (0, "cmd", "kubectl --context spark-root -n llm-serving wait --for=condition=complete job/model-prefetch --timeout=30m"),
   (0, "out", ["job.batch/model-prefetch condition met"]),
   (1, "cmd", "kubectl --context spark-root apply -k manifests/root-llms/90-serving/vllm"),
   (1, "cmd", "kubectl --context spark-root -n llm-serving rollout status deploy/vllm --timeout=30m"),
   (1, "out", ["deployment \"vllm\" successfully rolled out"]),
   (1, "cmd", "scripts/verify.sh ingress serving"),
   (1, "out", ["[PASS] Traefik LoadBalancer IP 192.168.0.115", "[PASS] Ingress llm.lab.local/v1/models → 200", "[PASS] SSE streaming through ingress: … events",
               "[PASS] mock-llm ready", "[PASS] vLLM answered a chat completion"])],
   side=[("apply … model-prefetch-job", "Qwen2.5-0.5B-Instruct → model-cache; the PVC binds", 0), ("wait … job/model-prefetch", "condition met (up to 30 min)", 1),
         ("apply -k 90-serving/vllm", "1 slice · 32 Gi, request = limit · util 0.20", 2), ("verify.sh ingress serving", "SSE via .115 + one chat completion", 4)]),
 "t8": dict(title="Task 8 · Batch", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "tests/kueue-gang-test.sh"),
   (0, "out", ["workloads: gang-a=True gang-b=False", "jobs: gang-a=false gang-b=true", "PASS: one gang admitted whole, the other held whole (no partial start)"]),
   (1, "cmd", "kubectl --context spark-root apply -k manifests/root-llms/80-distributed/base"),
   (1, "cmd", "kubectl --context spark-root -n batch logs -f -l job-name=ddp --prefix"),
   (1, "out", ["… backend=gloo world=2 device=cpu", "… size        algbw_GB/s   busbw_GB/s", "… 1 MiB       …            …", "… …", "… 1 GiB       …            …",
               "… correctness OK: sum(1..2) = 3.0"])],
   side=[("kueue-gang-test.sh", "2 gangs × 3 pods × 1 slice: one admitted whole", 0), ("apply -k 80-distributed/base", "DDP: 2 ranks × 1 CPU · 6 Gi · 1 slice", 1),
         ("logs -f -l job-name=ddp", "all-reduce 1 MiB → 1 GiB with gloo", 2)]),
 "t9": dict(title="Task 9 · Operations", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "kubectl --context spark-root apply -k manifests/root/95-observability"),
   (0, "cmd", "scripts/verify.sh observability"),
   (0, "out", ["[PASS] Prometheus: … targets up        # 5 or more", "[PASS] … model-server targets …", "[PASS] Grafana dashboard ConfigMap", "… passed, … warnings, 0 failed"]),
   (1, "cmd", "scripts/collect-diag.sh                     # know how to produce a bundle before you need one"),
   (1, "out", ["[PASS] wrote diag-….tar.gz (…)"]),
   (1, "cmd", "scripts/breakfix.sh list                    # then do at least three drills (Chapters 26/27)"),
   (1, "out", ["# nothing is injected until you run inject", "# after each drill: breakfix.sh reset <NN> and a clean verify.sh"])],
   side=[("apply -k 95-observability", "node_exporter target, ServiceMonitors, alert rules, dashboard", 0), ("verify.sh observability", "targets up · model servers · dashboard", 1),
         ("collect-diag.sh", "read-only bundle from all three API servers", 2), ("breakfix.sh list", "the scenarios; at least three drills", 3)]),
}

def sc_end(ctx, t, c):
    t0, t1 = c[0][0], c[1][0]
    text(ctx, 120, 180, "If a gate fails", 36, AMBER, ap(t, t0), bold=True)
    items = [("a vCluster never Ready", "its PVC is Pending: storage wasn't installed first"),
             ("vLLM Pending · Insufficient memory", "the shared ~90 GiB pool is full: stop a model or wait"),
             ("DDP hangs", "Kueue not on the root; one Spark needs BACKEND=gloo")]
    for i, (h, d) in enumerate(items):
        b = ap(t, t0 + .4 + i * 3.0)
        box(ctx, 120, 205 + i * 128, 900, 112, PANEL, b, stroke=AMBER)
        text(ctx, 150, 250 + i * 128, h, 27, TXT, b, bold=True)
        text(ctx, 150, 290 + i * 128, d, 22, MUT, b)
    text(ctx, 1090, 180, "You can now…", 36, GREEN, ap(t, t0 + .2), bold=True)
    checks = ["pass every gate, in order", "say which cluster an object lives in", "rebuild the platform in under an hour",
              "back up etcd and a vCluster", "plan for dgx-spark-2"]
    for i, s in enumerate(checks):
        b = ap(t, t0 + .4 + i * .3)
        check(ctx, 1095, 210 + i * 62, GREEN, b); text(ctx, 1140, 232 + i * 62, s, 25, TXT, b)
    b = ap(t, t1)
    box(ctx, 120, 610, 1680, 220, (0.06, 0.12, 0.2), b, stroke=BLUE, lw=3)
    text(ctx, 170, 690, "NEXT", 26, MACC, b, bold=True)
    text(ctx, 170, 755, "Chapter 06 · kube-controller-manager & controllers", 52, TXT, b, bold=True)
    text(ctx, 170, 805, "the control loops that keep all of this reconciled", 26, MUT, b)

DRAW = dict(title=sc_title, idea=sc_idea, whole=sc_whole, build=sc_build, capacity=sc_capacity, gates=sc_gates, labintro=sc_labintro, end=sc_end)
SECTION = dict(title="Intro", idea="The big idea", whole="The whole picture", build="One build", capacity="Capacity plan", gates="Gates",
               labintro="Lab", t0="Lab · Task 0", t1="Lab · Task 1", t2="Lab · Task 2", t3="Lab · Task 3", t45="Lab · Task 4–5", t6="Lab · Task 6",
               t7="Lab · Task 7", t8="Lab · Task 8", t9="Lab · Task 9", end="Wrap-up")

def where_badge(ctx, x, y, where, a=1.0, size=22):
    col = SPARKC if where == "spark" else MACC
    s = "▶ dgx-spark-1" if where == "spark" else "▶ MacBook"
    font(ctx, size, bold=True, mono=True); w = tw(ctx, s) + 24
    box(ctx, x, y, w, size + 18, col, a, fa=.18, stroke=col, r=8)
    text(ctx, x + 12, y + size + 3, s, size, col, a, bold=True, mono=True)
    return w

# ---------- terminal scenes (ch01 engine; adds: ("where", (host, path)) items for a host switch mid-scene,
# side entries (cmd, what, cmd_index) to pin a side card to a command, red "Error" lines) ----------
def term_style(line):
    if line.startswith("[PASS]"): return GREEN
    if line.startswith("[WARN]"): return AMBER
    if line.startswith("[FAIL]") or line.startswith(("Error", "error")): return RED
    if line.startswith("[....]") or line.startswith("#") or line.startswith("…"): return MUT
    return (0.80, 0.83, 0.87)

def host_label(where, path):
    return ("▶ dgx-spark-1 (ssh dgx-spark-1) · " if where == "spark" else "▶ MacBook · ") + path

def build_term(spec, c):
    """Returns list of (start_time, kind, text, type_dur) with times from cue starts."""
    ev, cur, last_cue = [], 0, -1
    for cue, kind, val in spec["items"]:
        if cue != last_cue:
            cur = max(cur, c[cue][0] + (.4 if cue == 0 else 0)); last_cue = cue
        if kind == "cmd":
            d = min(1.6, .25 + len(val) * .018)
            ev.append((cur, "cmd", val, d)); cur += d + .35
        elif kind == "where":
            ev.append((cur, "where", val, 0))
            ev.append((cur, "out", "# " + host_label(*val), 0)); cur += .45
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
    ev = build_term(spec, c)
    where, path = spec["where"], spec["path"]
    for e in ev:
        if e[1] == "where" and t >= e[0]: where, path = e[2]
    wc = SPARKC if where == "spark" else MACC
    text(ctx, X + 110, Y + 31, host_label(where, path), 19, wc, a, bold=True, mono=True)
    # Run badge
    square(ctx, X + Wt - 210, Y + 13, BLUE, 22, a); text(ctx, X + Wt - 178, Y + 31, "Run", 19, TXT, a, bold=True)
    shown_out = any(e[1] == "out" and t >= e[0] and not e[2].startswith("#") for e in ev)
    if shown_out:
        k = ap(t, min(e[0] for e in ev if e[1] == "out" and not e[2].startswith("#")))
        square(ctx, X + Wt - 130, Y + 13, GREEN, 22, k); text(ctx, X + Wt - 98, Y + 31, "Expected", 19, TXT, k, bold=True)
    FS, LH = 20, 29
    font(ctx, FS, mono=True); cw = tw(ctx, "M"); maxc = int((Wt - 50) / cw)
    rows = []
    for st, kind, val, d in ev:
        if t < st: break
        if kind == "where": continue
        if kind == "cmd":
            n = int(len(val) * min(1, (t - st) / d)); s = "$ " + val[:n]
            parts = [s[i:i + maxc] for i in range(0, max(len(s), 1), maxc)]
            for p in parts: rows.append((p, (0.95, 0.96, 0.97), True))
            if (t - st) < d + .3 and int(t * 2.5) % 2 == 0: rows.append(("CURSOR", None, None))
        else:
            parts = [val[i:i + maxc] for i in range(0, len(val), maxc)] or [""]
            col = SPARKC if val.startswith("# ▶ dgx") else MACC if val.startswith("# ▶ Mac") else term_style(val)
            for p in parts: rows.append((p, col, False))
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
    for i, ent in enumerate(spec["side"]):
        cmd, what = ent[0], ent[1]
        idx = ent[2] if len(ent) > 2 else i
        tt = cmd_times[min(idx, len(cmd_times) - 1)] if cmd_times else 0
        if idx >= len(cmd_times): tt = ev[-1][0] if ev else 0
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
    text(ctx, 60, 50, HEADER, 22, MUT)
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
