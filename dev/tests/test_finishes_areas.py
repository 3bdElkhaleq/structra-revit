import sys
# -*- coding: utf-8 -*-
import harness as H
import model

doc = model.bind_params(model.build())
uid = H.UIDoc(doc)

txt = H.engine("finishes").run(doc, uid, {"room_height_mm": 3000.0, "floor_finish": u"بلاط",
                                          "wall_finish": u"محارة", "ceiling_finish": u"محارة"})
rooms = [e for e in doc._elements if e.__class__.__name__ == "Room"]
vals = [r.LookupParameter("STRUCTRA_Area_m2") for r in rooms]
H.check(u"تشطيبات: كتب المساحة على كل غرفة", all(v is not None for v in vals), u"%s" % [v.AsDouble() if v else None for v in vals])
H.check(u"تشطيبات: تقرير فيه إجمالي المساحة", u"الإجمالي" in txt)
scheds = [e for e in doc._elements if e.__class__.__name__ == "ViewSchedule"]
H.check(u"تشطيبات: جدول واحد", len(scheds) == 1, u"عدد=%d" % len(scheds))
H.engine("finishes").run(doc, uid, {"room_height_mm": 3000.0})
H.check(u"تشطيبات: التشغيل التاني ميعملش جدول تاني",
        len([e for e in doc._elements if e.__class__.__name__ == "ViewSchedule"]) == 1)

txt2 = H.engine("areas_sched").run(doc, uid, {})
H.check(u"مساحات: تقرير فيه الإجمالي", u"الإجمالي" in txt2)
H.check(u"مساحات: جدولين اتعملوا (غرف + مناسيب)",
        len([e for e in doc._elements if e.__class__.__name__ == "ViewSchedule"]) == 3,
        u"عدد=%d" % len([e for e in doc._elements if e.__class__.__name__ == "ViewSchedule"]))
names = sorted([e.Name for e in doc._elements if e.__class__.__name__ == "ViewSchedule"])
H.check(u"مساحات: أسماء الجداول صح", u"STRUCTRA المساحات - مناسيب" in names, u"%s" % names)
sys.exit(H.summary())
