# -*- coding: utf-8 -*-
"""الحصر: خرسانة + شدة + حديد على موديل هندسة حقيقية (Solid/Face/EdgeLoop).

الأرقام متحسبة بالإيد ومقارنة:
  C-1 عمود 0.4×0.6×3.0  -> 0.720 م³ · شدة 2×(0.4+0.6)×3 = 6.00 م²
  B-1 كمرة 5.0×0.6×0.6  -> 1.800 م³ · شدة (2×0.6+0.6)×5 = 9.00 م²
  S-1 بلاطة L سماكة 0.2 -> (6×4 + 3×4)×0.2 = 7.200 م³ · شدة 36 + 28×0.2 = 41.60 م²
  F-1 قاعدة 1.6×1.6×0.4  -> 1.024 م³ · شدة 2×(1.6+1.6)×0.4 = 2.56 م²
  W-1 حائط 5.0×0.2×3.0   -> 3.000 م³ · شدة 2×5×3 = 30.00 م²
  حديد C-1: 14 سيخ × 3.0 م T16 = 14×3×1.578 = 66.3 كجم
"""
import sys
import harness as H
import model

from structra import takeoff

doc = model.build_takeoff()
rep = takeoff.report(doc)
rows = {}
for el in takeoff.elements(doc):
    r = takeoff.element_row(doc, el)
    rows[r["mark"]] = r

def near(a, b, tol=0.01):
    return a is not None and abs(float(a) - float(b)) <= tol

H.check(u"قرا كل العناصر (5)", len(rows) == 5, u"%s" % (sorted(rows),))
H.check(u"عمود: خرسانة 0.720 م³", near(rows["C-1"]["vol"], 0.72, 0.001), rows["C-1"]["vol"])
H.check(u"عمود: شدة 6.00 م²", near(rows["C-1"]["shut"], 6.0), rows["C-1"]["shut"])
H.check(u"كمرة: خرسانة 1.800 م³", near(rows["B-1"]["vol"], 1.8, 0.001), rows["B-1"]["vol"])
H.check(u"كمرة: شدة 9.00 م²", near(rows["B-1"]["shut"], 9.0), rows["B-1"]["shut"])
H.check(u"بلاطة L: خرسانة 7.200 م³", near(rows["S-1"]["vol"], 7.2, 0.001), rows["S-1"]["vol"])
H.check(u"بلاطة L: شدة 41.60 م² (حد فعلي مش مستطيل محيط)", near(rows["S-1"]["shut"], 41.6, 0.02),
        rows["S-1"]["shut"])
H.check(u"قاعدة: 1.024 م³ و 2.56 م²",
        near(rows["F-1"]["vol"], 1.024, 0.001) and near(rows["F-1"]["shut"], 2.56),
        (rows["F-1"]["vol"], rows["F-1"]["shut"]))
H.check(u"حائط: 3.000 م³ و 30.00 م²",
        near(rows["W-1"]["vol"], 3.0, 0.001) and near(rows["W-1"]["shut"], 30.0),
        (rows["W-1"]["vol"], rows["W-1"]["shut"]))
H.check(u"حديد العمود 66.3 كجم", near(rows["C-1"]["kg"], 66.3, 0.2), rows["C-1"]["kg"])

#  مفيش تخطي صامت: كل عنصر من غير حديد بيقول السبب والحل
H.check(u"البلاطة مش متخطاة", u"S-1" in rep and u"| S-1 |" in rep)
H.check(u"اللي من غير حديد بيقول السبب",
        all(u"%s" % (m,) in rep for m in ("B-1", "F-1", "S-1", "W-1")) and
        u"شغّل زرار التسليح" in rep)
H.check(u"الإجماليات ظاهرة", u"الإجمالي" in rep and u"13.74" in rep, [l for l in rep.splitlines() if u"الإجمالي" in l])

#  عنصر من غير هندسة: سبب واضح مش تخطي
from Autodesk.Revit.DB import SolidElement, BuiltInCategory
bare = SolidElement("X-1", BuiltInCategory.OST_StructuralColumns, [(0, 0), (300, 0), (300, 300), (0, 300)], 0, 1000, doc)
bare._solid = None
def _nog(options=None):
    return None
bare.get_Geometry = _nog
r = takeoff.element_row(doc, bare)
H.check(u"عنصر من غير هندسة: سبب مكتوب",
        r["vol"] is None and r["why"] and (u"مفيش" in r["why"][0] or u"الهندسة" in r["why"][0]), r["why"])

#  نافذة على محرك «جداول»: تقرير الحصر بيطلع معاه
from structra import buttons, specs, params
from Autodesk.Revit.DB import BuiltInCategory as BIC
params.ensure(doc)
import harness as H2
class _U(object):
    def __init__(self, doc, els):
        self.Selection = H2.Sel(els)
        self.ActiveView = None
        self.Document = doc
from structra import bridge
bridge.doc_uidoc = lambda: (doc, _U(doc, takeoff.elements(doc)))
txt = buttons.run("bbs_schedule", specs.ALL.get("bbs_schedule"), u"جداول", show_report=False)
H.check(u"زرار «جداول» بيطلع الحصر", isinstance(txt, str) and u"الحصر — خرسانة وشدة وحديد" in txt,
        (txt or u"")[-200:])
sys.exit(H.summary())
