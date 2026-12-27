# -*- coding: utf-8 -*-
"""تاجات الحديد: تجميع، منع تراكب، MRA/مفرد، والتقرير."""
import sys
import harness as H
import model

from structra import tagging

#  ١) تجميع: نفس الخط = مجموعة واحدة، خط تاني = مجموعة تانية
bars = [
    {"id": 1, "mark": "B1", "p1": (0, 0), "p2": (1000, 0)},
    {"id": 2, "mark": "B1", "p1": (0, 8), "p2": (1000, 8)},      # نفس الخط تقريبًا
    {"id": 3, "mark": "B1", "p1": (0, 120), "p2": (1000, 120)},  # خط تاني
    {"id": 4, "mark": "", "p1": (0, 240), "p2": (1000, 240)},    # بلا علامة
]
gl = tagging.group_bars(bars, merge_bands=False)
H.check(u"تجميع الأسياخ على نفس الخط", len(gl) == 3, len(gl))
H.check(u"السيخين القريبين في مجموعة واحدة", len(gl[0]["bars"]) == 2,
        [len(g["bars"]) for g in gl])

#  نفس العلامة على خطوط متتالية = شريط واحد (تاج واحد للشبكة)
gb = tagging.group_bars(bars)
H.check(u"الخطوط المتتالية بنفس العلامة بقت شريط واحد", len(gb) == 2,
        [(g["mark"], len(g["bars"]), g.get("is_band")) for g in gb])
H.check(u"الشريط ضم كل أسياخ العلامة", len([g for g in gb if g["mark"] == "B1"][0]["bars"]) == 3,
        [(g["mark"], len(g["bars"])) for g in gb])

#  ٢) خطة: MRA للشريط، ومفيش تراكب
res = tagging.plan(bars, element_box=(-50, -50, 1050, 300))
H.check(u"تاج واحد للمجموعة (MRA)", res["stats"]["mra"] == 1, res["stats"])
H.check(u"تاج الشبكة اتعلّق على كل الأسياخ",
        [len(p["bars"]) for p in res["placements"] if p["method"] == "mra"] == [3],
        [(p["method"], len(p["bars"])) for p in res["placements"]])

#  شبكة قاعدة: 11 سيخ متوازي بنفس العلامة = تاج واحد مش 11
mesh = [{"id": 100 + i, "mark": "F1", "p1": (150, 150 + i * 130), "p2": (1450, 150 + i * 130)}
        for i in range(11)]
rm = tagging.plan(mesh, element_box=(0, 0, 1600, 1600))
H.check(u"شبكة 11 سيخ = تاج واحد", rm["stats"]["mra"] == 1 and rm["stats"]["skipped"] == 0,
        rm["stats"])
H.check(u"التاج على الـ11 سيخ كلهم", len(rm["placements"][0]["bars"]) == 11,
        len(rm["placements"][0]["bars"]))
H.check(u"السيخ بلا علامة اتخطى بسببه",
        any(u"مفيش علامة" in s["why"] for s in res["skipped"]), res["skipped"])
rects = [p["rect"] for p in res["placements"]]
overlap = [(i, j) for i in range(len(rects)) for j in range(i + 1, len(rects))
           if tagging.overlaps(rects[i], rects[j], gap=0)]
H.check(u"مفيش تراكب بين التاجات", not overlap, overlap)
H.check(u"التاجات بره حدود العنصر",
        all(tagging._outside(r, (-50, -50, 1050, 300)) for r in rects), rects)

#  ٣) ازدحام: عشرين سيخ على عشرين خط = عشرين تاج، لسه مفيش تراكب
many = [{"id": i, "mark": "T%d" % i, "p1": (0, i * 30), "p2": (2000, i * 30)}
        for i in range(20)]
r2 = tagging.plan(many, element_box=(-50, -50, 2050, 620))
rr = [p["rect"] for p in r2["placements"]]
ov = [(i, j) for i in range(len(rr)) for j in range(i + 1, len(rr))
      if tagging.overlaps(rr[i], rr[j], gap=0)]
H.check(u"عشرين تاج بدون تراكب", not ov and len(rr) >= 15, (len(rr), ov[:3]))

#  ٤) أقصى عدد تاجات
r3 = tagging.plan(many, element_box=(-50, -50, 2050, 620), max_tags=5)
H.check(u"أقصى عدد تاجات بيتحترم", r3["stats"]["single"] + r3["stats"]["mra"] <= 5, r3["stats"])

#  ٥) التقرير فيه الأرقام والأسباب
txt = tagging.summary_text(res)
H.check(u"التقرير فيه عدد المجموعات والـMRA", u"مجموعة" in txt and u"MRA" in txt, txt)
H.check(u"التقرير فيه سبب التخطي", u"مفيش علامة" in txt, txt)

#  ٦) المحرك على موديل حقيقي (مضيف + حديد بخطوط)
from structra import params, bridge
from structra.elements import rebar_tags
from Autodesk.Revit.DB import BuiltInCategory, XYZ, Rebar, RebarBarType, View, ElementId

doc = model.build()
params.ensure(doc)
host = model.BoxEl("C-1", size=(model.mm(600), model.mm(600), model.mm(3000)))
host._bic = BuiltInCategory.OST_StructuralColumns
host._p("Mark", "C-1")
doc.Add(host)
bt = RebarBarType("T16", doc)
doc.Add(bt)
#  ٤ أسياخ: ٢ على نفس الخط + ٢ على خطين
lines = [((0.0, 0.0, 0.0), (0.0, 0.0, 3.0)), ((0.5, 0.0, 0.0), (0.5, 0.0, 3.0)),
         ((0.0, 0.5, 0.0), (0.0, 0.5, 3.0)), ((0.5, 0.5, 0.0), (0.5, 0.5, 3.0))]
for i, (a, b) in enumerate(lines):
    rb = Rebar("R%d" % i, bt, 3.0, doc)
    rb._p("Mark", "C1-1")
    rb._line = (XYZ(a[0], a[1], a[2]), XYZ(b[0], b[1], b[2]))
    rb._host = host
    rb._bic = BuiltInCategory.OST_Rebar
    doc.Add(rb)
    host._rebars = getattr(host, "_rebars", []) + [rb]

view = View("Section 1", "Section", doc=doc)
doc.Add(view)
doc.ActiveView = view


class _U(object):
    def __init__(self, d, els):
        self.Selection = H.Sel(els)
        self.ActiveView = view
        self.Document = d


uid = _U(doc, [host])
txt = rebar_tags.run(doc, uid, {})
H.check(u"المحرك اشتغل", isinstance(txt, str) and u"تاجات" in txt, (txt or u"")[-200:])
#  المراجع بتوصل للـMRA (ده اللي بيخلي التاج واحد للمجموعة)
_mras = [o for k, o in doc.Created if k == "mra"] if hasattr(doc, "Created") else []
H.check(u"MRA واخد كل مراجع الأسياخ", bool(_mras) and len(getattr(_mras[0], "References", [])) >= 2,
        [len(getattr(m, "References", [])) for m in _mras])
H.check(u"تاجات MRA اتعملت", u"تاجات MRA:" in txt)
n_tags = len([c for c in doc.Created if c[0] in ("tag", "mra")])
H.check(u"فيه تاجات اتزرعت", n_tags > 0, n_tags)

#  ٧) إعادة التشغيل: مفيش تكرار
before = len([c for c in doc.Created if c[0] in ("tag", "mra")])
txt2 = rebar_tags.run(doc, uid, {})
after = len([c for c in doc.Created if c[0] in ("tag", "mra")])
H.check(u"إعادة التشغيل مبتكررش التاجات", after == before, u"%d → %d" % (before, after))

sys.exit(H.summary())
