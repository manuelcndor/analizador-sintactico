"""Dibuja el icono:  python icono.py DIR_ICONSET"""
import pathlib, sys
from PIL import Image, ImageDraw
d = pathlib.Path(sys.argv[1]); d.mkdir(parents=True, exist_ok=True)
N = 2048
im = Image.new("RGBA", (N, N), (0, 0, 0, 0)); g = ImageDraw.Draw(im)
g.rounded_rectangle((200, 200, 1848, 1848), 370, fill="#a3372b")
A, B, C, D, E_ = (930, 500), (580, 960), (1230, 960), (960, 1480), (1500, 1480)
for a, b in ((A, B), (A, C), (C, D), (C, E_)):
    g.line((a, b), fill="#ffffff", width=74)
for (x, y), r, c in ((A, 118, "#ffffff"), (C, 118, "#ffffff"), (B, 118, "#ffffff"), (D, 118, "#ffffff"), (E_, 118, "#f3c9a5")):
    g.ellipse((x - r, y - r, x + r, y + r), fill=c)
for t in (16, 32, 128, 256, 512):
    im.resize((t, t), Image.LANCZOS).save(d / f"icon_{t}x{t}.png")
    im.resize((2 * t, 2 * t), Image.LANCZOS).save(d / f"icon_{t}x{t}@2x.png")
