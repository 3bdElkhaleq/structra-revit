# -*- coding: utf-8 -*-
"""مكتبة أيقونات STRUCTRA: خطوط مسطحة 32×32، 96 DPI، خلفية شفافة."""
from PIL import Image, ImageDraw

S = 4                 # نرسم 128 ثم نصغّر
SZ = 32 * S
TEAL = (15, 123, 108, 255)
LW = 9                # ≈ 2.2 بكسل عند 32


def canvas():
    im = Image.new("RGBA", (SZ, SZ), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def _p(v):
    return int(round(v * S))


def L(d, x1, y1, x2, y2, w=LW):
    d.line([_p(x1), _p(y1), _p(x2), _p(y2)], fill=TEAL, width=w)


def R(d, x0, y0, x1, y1, w=LW):
    d.rectangle([_p(x0), _p(y0), _p(x1), _p(y1)], outline=TEAL, width=w)


def RF(d, x0, y0, x1, y1):
    d.rectangle([_p(x0), _p(y0), _p(x1), _p(y1)], fill=TEAL)


def E(d, cx, cy, r, w=LW):
    d.ellipse([_p(cx - r), _p(cy - r), _p(cx + r), _p(cy + r)], outline=TEAL, width=w)


def EF(d, cx, cy, r):
    d.ellipse([_p(cx - r), _p(cy - r), _p(cx + r), _p(cy + r)], fill=TEAL)


def A(d, x0, y0, x1, y1, a1, a2, w=LW):
    d.arc([_p(x0), _p(y0), _p(x1), _p(y1)], a1, a2, fill=TEAL, width=w)


def P(d, pts, close=False, w=LW):
    xy = [(_p(x), _p(y)) for x, y in pts]
    if close:
        xy.append(xy[0])
    d.line(xy, fill=TEAL, width=w, joint="curve")


def DOT(d, x, y, r=2.2):
    EF(d, x, y, r)


def chevron(d, cx=26.5, cy=26.5):
    """علامة pulldown."""
    P(d, [(cx - 2.5, cy - 1.5), (cx, cy + 1.2), (cx + 2.5, cy - 1.5)], w=7)


def save(im, path):
    im = im.resize((32, 32), Image.LANCZOS)
    im.save(path, "PNG", dpi=(96, 96))
