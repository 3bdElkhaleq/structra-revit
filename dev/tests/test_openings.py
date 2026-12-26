# -*- coding: utf-8 -*-
import sys
import harness as H
import model

doc = model.build()
link = model.build_link()
from Autodesk.Revit.DB import RevitLinkInstance
li = RevitLinkInstance("ARCH.rvt", link, doc=doc)
doc.Add(li)

op = H.engine("openings_proj")
txt = op.run(doc, H.UIDoc(doc), {"mode": u"door", "create": True, "match_by": u"mark"})
opens = [c for c in doc.Created if c[0] == "opening"]
H.check(u"أبواب: فتحة واحدة اتعملت", len(opens) == 1, u"عدد=%d" % len(opens))
H.check(u"أبواب: التقرير فيه العلامة D-1", u"D-1" in txt, txt[-160:])

txt2 = op.run(doc, H.UIDoc(doc), {"mode": u"door", "create": True, "match_by": u"mark"})
opens2 = [c for c in doc.Created if c[0] == "opening"]
H.check(u"أبواب: التشغيل التاني ميعملش فتحة تانية (idempotent)", len(opens2) == 1, u"عدد=%d" % len(opens2))

txt3 = op.run(doc, H.UIDoc(doc), {"mode": u"window", "create": True, "match_by": u"mark"})
opens3 = [c for c in doc.Created if c[0] == "opening"]
H.check(u"شبابيك: فتحة الشباك اتعملت", len(opens3) == 2, u"عدد=%d" % len(opens3))

# معاينة بدون تنفيذ
txt4 = op.run(doc, H.UIDoc(doc), {"mode": u"door", "create": False})
H.check(u"معاينة: مفيش فتحات جديدة", len([c for c in doc.Created if c[0]=="opening"]) == 2)
sys.exit(H.summary())
