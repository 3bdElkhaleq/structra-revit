# -*- coding: utf-8 -*-
"""الفحص الشامل: بيغطي كل الأدوات، مبيعدلش الموديل، ومبيقعش."""
import sys
import harness as H
import model

import Autodesk.Revit.DB as DB
from structra import bridge, outline, selfcheck

doc = model.build()
bridge.doc_uidoc = lambda: (doc, None)

#  عدّاد لمجموعات التراجع
class _TG(object):
    started = 0
    rolled = 0

    def __init__(self, d, name=u""):
        self.d = d

    def Start(self):
        _TG.started += 1
        return True

    def RollBack(self):
        _TG.rolled += 1
        return True

    def Commit(self):
        return True

_RealTG = DB.TransactionGroup
DB.TransactionGroup = _TG

names = selfcheck._engine_names()
txt = selfcheck.run(show_report=False)

H.check(u"الفحص بيرجع تقرير", isinstance(txt, str) and u"فحص شامل" in txt, (txt or u"")[:80])
H.check(u"التقرير فيه عدد الأدوات", u"الأدوات: %d" % (len(names),) in txt,
        [l for l in (txt or u"").splitlines() if u"الأدوات:" in l][:1])
H.check(u"كل أداة اشتغلت جوه مجموعة واترولباك", _TG.rolled == len(names),
        u"started=%d rolled=%d engines=%d" % (_TG.started, _TG.rolled, len(names)))
H.check(u"الفحص مبيوقفش على أداة واقعة",
        u"وقعت" in txt or u"هتتخطى" in txt or u"هتشتغل" in txt)

#  أداة بتوقع: الفحص يكمل ويقول عليها
import structra.elements.columns as _cols
_orig = _cols.run
def _boom(*a, **k):
    raise RuntimeError("عطل متعمد للاختبار")
_cols.run = _boom
TG_before = _TG.rolled
txt2 = selfcheck.run(show_report=False)
_cols.run = _orig
H.check(u"أداة بتوقع: الفحص كمل", isinstance(txt2, str) and u"عطل متعمد" in txt2,
        [l for l in (txt2 or u"").splitlines() if u"عطل" in l][:1])
H.check(u"أداة بتوقع: الباقي اتنفذ", _TG.rolled - TG_before == len(names))

DB.TransactionGroup = _RealTG

#  تصنيف نتائج المحرك
st, errs, warns, dones = selfcheck._classify(u"[تم] عمل حاجة\n[خطأ] عنصر اتخطى\n[تحذير] خد بالك")
H.check(u"تصنيف: فيه خطأ = هتتخطى", st == u"هتتخطى" and errs and warns and dones)
st2, _e, _w, _d = selfcheck._classify(u"[تم] عمل حاجة")
H.check(u"تصنيف: نجاح", st2 == u"هتشتغل")
H.check(u"تصنيف: فاضي", selfcheck._classify(u"")[0] == u"مفيش نتيجة")

#  حدود البلاطة: L و U والمستطيل
L = [(0, 0), (6000, 0), (6000, 4000), (3000, 4000), (3000, 8000), (0, 8000)]
U = [(0, 0), (9000, 0), (9000, 6000), (6000, 6000), (6000, 3000), (3000, 3000),
     (3000, 6000), (0, 6000)]
_orig_poly = outline.polygon
outline.polygon = lambda el, T=None: L
rs, note = outline.rects_for(object(), None)
H.check(u"شكل L: اتقسم لمستطيلين", len(rs) == 2, u"%s %s" % (rs, note))
H.check(u"شكل L: المساحة الكلية صح",
        abs(sum((x1 - x0) * (y1 - y0) for (x0, x1, y0, y1) in rs) - (6000 * 4000 + 3000 * 4000)) < 1.0,
        u"%s" % (rs,))
outline.polygon = lambda el, T=None: U
rs2, note2 = outline.rects_for(object(), None)
H.check(u"شكل U: اتقسم صح", len(rs2) == 3, u"%s" % (rs2,))
H.check(u"شكل U: المساحة صح",
        abs(sum((x1 - x0) * (y1 - y0) for (x0, x1, y0, y1) in rs2) - (9000 * 6000 - 3000 * 3000)) < 1.0,
        u"%s" % (rs2,))
outline.polygon = lambda el, T=None: [(0, 0), (6000, 0), (6000, 4000), (0, 4000)]
rs3, note3 = outline.rects_for(object(), None)
H.check(u"مستطيل: مستطيل واحد", len(rs3) == 1 and note3 == u"مستطيلة", note3)
outline.polygon = lambda el, T=None: None
rs4, note4 = outline.rects_for(object(), None)
H.check(u"حد مش مقروء: مفيش مستطيلات ورسالة", rs4 == [] and u"مش قادر" in note4, note4)
outline.polygon = _orig_poly

sys.exit(H.summary())
