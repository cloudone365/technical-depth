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

# ---------- scene drawings · Chapter 02 ----------
HEADER = "02-Kubernetes · Chapter 02 · etcd Database Deep Dive"

def sc_title(ctx, t, c):
    a = ap(t, .2, .8)
    text(ctx, 140, 300, "02-KUBERNETES  ·  PART I  ·  CONTROL PLANE & THE NESTED LAB", 24, GREEN, a, bold=True)
    text(ctx, 140, 400, "Chapter 02", 92, TXT, a, bold=True)
    text(ctx, 140, 480, "etcd Database Deep Dive", 52, TXT, ap(t, .5, .8))
    text(ctx, 140, 545, "Raft, MVCC, quotas, backups & disaster recovery", 52, MUT, ap(t, .7, .8))
    chips = [("2 h", BLUE), ("Risk: medium (restore rolls the root back)", AMBER),
             ("Clusters: spark-root · dev-lab · dev-llms", PURP), ("dgx-spark-1 · Docker sandbox", GREEN)]
    x = 140
    for i, (s, col) in enumerate(chips):
        b = ap(t, 1.0 + i * .2)
        font(ctx, 24, bold=True); w = tw(ctx, s) + 40
        box(ctx, x, 610, w, 52, col, b, fa=.22, stroke=col, r=26)
        text(ctx, x + 20, 645, s, 24, TXT, b, bold=True); x += w + 18
    t1 = c[1][0]
    hops = [("kube-apiserver", BLUE), ("etcd leader", AMBER), ("WAL + fsync", AMBER), ("bbolt db", AMBER), ("snapshot", GREEN), ("off-box copy", GRAY)]
    x0, y0, bw, sp = 140, 760, 230, 280
    for i, (s, col) in enumerate(hops):
        b = ap(t, t1 + .3 + i * .45)
        node(ctx, x0 + i * sp, y0, bw, 70, col, s, a=b)
        if i: arrow(ctx, [(x0 + i * sp - 46, y0 + 35), (x0 + i * sp - 4, y0 + 35)], MUT, b, t, t1 + .3 + i * .45, flow=False)

def sc_idea(ctx, t, c):
    cu = [x[0] for x in c]
    # source of truth
    b = ap(t, cu[0] + .2)
    box(ctx, 80, 130, 860, 370, PANEL, b, stroke=AMBER, lw=3)
    text(ctx, 120, 190, "etcd = the root's only source of truth", 32, TXT, b, bold=True)
    items = ["Deployments", "Secrets", "root quotas", "CiliumNetworkPolicies", "GPU Operator ClusterPolicy", "vCluster StatefulSets", "the LLM stack"]
    x, y = 120, 240
    for i, s in enumerate(items):
        k = ap(t, cu[0] + .6 + i * .25)
        font(ctx, 22, bold=True); w = tw(ctx, s) + 32
        if x + w > 900: x = 120; y += 62
        box(ctx, x, y, w, 46, BLUE if i < 6 else GREEN, k, fa=.25, stroke=BLUE if i < 6 else GREEN, r=23)
        text(ctx, x + 16, y + 31, s, 22, TXT, k, bold=True); x += w + 14
    text(ctx, 120, 460, "lose it → all of these are gone", 24, AMBER, ap(t, cu[0] + 2.5))
    # ledger analogy
    b = ap(t, cu[1])
    box(ctx, 80, 530, 860, 380, (0.10, 0.09, 0.06), b, stroke=AMBER)
    text(ctx, 120, 585, "Analogy · a notary's ledger", 30, TXT, b, bold=True)
    rows = [("rev 1041", "put /registry/pods/…"), ("rev 1042", "put /registry/leases/…"), ("rev 1043", "put /registry/secrets/…")]
    for i, (r, s) in enumerate(rows):
        k = ap(t, cu[1] + .6 + i * .8)
        y = 630 + i * 78
        box(ctx, 120, y, 780, 62, PANEL, k, stroke=LINE, r=8)
        text(ctx, 145, y + 40, r, 24, AMBER, k, bold=True, mono=True)
        text(ctx, 300, y + 40, s, 24, TXT, k, mono=True)
        check(ctx, 850, y + 18, GREEN, k)
    text(ctx, 120, 885, "written in ink (fsync) before it counts · page number = revision", 22, MUT, ap(t, cu[1] + 3))
    # one NVMe
    b = ap(t, cu[2])
    box(ctx, 990, 130, 850, 370, PANEL, b, stroke=TEAL, lw=3)
    text(ctx, 1030, 190, "One NVMe, many writers", 32, TXT, b, bold=True)
    ws = [("etcd WAL", AMBER, .10), ("model downloads (60 GB)", BLUE, .40), ("checkpoints", PURP, .30), ("fio", GRAY, .20)]
    x = 1030
    for i, (s, col, f) in enumerate(ws):
        k = ap(t, cu[2] + .5 + i * .3); w = 770 * f
        box(ctx, x, 230, w - 6, 70, col, k, r=6)
        x += w
    for i, (s, col, f) in enumerate(ws):
        k = ap(t, cu[2] + .5 + i * .3)
        square(ctx, 1030 + (i % 2) * 400, 330 + (i // 2) * 44, col, 24, k)
        text(ctx, 1066 + (i % 2) * 400, 350 + (i // 2) * 44, s, 22, TXT, k)
    k = ap(t, cu[2] + 2.2)
    box(ctx, 1030, 425, 770, 54, (0.12, 0.2, 0.0), k, stroke=GREEN, r=10)
    text(ctx, 1415, 461, "watch fsync latency, not capacity", 26, TXT, k, bold=True, align="c")
    # three databases
    b = ap(t, cu[3])
    box(ctx, 990, 530, 850, 380, PANEL, b, stroke=LINE)
    text(ctx, 1030, 585, "Three databases, not one", 32, TXT, b, bold=True)
    dbs = [("etcd", "spark-root", AMBER), ("SQLite", "dev-lab", GRAY), ("SQLite", "dev-llms", GRAY)]
    for i, (n, s, col) in enumerate(dbs):
        k = ap(t, cu[3] + .4 + i * .4)
        cyl(ctx, 1035 + i * 270, 630, 230, 160, col, n, a=k)
        text(ctx, 1150 + i * 270, 840, s, 24, TXT, k, bold=True, mono=True, align="c")

def sc_hld(ctx, t, c):
    cu = [x[0] for x in c]
    b0 = ap(t, cu[0] + .2)
    group(ctx, 50, 135, 1215, 640, "dgx-spark-1 · kubeadm root control plane (static pods)", b0, col=TEAL, bottom=True)
    node(ctx, 80, 200, 280, 100, BLUE, "kube-apiserver", "etcd-client cert", a=b0)
    # etcd
    b = ap(t, cu[1])
    group(ctx, 570, 160, 670, 335, "etcd-dgx-spark-1 (stacked)", b)
    arrow(ctx, [(360, 250), (600, 250)], BLUE, 1, t, cu[1] + .3, "gRPC :2379 · mTLS", (480, 222))
    k = ap(t, cu[1] + 1)
    box(ctx, 80, 795, 1185, 64, (0.25, 0.18, 0.0), k, stroke=AMBER, r=10)
    text(ctx, 672, 836, "Rule: ONLY the root API server talks to etcd", 24, TXT, k, bold=True, align="c")
    # raft / wal / mvcc / bbolt
    node(ctx, 600, 210, 290, 95, BLUE, "Raft log", "1 member = leader", a=ap(t, cu[2]))
    node(ctx, 930, 210, 290, 95, AMBER, "WAL", "fdatasync per commit", a=ap(t, cu[2] + .4))
    arrow(ctx, [(890, 257), (930, 257)], AMBER, 1, t, cu[2] + .5, flow=False)
    node(ctx, 600, 370, 290, 95, BLUE, "MVCC keyspace", "/registry/… rev N", a=ap(t, cu[2] + 1.2))
    arrow(ctx, [(745, 305), (745, 370)], BLUE, 1, t, cu[2] + 1.3, flow=False)
    node(ctx, 930, 370, 290, 95, AMBER, "bbolt db", "member/snap/db", a=ap(t, cu[2] + 1.8))
    arrow(ctx, [(890, 417), (930, 417)], AMBER, 1, t, cu[2] + 1.9, flow=False)
    # timer / snapshots / off-box
    node(ctx, 600, 550, 290, 95, PURP, "etcd-snapshot.timer", "every 6 h · keep 20", a=ap(t, cu[3]))
    arrow(ctx, [(745, 550), (745, 495)], PURP, 1, t, cu[3] + .3, flow=False)
    cyl(ctx, 930, 540, 290, 115, GREEN, "snapshots", "/var/lib/etcd-snapshots", a=ap(t, cu[3] + .6))
    arrow(ctx, [(890, 597), (930, 597)], PURP, 1, t, cu[3] + .7, flow=False)
    cyl(ctx, 1330, 540, 500, 115, GRAY, "MacBook / NAS / S3", "copy off-box (task 7)", a=ap(t, cu[3] + 1.4))
    arrow(ctx, [(1220, 597), (1330, 597)], GRAY if False else (0.75, 0.78, 0.82), 1, t, cu[3] + 1.5, dash=[8, 6])
    # prometheus
    node(ctx, 80, 390, 280, 100, (0.85, 0.45, 0.05), "Prometheus", "kube-prom-stack", a=ap(t, cu[4]))
    arrow(ctx, [(360, 440), (570, 440)], (0.95, 0.55, 0.15), 1, t, cu[4] + .3, ":2381/metrics", (465, 412))
    # vCluster
    b = ap(t, cu[5])
    group(ctx, 1300, 135, 560, 360, "root ns vc-dev-lab (same: vc-dev-llms)", b, dash=[8, 5], bottom=True)
    node(ctx, 1330, 160, 500, 95, GRAY, "dev-lab-0", "API server + controllers + syncer", a=b)
    cyl(ctx, 1330, 300, 500, 115, AMBER, "SQLite on PVC", "data-dev-lab-0", a=ap(t, cu[5] + .3))
    arrow(ctx, [(1580, 255), (1580, 300)], AMBER, 1, t, cu[5] + .4, flow=False)
    arrow(ctx, [(1310, 207), (1280, 207), (1280, 112), (220, 112), (220, 200)], (0.75, 0.78, 0.82), 1, t, cu[5] + .8,
          "syncer = a root API client", (750, 112))
    arrow(ctx, [(1790, 412), (1790, 540)], (0.75, 0.78, 0.82), 1, t, cu[5] + 1.4, "PVC copy (task 8)", (1660, 518), dash=[8, 6])

RLANES = [("apiserver", BLUE), ("leader", AMBER), ("follower 1", GRAY), ("follower 2", GRAY)]
RMSGS = [(0, 0, 1, "Put /registry/pods/x"),
         (1, 1, 1, "append to WAL + fdatasync"), (1, 1, 2, "AppendEntries(term, index)"), (1, 1, 3, "AppendEntries"),
         (1, 2, 2, "WAL + fdatasync"), (1, 2, 1, "ack"),
         (2, 1, 1, "majority (2 of 3) → commit"), (2, 1, 1, "apply to MVCC / bbolt"), (2, 1, 0, "OK revision N+1"), (2, 3, 1, "ack (late is fine)")]

def sc_raft(ctx, t, c):
    lx = [190, 470, 750, 1030]
    seqdiag(ctx, t, c, RLANES, RMSGS, lx, top=110, bottom=900, y0=230, step=64, lane_w=220)
    # quorum table
    b = ap(t, c[3][0])
    box(ctx, 1220, 130, 640, 520, PANEL, b, stroke=LINE)
    text(ctx, 1255, 190, "Quorum = floor(n/2) + 1", 32, TXT, b, bold=True)
    hdr = ["members", "quorum", "tolerates"]
    for j, h in enumerate(hdr): text(ctx, 1260 + j * 200, 245, h, 22, MUT, b, mono=True)
    rows = [("1", "1", "0", "the root today"), ("2", "2", "0", "worse than 1"), ("3", "2", "1", "kubeadm HA")]
    for i, r in enumerate(rows):
        k = ap(t, c[3][0] + .5 + i * .9); y = 270 + i * 110
        col = AMBER if i == 0 else RED if i == 1 else GREEN
        box(ctx, 1245, y, 590, 92, col, k, fa=.16, stroke=col, r=10)
        for j in range(3): text(ctx, 1290 + j * 200, y + 50, r[j], 36, TXT, k, bold=True)
        text(ctx, 1290, y + 80, r[3], 18, col, k, mono=True)
    b = ap(t, c[4][0])
    box(ctx, 1220, 680, 640, 160, (0.25, 0.18, 0.0), b, stroke=AMBER)
    text(ctx, 1255, 735, "1 member on the Spark:", 28, TXT, b, bold=True)
    text(ctx, 1255, 780, "every write = one fsync", 28, TXT, b, bold=True)
    text(ctx, 1255, 818, "two Sparks still can't give you HA etcd", 21, MUT, b)

def sc_stores(ctx, t, c):
    cols = [("spark-root", "stacked etcd", [("stores in", "/var/lib/etcd"), ("Secrets encrypted?", "yes · aescbc key1"),
                                             ("backed up by", "etcd-snapshot.timer + off-box"), ("restored by", "etcd-drill.sh restore")], BLUE, 1),
            ("dev-lab", "SQLite", [("stores in", "PVC data-dev-lab-0 · 5 Gi"), ("Secrets encrypted?", "no"),
                                    ("backed up by", "PVC copy (scale to 0)"), ("restored by", "replace the PVC contents")], GRAY, 2),
            ("dev-llms", "SQLite", [("stores in", "PVC data-dev-llms-0 · 5 Gi"), ("Secrets encrypted?", "no"),
                                     ("backed up by", "PVC copy (scale to 0)"), ("restored by", "replace the PVC contents")], GRAY, 2)]
    for i, (n, k_, rows, col, cue) in enumerate(cols):
        b = ap(t, c[cue][0] + (i - 1) * .4 if i else c[cue][0]); x = 110 + i * 590; y = 130 + (1 - b) * 16
        if i == 0: b = ap(t, c[1][0])
        box(ctx, x, y, 540, 480, PANEL, b, stroke=col, lw=3)
        box(ctx, x, y, 540, 80, col, b, fa=.85, r=14)
        text(ctx, x + 30, y + 52, n, 36, (1, 1, 1), b, bold=True)
        text(ctx, x + 510, y + 50, k_, 22, (1, 1, 1), b * .85, align="r")
        for j, (lab, val) in enumerate(rows):
            text(ctx, x + 30, y + 135 + j * 92, lab, 20, MUT, b, mono=True)
            vc = (GREEN if val.startswith("yes") else RED if val == "no" else TXT)
            text(ctx, x + 30, y + 170 + j * 92, val, 25, vc, b, bold=(j == 1))
    b = ap(t, c[3][0])
    box(ctx, 110, 660, 1720, 160, (0.06, 0.12, 0.2), b, stroke=BLUE, lw=3)
    text(ctx, 150, 720, "etcd restore", 30, MACC, b, bold=True)
    arrow(ctx, [(370, 710), (470, 710)], MACC, b, t, c[3][0] + .3, flow=False)
    text(ctx, 490, 720, "root objects roll back (LLM stack included)", 30, TXT, b, bold=True)
    text(ctx, 490, 775, "the vClusters' own objects don't: they live in SQLite", 26, AMBER, ap(t, c[3][0] + 1))

def sc_health(ctx, t, c):
    text(ctx, 110, 175, "Health targets on NVMe", 40, TXT, ap(t, .2), bold=True)
    hx = [110, 980, 1330]
    b = ap(t, c[0][0] + .4)
    for x, h in zip(hx, ["metric", "healthy", "alarm (lab rule)"]): text(ctx, x, 240, h, 22, MUT, b, mono=True)
    rows = [("WAL fsync p99", "etcd_disk_wal_fsync_duration_seconds", "< 10 ms", "> 50 ms · EtcdSlowFsync", 1),
            ("backend commit p99", "etcd_disk_backend_commit_duration_seconds", "< 25 ms", "> 100 ms", 1),
            ("DB size / quota (2 GiB)", "etcd_mvcc_db_total_size_in_bytes", "< 50 %", "> 80 % · EtcdDbNearQuota", 2),
            ("leader changes", "etcd_server_leader_changes_seen_total", "0 (1 member)", "any increase", 2)]
    seen = {}
    for i, (m, met, ok, al, cue) in enumerate(rows):
        j = seen.get(cue, 0); seen[cue] = j + 1
        k = ap(t, c[cue][0] + .3 + j * 1.2); y = 265 + i * 140
        box(ctx, 90, y, 1740, 120, PANEL, k, stroke=LINE)
        text(ctx, 120, y + 52, m, 30, TXT, k, bold=True)
        text(ctx, 120, y + 92, met, 19, MUT, k, mono=True)
        box(ctx, 970, y + 25, 320, 70, GREEN, k, fa=.2, stroke=GREEN, r=10)
        text(ctx, 1130, y + 70, ok, 28, TXT, k, bold=True, align="c")
        ka = ap(t, c[3][0] + .2 + i * .3) if i != 3 else k * .6
        ka = max(ka, k * .45)
        box(ctx, 1320, y + 25, 490, 70, RED, ka, fa=.2, stroke=RED, r=10)
        text(ctx, 1565, y + 70, al, 24, TXT, ka, bold=True, align="c")

TASKS = [("1", "Meet etcd", "spark"), ("2", "Disk fsync", "spark+mac"), ("3", "Keyspace", "spark"), ("4", "Break Raft", "spark"),
         ("5", "NOSPACE", "spark"), ("6", "Snapshot · restore", "spark+mac"), ("7", "Off-box copy", "mac"), ("8", "vCluster backup", "spark")]
LAB_TITLE = "Lab · etcd from the inside"
LAB_SUB = "read-only except task 6 (restore) · the sandbox is Docker, not your cluster"

E_ = 'E="sudo ETCDCTL_API=3 etcdctl --endpoints=https://127.0.0.1:2379 --cacert=/etc/kubernetes/pki/etcd/ca.crt --cert=/etc/kubernetes/pki/etcd/healthcheck-client.crt --key=/etc/kubernetes/pki/etcd/healthcheck-client.key"'
TERMS = {
 "t1": dict(title="Task 1 · Meet the stacked etcd", where="spark", path="~/technical-depth/02-Kubernetes/lab", items=[
   (0, "cmd", "cd ~/technical-depth/02-Kubernetes/lab"),
   (0, "cmd", "sudo grep -E -- '--(data-dir|listen-client-urls|listen-peer-urls|listen-metrics-urls|initial-cluster|cert-file|trusted-ca-file|snapshot-count)=' /etc/kubernetes/manifests/etcd.yaml"),
   (0, "out", ["    - --data-dir=/var/lib/etcd", "    - --listen-client-urls=https://127.0.0.1:2379,https://192.168.0.100:2379",
               "    - --listen-metrics-urls=http://0.0.0.0:2381", "    - --listen-peer-urls=https://192.168.0.100:2380", "    …"]),
   (0, "cmd", "sudo ls /etc/kubernetes/pki/etcd/"),
   (0, "out", ["ca.crt  ca.key  healthcheck-client.crt  healthcheck-client.key  peer.crt  peer.key  server.crt  …"]),
   (0, "cmd", "etcdctl version && etcdutl version"),
   (0, "out", ["etcdctl version: …     # same as the etcd image tag in etcd.yaml", "etcdutl version: …"]),
   (1, "cmd", "scripts/etcd-drill.sh status"),
   (1, "out", ["|  ID   | STATUS  |    NAME     |         PEER ADDRS         |  CLIENT ADDRS  |",
               "| 3a1f… | started | dgx-spark-1 | https://192.168.0.100:2380 | …127.0.0.1:2379… |",
               "|        ENDPOINT        | DB SIZE | DB SIZE IN USE | IS LEADER | RAFT TERM |",
               "| https://127.0.0.1:2379 |  31 MB  |     18 MB      |   true    |     2     |"]),
   (2, "out", ["(empty alarm list)", "-rw------- 1 root root  31M … etcd-dgx-spark-1-20261005-120000.db",
               "NEXT                         LEFT  …  UNIT                 ACTIVATES",
               "Mon 2026-10-05 18:00:00 UTC  5h …  …  etcd-snapshot.timer  etcd-snapshot.service"])],
   side=[("cd …/02-Kubernetes/lab", "the repo copy on the Spark"), ("grep … etcd.yaml", "data dir, client / peer / metrics URLs, certs"),
         ("ls pki/etcd", "etcd's own CA: nothing signed by the cluster CA can talk to it"),
         ("etcdctl / etcdutl version", "online + offline tools, same version as the image"),
         ("etcd-drill.sh status", "members, endpoint status, alarms, snapshots, timer")]),
 "t2": dict(title="Task 2 · Measure the disk the way etcd uses it", where="spark", path="~", items=[
   (0, "cmd", "df -h /var/lib/etcd /data/k8s"),
   (0, "out", ["Filesystem       Size  Used Avail Use% Mounted on", "/dev/nvme0n1p…   …     …    …     …   /",
               "/dev/nvme0n1p…   …     …    …     …   /        # same device"]),
   (0, "cmd", "sudo mkdir -p /var/lib/fio-etcd"),
   (0, "cmd", "sudo fio --name=etcd-wal --rw=write --ioengine=sync --fdatasync=1 --bs=2300 --size=22m --directory=/var/lib/fio-etcd"),
   (1, "out", ["  fsync/fdatasync/sync_file_range:", "    sync (usec): min=…, max=…, avg=…, stdev=…", "    sync percentiles (usec):",
               "     | 99.00th=[  …],      # well under 10 ms (tens to hundreds of µs)"]),
   (1, "cmd", "sudo rm -rf /var/lib/fio-etcd"),
   (2, "where", ("mac", "02-Kubernetes/lab")),
   (2, "cmd", "kubectl --context spark-root apply -f manifests/root/60-storage/fio-job.yaml"),
   (2, "out", ["persistentvolumeclaim/fio-scratch created", "configmap/fio-profiles created", "job.batch/fio-ai created"]),
   (2, "cmd", "kubectl --context spark-root -n platform-tools get pods -w"),
   (2, "out", ["fio-ai-…   1/1   Running   0   …"]),
   (2, "where", ("spark", "~")),
   (2, "cmd", "sudo fio --name=etcd-wal … (same run, while fio-ai writes)"),
   (2, "out", ["     | 99.00th=[  …],      # clearly higher now"])],
   side=[("df -h", "etcd and every PVC share one NVMe", 0), ("fio --fdatasync=1", "2300-byte writes, fdatasync after each: like the WAL", 2),
         ("99.00th", "well under 10 ms on a healthy NVMe", 3), ("apply fio-job.yaml", "Job fio-ai: 4 CPUs, 64 Gi scratch PVC, 4 profiles", 4),
         ("fio again", "tail latency jumps. Delete the Job afterwards", 6)]),
 "t3": dict(title="Task 3 · Look inside the keyspace", where="spark", path="~", items=[
   (0, "cmd", E_),
   (0, "cmd", "$E get /registry --prefix --keys-only | awk -F/ 'NF>2 {print $3}' | sort | uniq -c | sort -rn | head -12"),
   (0, "out", ["    … events", "    … pods", "    … leases", "    … …"]),
   (0, "cmd", "$E get /registry/pods/vc-dev-lab --prefix --keys-only | head -5"),
   (0, "out", ["/registry/pods/vc-dev-lab/echo-…-x-lab-tools-x-dev-lab", "…"]),
   (1, "cmd", "kubectl --context spark-root -n platform-tools create secret generic demo --from-literal=password=hunter2"),
   (1, "out", ["secret/demo created"]),
   (1, "cmd", "$E get /registry/secrets/platform-tools/demo --print-value-only | head -c 64 | od -c | head -3"),
   (1, "out", ["0000000   k   8   s   :   e   n   c   :   a   e   s   c   b   c   :   v",
               "0000020   1   :   k   e   y   1   :   …", "# k8s:enc:aescbc:v1:key1: … and no hunter2 anywhere"])],
   side=[("E=\"sudo … etcdctl …\"", "etcdctl with the healthcheck-client cert", 0), ("--keys-only | uniq -c", "keys per resource: events, pods, leases on top", 1),
         ("/registry/pods/vc-dev-lab", "tenant pods, under their host names", 2), ("create secret … demo", "a root Secret, password hunter2", 3),
         ("--print-value-only | od -c", "raw bytes start k8s:enc:aescbc:v1:key1:", 4)]),
 "t3b": dict(title="Task 3 · A tenant's Secret, and MVCC", where="spark", path="~", items=[
   (0, "cmd", "kubectl --context dev-lab -n lab-tools create secret generic demo --from-literal=password=hunter2"),
   (0, "out", ["secret/demo created"]),
   (0, "cmd", "kubectl --context dev-lab -n lab-tools run secret-user --image=registry.k8s.io/pause:3.10 --overrides='{\"spec\":{\"volumes\":[{\"name\":\"s\",\"secret\":{\"secretName\":\"demo\"}}],…}}'"),
   (0, "out", ["pod/secret-user created"]),
   (0, "cmd", "kubectl --context spark-root -n vc-dev-lab get secrets | grep demo"),
   (0, "out", ["demo-x-lab-tools-x-dev-lab   Opaque   1   …"]),
   (1, "cmd", "$E get /registry/secrets/vc-dev-lab/demo-x-lab-tools-x-dev-lab --print-value-only | head -c 32 | od -c | head -2"),
   (1, "out", ["0000000   k   8   s   :   e   n   c   :   a   e   s   c   b   c   :   v", "0000020   1   :   k   e   y   1   :   …"]),
   (1, "cmd", "sudo grep -rac hunter2 /data/k8s/vc-dev-lab/data-dev-lab-0/ | grep -v ':0$'"),
   (1, "out", ["/data/k8s/vc-dev-lab/data-dev-lab-0/…:…      # plaintext in dev-lab's SQLite"]),
   (3, "cmd", "for i in 1 2 3; do kubectl --context spark-root -n platform-tools annotate secret demo rev=$i --overwrite >/dev/null; done"),
   (3, "cmd", "$E get /registry/secrets/platform-tools/demo -w json | jq '.kvs[0] | {create_revision, mod_revision, version}'"),
   (3, "out", ["{ \"create_revision\": …, \"mod_revision\": …, \"version\": 4 }"]),
   (3, "cmd", "$E get /registry/secrets/platform-tools/demo --rev=$(( … mod_revision - 1 )) -w json | jq '.kvs[0].version'"),
   (3, "out", ["3"])],
   side=[("create secret (dev-lab)", "the tenant's Secret lives in dev-lab's SQLite", 0),
         ("run secret-user", "a pod mounts it, so the syncer copies it", 1),
         ("host copy in etcd", "encrypted: it went through the root API", 3),
         ("grep -rac hunter2", "plaintext on dev-lab's PVC", 4),
         ("annotate ×3 · --rev", "version 4; one revision back returns 3", 6)]),
 "t45": dict(title="Tasks 4–5 · Break Raft, hit the quota (sandbox)", where="spark", path="~/technical-depth/02-Kubernetes/lab", items=[
   (0, "cmd", "scripts/etcd-sandbox.sh up"),
   (0, "out", ["|    ENDPOINT     | … | IS LEADER | RAFT TERM |", "| 127.0.0.1:12379 | … |   false   |     …     |",
               "| 127.0.0.1:22379 | … |   true    |     …     |", "| 127.0.0.1:32379 | … |   false   |     …     |", "(empty alarm list)"]),
   (1, "cmd", "scripts/etcd-sandbox.sh kill-leader"),
   (1, "out", ["[....] stopping leader e2", "[PASS] new leader e1 after 1180 ms (election timeout 1000 ms)", "OK",
               "[PASS] writes still work with 2/3 members"]),
   (2, "cmd", "scripts/etcd-sandbox.sh kill-two"),
   (2, "out", ["Error: context deadline exceeded", "[PASS] write failed: no quorum (expected)",
               "[PASS] serializable (possibly stale) read still served locally"]),
   (3, "cmd", "scripts/etcd-sandbox.sh fill          # 32 MiB quota → NOSPACE"),
   (3, "out", ["[WARN] stopped after … puts", "memberID:… alarm:NOSPACE", "Error: etcdserver: mvcc: database space exceeded", "# DB SIZE ≈ 32 MB"]),
   (3, "cmd", "scripts/etcd-sandbox.sh recover-space # compact → defrag --cluster → alarm disarm"),
   (3, "out", ["# DB SIZE much smaller", "(empty alarm list)"])],
   side=[("etcd-sandbox.sh up", "3 etcd members in Docker, quota 32 MiB", 0), ("kill-leader", "election just over the 1000 ms timeout", 1),
         ("kill-two", "no quorum: writes fail, serializable reads work", 2), ("fill", "64 KiB values until the NOSPACE alarm", 3),
         ("recover-space", "compact → defrag → alarm disarm", 4)]),
 "t6": dict(title="Task 6 · Snapshot and restore the root", where="spark", path="~/technical-depth/02-Kubernetes/lab", items=[
   (0, "cmd", "scripts/etcd-drill.sh snapshot"),
   (0, "out", ["# → /var/lib/etcd-snapshots/etcd-dgx-spark-1-<ts>-drill.db"]),
   (0, "cmd", "kubectl --context spark-root create namespace doomed-by-restore"),
   (0, "out", ["namespace/doomed-by-restore created"]),
   (0, "cmd", "kubectl --context spark-root -n platform-tools create configmap doomed --from-literal=x=1"),
   (0, "out", ["configmap/doomed created"]),
   (0, "cmd", "kubectl --context dev-lab create namespace survives-restore"),
   (0, "out", ["namespace/survives-restore created"]),
   (1, "cmd", "sudo ls -1t /var/lib/etcd-snapshots | head -1"),
   (1, "out", ["etcd-dgx-spark-1-20261005-120000-drill.db"]),
   (1, "cmd", "scripts/etcd-drill.sh restore etcd-dgx-spark-1-20261005-120000-drill.db"),
   (1, "out", ["type 'restore' to continue: restore", "[....] manifests → /etc/kubernetes/manifests.stopped",
               "[....] /var/lib/etcd → /var/lib/etcd.before-restore-…", "[....] etcdutl snapshot restore → /var/lib/etcd",
               "[....] manifests back, waiting for /readyz", "[PASS] restored from etcd-dgx-spark-1-20261005-120000-drill.db",
               "[WARN] vClusters' own data (SQLite on PVCs) was not rolled back"]),
   (2, "where", ("mac", "02-Kubernetes/lab")),
   (2, "cmd", "kubectl --context spark-root get ns doomed-by-restore"),
   (2, "out", ["Error from server (NotFound): namespaces \"doomed-by-restore\" not found"]),
   (2, "cmd", "kubectl --context spark-root -n platform-tools get cm doomed"),
   (2, "out", ["Error from server (NotFound): configmaps \"doomed\" not found"]),
   (2, "cmd", "kubectl --context spark-root -n platform-tools get secret demo"),
   (2, "out", ["demo   Opaque   1   …        # still there (created before)"]),
   (2, "cmd", "kubectl --context dev-lab get ns survives-restore"),
   (2, "out", ["survives-restore   Active   …    # dev-lab's state is not in etcd"]),
   (3, "cmd", "kubectl --context spark-root -n vc-dev-lab get pods -w"),
   (3, "out", ["# host copies recreated / removed for a minute or two, then it settles"]),
   (3, "cmd", "scripts/verify.sh platform vclusters"),
   (3, "out", ["… 0 failed"])],
   side=[("etcd-drill.sh snapshot", "a -drill.db snapshot, checked by etcdutl", 0), ("create … after it", "markers: 2 on the root, 1 in dev-lab", 1),
         ("etcd-drill.sh restore", "stop → keep old dir → etcdutl restore → start", 5),
         ("get … doomed / demo", "markers gone; demo Secret + dev-lab ns stay", 6),
         ("get pods -w", "the syncer repairs the host copies", 10)]),
 "t7": dict(title="Task 7 · Copy snapshots off the box", where="mac", path="any folder", items=[
   (0, "cmd", "mkdir -p ~/spark-backups"),
   (0, "cmd", "ssh dgxadmin@192.168.0.100 'sudo tar czf - -C / var/lib/etcd-snapshots etc/kubernetes/pki etc/kubernetes/encryption/config.yaml etc/kubernetes/kubeadm-config.yaml' > ~/spark-backups/spark-root-$(date +%F).tgz"),
   (0, "cmd", "tar tzf ~/spark-backups/spark-root-$(date +%F).tgz | head"),
   (0, "out", ["var/lib/etcd-snapshots/", "var/lib/etcd-snapshots/etcd-dgx-spark-1-….db", "etc/kubernetes/pki/", "etc/kubernetes/pki/ca.key",
               "etc/kubernetes/pki/etcd/ca.key", "etc/kubernetes/encryption/config.yaml", "…"]),
   (1, "out", ["# treat it like a password: encrypt it (age / gpg), or keep the keys in vault01"])],
   side=[("ssh … sudo tar czf -", "snapshots, PKI, encryption key, kubeadm config", 1), ("tar tzf … | head", "check for pki/ca.key and config.yaml", 2),
         ("pki/ + config.yaml", "mint cluster-admin certs, decrypt every Secret", 2)]),
 "t8": dict(title="Task 8 · Back up a vCluster's own state", where="spark", path="~", items=[
   (0, "cmd", "kubectl --context spark-root -n vc-dev-lab scale statefulset dev-lab --replicas=0"),
   (0, "out", ["statefulset.apps/dev-lab scaled"]),
   (0, "cmd", "kubectl --context spark-root -n vc-dev-lab wait --for=delete pod/dev-lab-0 --timeout=120s"),
   (0, "out", ["pod/dev-lab-0 condition met"]),
   (0, "cmd", "sudo tar czf ~/dev-lab-$(date +%F).tgz -C /data/k8s/vc-dev-lab data-dev-lab-0"),
   (0, "cmd", "kubectl --context spark-root -n vc-dev-lab scale statefulset dev-lab --replicas=1"),
   (0, "out", ["statefulset.apps/dev-lab scaled"]),
   (0, "cmd", "kubectl --context spark-root -n vc-dev-lab rollout status statefulset dev-lab"),
   (0, "out", ["partitioned roll out complete: 1 new pods have been updated..."]),
   (1, "out", ["# repeat for vc-dev-llms / data-dev-llms-0, copy both off-box with the etcd tarball"])],
   side=[("scale --replicas=0", "stop the writer: no SQLite writes during the copy", 0), ("tar … data-dev-lab-0", "the 5 Gi local-nvme PVC folder", 2),
         ("scale --replicas=1", "dev-lab's API server comes back", 3), ("rollout status", "wait until it's ready", 4)]),
}

def sc_end(ctx, t, c):
    t0, t1 = c[0][0], c[1][0]
    text(ctx, 120, 180, "If something's off", 36, AMBER, ap(t, t0), bold=True)
    items = [("“database space exceeded”", "NOSPACE → compact, defrag, alarm disarm"),
             ("kubectl hangs after a restore", "crictl ps -a --name etcd · move the .before-restore dir back")]
    for i, (h, d) in enumerate(items):
        b = ap(t, t0 + .4 + i * 3.5)
        box(ctx, 120, 210 + i * 140, 880, 120, PANEL, b, stroke=AMBER)
        text(ctx, 150, 260 + i * 140, h, 28, TXT, b, bold=True)
        text(ctx, 150, 302 + i * 140, d, 23, MUT, b)
    text(ctx, 1070, 180, "You can now…", 36, GREEN, ap(t, t0 + .2), bold=True)
    checks = ["name etcd's manifest, data dir and certs", "measure fdatasync under competing I/O", "prove Secret encryption with a raw read",
              "see an election, quorum loss, NOSPACE", "restore the root, watch the syncer", "keep snapshots, PKI and PVCs off-box"]
    for i, s in enumerate(checks):
        b = ap(t, t0 + .4 + i * .3)
        check(ctx, 1075, 205 + i * 62, GREEN, b); text(ctx, 1120, 227 + i * 62, s, 26, TXT, b)
    b = ap(t, t1)
    box(ctx, 120, 600, 1680, 220, (0.06, 0.12, 0.2), b, stroke=BLUE, lw=3)
    text(ctx, 170, 680, "NEXT", 26, MACC, b, bold=True)
    text(ctx, 170, 745, "Chapter 03 · kube-apiserver internals", 52, TXT, b, bold=True)
    text(ctx, 170, 795, "users, RBAC, admission in CEL, API Priority & Fairness, audit", 26, MUT, b)

DRAW = dict(title=sc_title, idea=sc_idea, hld=sc_hld, raft=sc_raft, stores=sc_stores, health=sc_health, labintro=sc_labintro, end=sc_end)
SECTION = dict(title="Intro", idea="The big idea", hld="Architecture", raft="Raft", stores="Three databases", health="Health targets",
               labintro="Lab", t1="Lab · Task 1", t2="Lab · Task 2", t3="Lab · Task 3", t3b="Lab · Task 3", t45="Lab · Tasks 4–5",
               t6="Lab · Task 6", t7="Lab · Task 7", t8="Lab · Task 8", end="Wrap-up")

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
