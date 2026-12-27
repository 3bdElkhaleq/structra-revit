# -*- coding: utf-8 -*-
"""رسم اللوحة للتطوير: بياخد موديل التخطيط ويرسمه PNG بمقياس المليمتر.

مفيش أي هندسة هنا — كل نقطة جاية من structra.sheet_model.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

def _find_lib(start):
    """مجلد lib بتاع الإضافة: بيشتغل من tests/ أو من dev/tests/ جوه الـZIP."""
    d = start
    for _i in range(6):
        cand = os.path.join(d, "STRUCTRA.extension", "lib")
        if os.path.isdir(cand):
            return cand
        d = os.path.dirname(d)
    return os.path.join(os.path.dirname(start), "STRUCTRA.extension", "lib")


LIB = _find_lib(HERE)

ROOT = os.path.dirname(HERE)
sys.path.insert(0, LIB)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "mock"))

MM = 4.0          #  بكسل لكل مليمتر


def doc_elements(el, doc=None):
    d = doc if doc is not None else getattr(el, "_doc", None)
    try:
        return list(d._elements) if d is not None else []
    except Exception:
        return []


def _grid_pt(g):
    c = getattr(g, "Curve", None)
    try:
        p0 = c.GetEndPoint(0)
        return (p0.X * 304.8, p0.Y * 304.8)
    except Exception:
        return (0.0, 0.0)


def geom_from_element(el, cover=40.0, notes=None, bbs=None, meta=None, doc=None):
    """عنصر الموك → قاموس هندسي بسيط (مفيش أنواع ريفيت)."""
    poly = [(p[0], p[1]) for p in getattr(el, "_poly", [])]
    bars = []
    zs = []
    for rb in getattr(el, "_rebars", []):
        ln = getattr(rb, "_line", None)
        if not ln:
            continue
        p1 = (ln[0].X * 304.8, ln[0].Y * 304.8, ln[0].Z * 304.8)
        p2 = (ln[1].X * 304.8, ln[1].Y * 304.8, ln[1].Z * 304.8)
        zs += [p1[2], p2[2]]
        bars.append({"p1": p1, "p2": p2, "dia": 16, "mark": "F1",
                     "a": 1450, "b": 150, "c": 150})
    #  حدود الخرسانة: من قاع العنصر لفوقه، والحديد جواها بالغطاء
    z0 = float(getattr(el, "_z0", (min(zs) - 80.0) if zs else 0.0))
    z1 = float(getattr(el, "_z1", (max(zs) + 270.0) if zs else 400.0))
    grids = []
    try:
        for e in doc_elements(el, doc):
            if e.__class__.__name__ != "Grid":
                continue
            vertical = True
            try:
                c = e.Curve
                a0, a1 = c.GetEndPoint(0), c.GetEndPoint(1)
                vertical = abs(a1.X - a0.X) < abs(a1.Y - a0.Y)
            except Exception:
                vertical = True
            grids.append({"name": getattr(e, "Name", ""), "pt": _grid_pt(e), "vertical": vertical})
    except Exception:
        grids = []
    return {"outline": poly, "z0": z0, "z1": z1, "cover": cover, "bars": bars, "grids": grids,
            "tag": getattr(el, "Name", ""),
            "levels": [{"name": "Top", "z": z1}, {"name": "Bot", "z": z0}],
            "notes": notes or [], "bbs": bbs or [], "meta": meta or {}}


def draw(model, out, scale_px=MM):
    from PIL import Image, ImageDraw, ImageFont
    W, H = model["size"]
    img = Image.new("RGB", (int(W * scale_px), int(H * scale_px)), "white")
    d = ImageDraw.Draw(img)
    fp = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    fonts = {}

    def font(h):
        k = round(h, 1)
        if k not in fonts:
            fonts[k] = ImageFont.truetype(fp, max(6, int(h * scale_px * 1.02)))
        return fonts[k]

    def Y(y):
        return (H - y) * scale_px

    for it in model["items"]:
        k = it["kind"]
        if k == "rect":
            x0, y0, x1, y1 = it["rect"]
            d.rectangle([x0 * scale_px, Y(y1), x1 * scale_px, Y(y0)],
                        outline="black", width=max(1, int(it["weight"] * scale_px)))
        elif k == "line":
            d.line([it["a"][0] * scale_px, Y(it["a"][1]), it["b"][0] * scale_px, Y(it["b"][1])],
                   fill="black", width=1)
        elif k == "dim":
            d.line([it["a"][0] * scale_px, Y(it["a"][1]), it["b"][0] * scale_px, Y(it["b"][1])],
                   fill="#8a1c1c", width=1)
        elif k == "circle":
            x, y = it["xy"]
            r = it["r"]
            d.ellipse([(x - r) * scale_px, Y(y) - r * scale_px, (x + r) * scale_px, Y(y) + r * scale_px],
                      outline="black", width=1)
        elif k == "dot":
            x, y = it["xy"]
            r = max(0.6, it["r"])
            d.ellipse([(x - r) * scale_px, Y(y) - r * scale_px, (x + r) * scale_px, Y(y) + r * scale_px],
                      fill="#8a1c1c")
        elif k == "text":
            x, y = it["xy"]
            f = font(it["h"])
            anchor = {"right": "rs", "center": "ms", "left": "ls"}[it["align"]]
            d.text((x * scale_px, Y(y)), it["text"], font=f, fill="black", anchor=anchor)
    img.save(out)
    return out


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/downloads/sheet_preview.png"
    import model as M
    from Autodesk.Revit.DB import FilteredElementCollector
    from structra import sheet_model as SM
    doc, els = M.build_shd()
    foot = [e for e in doc._elements if e.__class__.__name__ == "SolidElement" and e.Name == "F1"][0]
    g = geom_from_element(foot, doc=doc, notes=[
        u"كل الأبعاد بالمليمتر ما لم يُذكر غير ذلك",
        u"الغطاء الخرساني 40 mm من كل الاتجاهات",
        u"الحديد T16 بوصة 150 mm في الاتجاهين",
        u"التراكب 40Ø للأسياخ المشدودة",
        u"ممنوع قطع الأسياخ بدون موافقة المهندس المشرف",
    ],
       meta={"project": u"قاعدة منفصلة", "element": "F1", "scale": "1:20",
             "date": "2026-12-27", "revision": "0", "sheet_no": "SHD-01",
             "drawn": "STRUCTRA", "checked": "—"})
    m = SM.build_layout(g)
    probs = SM.check_layout(m)
    print(u"مقياس 1:%d · شيت %s · عناصر %d" % (m["scale"], m["sheet"], len(m["items"])))
    if probs:
        print(u"مشاكل تخطيط: %d" % (len(probs),))
        for p in probs[:12]:
            print(u"  - %s" % (p,))
    else:
        print(u"فحوص التخطيط: سليمة")
    draw(m, out)
    print(out)


if __name__ == "__main__":
    main()
