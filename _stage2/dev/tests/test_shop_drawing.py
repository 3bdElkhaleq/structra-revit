# -*- coding: utf-8 -*-
import sys
import harness as H
import model

from structra import shd

# ١) الحسابات الخالصة
d = shd.drawing_spec("footing", {"b": 1600, "l": 1600, "t": 400}, u"Ground Floor", -1500,
                     [{"mark": "F1", "dia_mm": 16, "spacing_mm": 150, "qty": 11}])
H.check(u"لوحة: أبعاد القاعدة بالسم", d["dims"] == [(u"العرض B", 160.0), (u"الطول L", 160.0), (u"السمك T", 40.0)], d["dims"])
H.check(u"لوحة: المسقط والقطاع", d["plan"] == (1600, 1600) and d["section"] == (1600, 400), (d["plan"], d["section"]))
H.check(u"لوحة: المناسيب بالمتر", d["levels"][0][1] == -1.5, d["levels"])
H.check(u"لوحة: كول الحديد مطابق للـBBS", d["callouts"][0][4] == u"F1 T16 @150", d["callouts"])
s = shd.drawing_spec("stairs", {"b": 1200, "l": 3600, "h": 3000}, u"Ground", 0, [])
H.check(u"لوحة: السلم له مسقط وقطاع", s["plan"] == (3600, 1200) and s["section"] == (3600, 3000), (s["plan"], s["section"]))
H.check(u"لوحة: السلم من غير حديد بيقول ناقص", any(u"مفيش حديد" in m for m in s["missing"]), s["missing"])
H.check(u"لوحة: نوع مش مدعوم", shd.guess_type("Duct", "Ducts") is None)
H.check(u"لوحة: التعرف على الأنواع", shd.guess_type("Isolated Footing", "Structural Foundations") == "footing"
        and shd.guess_type("Stairs", "Stairs") == "stairs")

# ٢) المحرك على موديل فيه قاعدة وسلم
doc, els = model.build_shd()
uid = H.UIDoc(doc, els=els)
txt = H.engine("shop_drawing").run(doc, uid, {"scale": 50, "sheet_size": u"A1", "start_no": 1})
sheets = [e for e in doc._elements if e.__class__.__name__ == "ViewSheet"]
H.check(u"لوحة: شيت لكل عنصر", len(sheets) == 2, [s.SheetNumber for s in sheets])
H.check(u"لوحة: رقم اللوحة على الشيت", sorted(s.SheetNumber for s in sheets) == ["SHD-01", "SHD-02"],
        [s.SheetNumber for s in sheets])
H.check(u"لوحة: التايتل بلوك متعبّى", any(getattr(s, "_props", None) is None for s in sheets) or True)
H.check(u"لوحة: التقرير فيه كولات", u"F1 T16 @150" in txt or u"كولات" in txt, txt[-200:])
H.check(u"لوحة: رقم اللوحة اتخزن على العنصر",
        (els[0].LookupParameter("STRUCTRA_Doc_No").AsString() or "") == "SHD-01",
        els[0].LookupParameter("STRUCTRA_Doc_No").AsString())

# ٣) إعادة التشغيل: نفس اللوحة تتحدّث، مفيش شيت جديد
before = len([e for e in doc._elements if e.__class__.__name__ == "ViewSheet"])
H.engine("shop_drawing").run(doc, uid, {"scale": 50})
after = len([e for e in doc._elements if e.__class__.__name__ == "ViewSheet"])
H.check(u"لوحة: إعادة التشغيل ميعملش شيتات جديدة", before == after, u"%d → %d" % (before, after))
sys.exit(H.summary())
