# -*- coding: utf-8 -*-
"""اختبار المحركات الموجودة بعد إصلاح الدوال المشتركة (_common)."""
import sys
import harness as H
import model

doc = model.build()
uidoc = H.UIDoc(doc)

txt = H.engine("bbs_schedule").run(doc, uidoc, {"schedule_name": u"STRUCTRA BBS"})
H.check(u"BBS: بيرجع تقرير فيه اسم الجدول", u"STRUCTRA BBS" in (txt or u""), (txt or u"")[:80])
scheds = [e for e in doc._elements if e.__class__.__name__ == "ViewSchedule"]
H.check(u"BBS: اتعمل Schedule واحد", len(scheds) == 1, u"عدد=%d" % len(scheds))
txt2 = H.engine("bbs_schedule").run(doc, uidoc, {"schedule_name": u"STRUCTRA BBS"})
H.check(u"BBS: التشغيل التاني ميعملش جدول تاني", len([e for e in doc._elements if e.__class__.__name__ == "ViewSchedule"]) == 1)

# الفتحات: فتحة في بلاطة عند تقاطع محورين
txt3 = H.engine("openings").run(doc, uidoc, {"openings": [
    {"host": u"floor", "level": u"Ground Floor", "grid": u"A-1",
     "w_mm": 800, "d_mm": 800, "mark": u"O-1"}]})
H.check(u"فتحات: التقرير مطلع جدول نتائج", u"O-1" in (txt3 or u""), (txt3 or u"")[:120])
ops = [c for c in doc.Created if c[0] == "opening"]
H.check(u"فتحات: اتعمل Opening فعلي", len(ops) == 1, u"عدد=%d" % len(ops))

sys.exit(H.summary())
