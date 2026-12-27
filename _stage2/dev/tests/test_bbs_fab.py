# -*- coding: utf-8 -*-
import sys
import harness as H
import model

doc = model.bind_params(model.build())
uid = H.UIDoc(doc)
txt = H.engine("bbs_fab").run(doc, uid, {"only_structra": True})
H.check(u"BBS تصنيع: البنود ظهرت", u"الملخص" in txt, [l for l in txt.splitlines() if u"الملخص" in l])
H.check(u"BBS تصنيع: الوزن اتحسب W=D²/162 (3 سيخ × 6.4م × 1.58 = 30.3 كجم)", u"30.3" in txt)
rebars = [e for e in doc._elements if e.__class__.__name__ == "Rebar"]
shapes = [r.LookupParameter("STRUCTRA_Shape_Code").AsString() for r in rebars if r.LookupParameter("STRUCTRA_Shape_Code")]
H.check(u"BBS تصنيع: الشكل اتكتب على الأسياخ", all(s == "00" for s in shapes) and len(shapes) == 3, shapes)
wl = [r.LookupParameter("STRUCTRA_Weight_kg").AsDouble() for r in rebars if r.LookupParameter("STRUCTRA_Weight_kg")]
H.check(u"BBS تصنيع: الوزن اتكتب على كل سيخ (10.11 كجم للسيخ)", wl and all(abs(x - 10.11) < 0.05 for x in wl), wl)
scheds = [e for e in doc._elements if e.__class__.__name__ == "ViewSchedule"]
H.check(u"BBS تصنيع: جدول القص اتعمل", len(scheds) == 1 and scheds[0].Name == u"STRUCTRA جدول القص", [s.Name for s in scheds])
H.engine("bbs_fab").run(doc, uid, {})
H.check(u"BBS تصنيع: التشغيل التاني ميعملش جدول تاني",
        len([e for e in doc._elements if e.__class__.__name__ == "ViewSchedule"]) == 1)
sys.exit(H.summary())
