#!/usr/bin/env python3
"""Draw a layer timeline PNG: timeline.py layers.json out.png
JSON: {"duration": 3.3, "title": "...", "layers": [{"name": "...", "clips": [{"start":0, "end":1, "label":"..."}]}]}"""
import json, sys
from PIL import Image, ImageDraw, ImageFont, features

d = json.load(open(sys.argv[1], encoding="utf-8"))
dur, layers = d["duration"], d["layers"]
W, LEFT, ROW, TOP = 1600, 230, 72, 110
H = TOP + ROW * len(layers) + 20
im = Image.new("RGB", (W, H), "#15161a"); g = ImageDraw.Draw(im)

def font(n):
    for f in ("DejaVuSans.ttf", "arial.ttf"):
        try: return ImageFont.truetype(f, n)
        except OSError: pass
    return ImageFont.load_default(n)

def rtl(t):
    heb = any("֐" <= c <= "׿" for c in t)
    if not heb: return t, {}
    if features.check("raqm"): return t, {"direction": "rtl"}
    try:
        from bidi.algorithm import get_display
        return get_display(t), {}
    except ImportError:
        sys.exit("Hebrew labels need: pip install python-bidi")

def text(xy, t, size, fill="#fff", anchor="lm", width=None):
    f = font(size)
    if width:
        while t and g.textlength(rtl(t)[0], font=f, **rtl(t)[1]) > width: t = t[:-1]
    s, kw = rtl(t)
    if s: g.text(xy, s, font=f, fill=fill, anchor=anchor, **kw)

x = lambda t: LEFT + (W - LEFT - 30) * min(max(t, 0), dur) / dur
text((20, 35), d.get("title", "Timeline"), 30)
step = next((s for s in (0.25, 0.5, 1, 2, 5, 10, 30, 60, 300) if dur / s <= 14), 600)
for i in range(int(dur / step) + 1):
    t = i * step
    g.line([(x(t), TOP - 15), (x(t), H - 20)], fill="#34363d")
    text((x(t), TOP - 30), f"{t:g}s", 18, "#9a9ca5", "mm")
colors = ["#3f7d4f", "#4a6fd4", "#2f9e9e", "#c4475f", "#b58a16", "#7d57c1", "#c96a2b"]
for n, layer in enumerate(layers):
    y = TOP + n * ROW
    text((20, y + ROW / 2), layer["name"], 22, width=LEFT - 35)
    for c in layer["clips"]:
        a, b = x(c["start"]), max(x(c["end"]), x(c["start"]) + 8)
        g.rounded_rectangle([a, y + 8, b - 2, y + ROW - 8], 8, fill=colors[n % len(colors)])
        text(((a + b) / 2, y + ROW / 2), c.get("label", ""), 18, anchor="mm", width=b - a - 10)
im.save(sys.argv[2])
