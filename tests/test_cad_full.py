# -*- coding: utf-8 -*-
"""استيراد CAD كامل: كل الفئات من لوحة واحدة، وأكتر من لوحة على مناسيب مختلفة."""
import io
import os
import sys
import tempfile

import harness as H
import model

from structra import cadmodel, cadmap, dxfread
from structra.elements import cad_import


def _poly(layer, pts, closed=True):
    out = [u"0", u"LWPOLYLINE", u"8", layer, u"90", u"%d" % (len(pts),), u"70", u"1" if closed else u"0"]
    for (x, y) in pts:
        out += [u"10", u"%.3f" % (x,), u"20", u"%.3f" % (y,)]
    return out


def _line(layer, a, b):
    return [u"0", u"LINE", u"8", layer,
            u"10", u"%.3f" % (a[0],), u"20", u"%.3f" % (a[1],),
            u"11", u"%.3f" % (b[0],), u"21", u"%.3f" % (b[1],)]


def _text(layer, p, txt):
    return [u"0", u"TEXT", u"8", layer,
            u"10", u"%.3f" % (p[0],), u"20", u"%.3f" % (p[1],), u"1", txt]


def plan_block(y0, tag):
    """لوحة كاملة: أعمدة، حوائط، كمرة، بلاطة، قاعدة، سلم، فتحة."""
    e = []
    #  عمودين
    e += _poly("S-COLS", [(0, y0), (400, y0), (400, y0 + 400), (0, y0 + 400)])
    e += _poly("S-COLS", [(6000, y0), (6400, y0), (6400, y0 + 400), (6000, y0 + 400)])
    #  حائط من خطين متوازيين سماكة 20 سم
    e += _line("S-WALL", (0, y0 + 1000), (6000, y0 + 1000))
    e += _line("S-WALL", (0, y0 + 1200), (6000, y0 + 1200))
    #  كمرة: مستطيل طويل 30×600
    e += _poly("S-BEAMS", [(0, y0 + 2000), (6000, y0 + 2000),
                           (6000, y0 + 2300), (0, y0 + 2300)])
    #  بلاطة 6×4 م
    e += _poly("S-SLABS", [(0, y0 + 2600), (6000, y0 + 2600),
                           (6000, y0 + 6600), (0, y0 + 6600)])
    #  قاعدة 1.6×1.6 م
    e += _poly("S-FOOTINGS", [(-2500, y0), (-900, y0), (-900, y0 + 1600), (-2500, y0 + 1600)])
    #  سلم 1.2×3 م
    e += _poly("S-STAIRS", [(7000, y0), (8200, y0), (8200, y0 + 3000), (7000, y0 + 3000)])
    #  فتحة 1×2.1 م
    e += _poly("S-OPENINGS", [(2000, y0 + 900), (3000, y0 + 900),
                              (3000, y0 + 3000), (2000, y0 + 3000)])
    #  منسوب اللوحة
    e += _text("S-LEVEL", (0, y0), tag)
    return e


def build_dxf(plans):
    ents = []
    for i, (y0, tag) in enumerate(plans):
        ents += plan_block(y0, tag)
    #  محاور: خطين طويلين على كل لوحة
    for (y0, tag) in plans:
        ents += _line("S-GRID", (0, y0 - 2000), (0, y0 + 9000))
        ents += _line("S-GRID", (6000, y0 - 2000), (6000, y0 + 9000))
    body = [u"0", u"SECTION", u"2", u"ENTITIES"] + ents + [u"0", u"ENDSEC", u"0", u"EOF"]
    return u"\n".join(body) + u"\n"


#  ── ١) استخراج كل الفئات من لوحة واحدة ─────────────────────────────
one = build_dxf([(0.0, u"+0.00")])
layers, blocks, ents = dxfread.parse(dxfread.read_pairs(one))
cats = cadmap.build(sorted(set(e["layer"] for e in ents)), {})
res = cadmodel.extract(ents, cats)

H.check(u"CAD: أعمدة اتقرت", len(res["columns"]) == 2, len(res["columns"]))
H.check(u"CAD: حائط من خطين", len(res["walls"]) == 1, len(res["walls"]))
H.check(u"CAD: سماكة الحائط ٢٠ سم", abs(res["walls"][0]["thickness"] - 200) < 1,
        res["walls"][0]["thickness"])
H.check(u"CAD: كمرة اتقرت", len(res["beams"]) == 1, len(res["beams"]))
H.check(u"CAD: عرض الكمرة ٣٠ سم", abs(res["beams"][0]["width"] - 300) < 1,
        res["beams"][0]["width"])
H.check(u"CAD: بلاطة ٢٤ م²", len(res["slabs"]) == 1 and abs(res["slabs"][0]["area_m2"] - 24) < 0.5,
        [s["area_m2"] for s in res["slabs"]])
H.check(u"CAD: قاعدة ١.٦×١.٦", len(res["footings"]) == 1, len(res["footings"]))
H.check(u"CAD: سلم", len(res["stairs"]) == 1, len(res["stairs"]))
H.check(u"CAD: فتحة", len(res["openings"]) == 1, len(res["openings"]))
H.check(u"CAD: محاور", len(res["grids"]) == 2, len(res["grids"]))
H.check(u"CAD: مناسيب", len(res["levels"]) == 1, len(res["levels"]))

#  ── ٢) التقسيم لطوابق: لوحتين بفراغ كبير ───────────────────────────
two = build_dxf([(0.0, u"+0.00"), (40000.0, u"+3.50")])
layers2, blocks2, ents2 = dxfread.parse(dxfread.read_pairs(two))
plans = cadmodel.plans(ents2)
H.check(u"CAD: الرسم اتقسم لطابقين", len(plans) == 2, len(plans))
H.check(u"CAD: كل طابق فيه عمودين", [len([e for e in p["ents"] if e["layer"] == "S-COLS"]) for p in plans] == [2, 2],
        [len(p["ents"]) for p in plans])

res2 = cadmodel.extract(ents2, cats)
H.check(u"CAD: الاستخراج على طابقين بيجمع", len(res2["columns"]) == 4, len(res2["columns"]))

#  ── ٣) البناء في ريفيت: كل فئة على منسوبها ─────────────────────────
doc = model.build_cad()
uid = H.UIDoc(doc, els=[])
from structra import bridge, params
params.ensure(doc)
bridge.doc_uidoc = lambda: (doc, uid)

tmp = tempfile.mkdtemp()
p1 = os.path.join(tmp, "one.dxf")
io.open(p1, "w", encoding="utf-8").write(one)
log1 = cad_import.run(doc, uid, {"dxf_path": p1})
H.check(u"CAD: البناء اشتغل", u"اتبنى" in log1, log1[-400:])
H.check(u"CAD: أعمدة اتبنت", u"أعمدة 2" in log1, [l for l in log1.splitlines() if u"اتبنى" in l])
H.check(u"CAD: كمرة اتبنت", u"كمرات 1" in log1, [l for l in log1.splitlines() if u"اتبنى" in l])
H.check(u"CAD: بلاطة اتبنت", u"بلاطات 1" in log1, [l for l in log1.splitlines() if u"اتبنى" in l])
H.check(u"CAD: قاعدة اتبنت", u"قواعد 1" in log1, [l for l in log1.splitlines() if u"اتبنى" in l])
H.check(u"CAD: السلم اتقرا واتخطى بسببه", u"سلم" in log1 and u"مسقط بس" in log1,
        [l for l in log1.splitlines() if u"سلم" in l][:2])
H.check(u"CAD: الفتحة اتخطت بسببها", u"فتحة" in log1, [l for l in log1.splitlines() if u"فتحة" in l][:2])
H.check(u"CAD: تقرير لكل لاير", u"كل لاير" in log1, log1[-200:])

#  ── ٤) طابقين: منسوبين مختلفين ─────────────────────────────────────
p2 = os.path.join(tmp, "two.dxf")
io.open(p2, "w", encoding="utf-8").write(two)
log2 = cad_import.run(doc, uid, {"dxf_path": p2})
H.check(u"CAD: قال إزاي وزّع اللوحات", u"مزج اللوحات" in log2,
        [l for l in log2.splitlines() if u"لوح" in l][:3])
from Autodesk.Revit.DB import FilteredElementCollector, Level
_lv = FilteredElementCollector(doc).OfClass(Level).ToElements()
H.check(u"CAD: منسوبين في المشروع", len(_lv) >= 2, [getattr(l, "Name", "") for l in _lv])
H.check(u"CAD: أعمدة الطابقين اتبنت", u"أعمدة 4" in log2,
        [l for l in log2.splitlines() if u"اتبنى" in l])

sys.exit(H.summary())
