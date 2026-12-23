#!/usr/bin/env python3
"""Builds the synthetic image set for the vision suite: data/vision/v*.png + data/vision_cases.jsonl.

Each image has one question with a checkable answer (chart values, a terminal screenshot, counting,
an invoice total, a network diagram, a serial number, ...). The PNGs are committed, so this only
needs re-running to change the set. Your own photos go in data/vision/own/ with lines in
data/vision_own.jsonl (same format) — see the shoot-out README.

  python3 tools/make_vision_set.py          # needs Pillow and the DejaVu fonts
"""
import json
import math
import pathlib

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent / "data"
OUT = ROOT / "vision"
FD = "/usr/share/fonts/truetype/dejavu/"


def font(size, bold=False, mono=False):
    name = "DejaVuSansMono" if mono else "DejaVuSans"
    try:
        return ImageFont.truetype(FD + name + ("-Bold" if bold else "") + ".ttf", size)
    except OSError:
        return ImageFont.load_default()


def canvas(w=900, h=600, bg="white"):
    im = Image.new("RGB", (w, h), bg)
    return im, ImageDraw.Draw(im)


CASES = []


def save(im, n, q, ans):
    im.save(OUT / f"{n}.png")
    CASES.append({"id": n, "image": f"vision/{n}.png", "question": q, "answer_any": ans})


def bar_chart():
    im, d = canvas()
    days, vals = ["Mon", "Tue", "Wed", "Thu", "Fri"], [12, 31, 18, 25, 9]
    d.text((300, 20), "Requests per day (thousands)", fill="black", font=font(24, True))
    d.line((80, 520, 860, 520), fill="black", width=2)
    for i, (dname, v) in enumerate(zip(days, vals)):
        x = 120 + i * 150
        top = 520 - v * 13
        d.rectangle((x, top, x + 90, 520), fill="#3b6fd8")
        d.text((x + 30, top - 32), str(v), fill="black", font=font(24))
        d.text((x + 22, 530), dname, fill="black", font=font(24))
    return im


def gen():
    OUT.mkdir(parents=True, exist_ok=True)
    im = bar_chart()
    save(im, "v01", "Which day has the highest value in this chart? Answer with the day only.", ["tue", "tuesday"])
    save(bar_chart(), "v02", "What value does the chart show for Thursday? Answer with the number only.", ["25"])

    im, d = canvas(1100, 360, "#0d1117")
    rows = ["NAME                          READY   STATUS             RESTARTS   AGE",
            "litellm-775b865988-zqmvr      1/1     Running            5          7d",
            "api-gateway-7d9f6c4b8-x2kqp   0/1     CrashLoopBackOff   14         3h",
            "open-webui-0                  1/1     Running            3          7d",
            "qdrant-0                      1/1     Running            4          66d"]
    d.text((20, 20), "$ kubectl -n llm-serving get pods", fill="#7ee787", font=font(22, mono=True))
    for i, r in enumerate(rows):
        d.text((20, 70 + i * 50), r, fill="#e6edf3", font=font(22, mono=True))
    save(im, "v03", "Which pod in this terminal output is not healthy? Answer with the pod name only.", ["api-gateway"])

    im, d = canvas()
    for i, (x, y, c) in enumerate([(120, 120, "red"), (300, 90, "blue"), (480, 160, "green"), (700, 110, "orange"),
                                   (160, 380, "purple"), (420, 420, "red"), (650, 360, "teal")]):
        d.ellipse((x, y, x + 90, y + 90), fill=c)
    for x, y in [(260, 260), (560, 270), (780, 470)]:
        d.rectangle((x, y, x + 70, y + 70), fill="gray")
    save(im, "v04", "How many circles are in this image? Do not count squares. Answer with the number only.", ["7", "seven"])

    im, d = canvas(800, 640)
    d.text((40, 30), "INVOICE #2026-1187", fill="black", font=font(30, True))
    items = [("GPU support contract", "980.00"), ("Rack power (Dec)", "214.50"), ("Cabling", "90.00")]
    for i, (k, v) in enumerate(items):
        d.text((40, 140 + i * 50), k, fill="black", font=font(24))
        d.text((600, 140 + i * 50), "$" + v, fill="black", font=font(24))
    d.line((40, 310, 760, 310), fill="black", width=2)
    d.text((40, 330), "TOTAL DUE", fill="black", font=font(28, True))
    d.text((580, 330), "$1,284.50", fill="black", font=font(28, True))
    save(im, "v05", "What is the total amount due on this invoice? Answer with the number only.", ["1284.50", "1,284.50", "1284.5"])

    im, d = canvas()
    d.polygon([(150, 450), (300, 150), (450, 450)], fill="#d62828")
    d.rectangle((560, 220, 780, 440), fill="#1d4ed8")
    save(im, "v06", "What color is the triangle? Answer with one word.", ["red"])

    im, d = canvas(1000, 600)
    boxes = {"spine1": (420, 40), "core-sw1": (420, 260), "leaf-a": (150, 470), "leaf-b": (690, 470)}
    for n, (x, y) in boxes.items():
        d.rectangle((x, y, x + 160, y + 70), outline="black", width=3, fill="#f1f5f9")
        d.text((x + 20, y + 20), n, fill="black", font=font(24))
    for a, b in [("spine1", "core-sw1"), ("core-sw1", "leaf-a"), ("core-sw1", "leaf-b")]:
        (x1, y1), (x2, y2) = boxes[a], boxes[b]
        d.line((x1 + 80, y1 + 70, x2 + 80, y2), fill="black", width=3)
    save(im, "v07", "In this network diagram, which device connects directly to both leaf-a and leaf-b? Answer with the device name only.", ["core-sw1"])

    im, d = canvas()
    parts = [("Storage", 46, "#2563eb"), ("Compute", 31, "#16a34a"), ("Network", 15, "#f59e0b"), ("Other", 8, "#9ca3af")]
    start = -90
    for name, pct, col in parts:
        end = start + pct * 3.6
        d.pieslice((100, 100, 500, 500), start, end, fill=col)
        mid = math.radians((start + end) / 2)
        d.text((300 + 230 * math.cos(mid) - 40, 300 + 230 * math.sin(mid) - 10), f"{pct}%", fill="black", font=font(22))
        start = end
    for i, (name, pct, col) in enumerate(parts):
        d.rectangle((600, 180 + i * 60, 630, 210 + i * 60), fill=col)
        d.text((645, 180 + i * 60), name, fill="black", font=font(24))
    save(im, "v08", "Which category has the largest share in this pie chart? Answer with the category name only.", ["storage"])

    im, d = canvas(900, 400, "#1e1e1e")
    code = ["x = 3", "for i in range(4):", "    x += i", "print(x)"]
    for i, l in enumerate(code):
        d.text((40, 60 + i * 60), l, fill="#d4d4d4", font=font(30, mono=True))
    save(im, "v09", "What number does this Python code print? Answer with the number only.", ["9"])

    im, d = canvas()
    months, vals = ["Jan", "Feb", "Mar", "Apr", "May", "Jun"], [20, 35, 50, 82, 61, 40]
    pts = [(110 + i * 140, 520 - v * 5) for i, v in enumerate(vals)]
    d.line((80, 520, 860, 520), fill="black", width=2)
    d.line(pts, fill="#dc2626", width=4)
    for (x, y), m in zip(pts, months):
        d.ellipse((x - 6, y - 6, x + 6, y + 6), fill="#dc2626")
        d.text((x - 20, 530), m, fill="black", font=font(24))
    d.text((280, 20), "GPU utilization (%)", fill="black", font=font(24, True))
    save(im, "v10", "In which month does the line reach its peak? Answer with the month only.", ["apr", "april"])

    im, d = canvas(1000, 400, "#fde047")
    d.rectangle((20, 20, 980, 380), outline="black", width=8)
    d.text((90, 110), "MAINTENANCE WINDOW", fill="black", font=font(56, True))
    d.text((210, 220), "02:00 - 04:00 UTC", fill="black", font=font(56, True))
    save(im, "v11", "At what time does the maintenance window start? Answer in HH:MM.", ["02:00", "2:00"])

    im, d = canvas()
    d.polygon([(150, 300), (420, 120), (420, 230), (750, 230), (750, 370), (420, 370), (420, 480)], fill="#111827")
    save(im, "v12", "Which direction does the arrow point: left, right, up or down? Answer with one word.", ["left"])

    im, d = canvas(1000, 420)
    d.text((40, 30), "GPU memory by pod", fill="black", font=font(28, True))
    tbl = [("Pod", "Memory (GiB)"), ("bge-m3", "5"), ("vllm-next", "40"), ("vllm (r1-7b)", "28"), ("qdrant", "3")]
    for i, (a, b) in enumerate(tbl):
        y = 100 + i * 55
        d.rectangle((40, y, 960, y + 55), outline="#94a3b8", width=2, fill="#e2e8f0" if i == 0 else "white")
        d.text((60, y + 12), a, fill="black", font=font(24, bold=i == 0))
        d.text((560, y + 12), b, fill="black", font=font(24, bold=i == 0))
    save(im, "v13", "According to the table, which pod uses the most GPU memory? Answer with the pod name only.", ["vllm-next"])

    im, d = canvas(900, 400, "#e5e7eb")
    d.rectangle((60, 80, 840, 320), fill="white", outline="black", width=3)
    d.text((100, 120), "DGX SPARK  ·  MODEL 940-54242", fill="black", font=font(28))
    d.text((100, 200), "SN: 7Q4-K82-ZT9", fill="black", font=font(44, True, mono=True))
    save(im, "v14", "What is the serial number (SN) on this label? Answer with the serial only.", ["7Q4-K82-ZT9"])

    with open(ROOT / "vision_cases.jsonl", "w") as f:
        for c in CASES:
            f.write(json.dumps(c) + "\n")
    print(f"wrote {len(CASES)} images to {OUT}")


if __name__ == "__main__":
    gen()
