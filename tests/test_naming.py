# -*- coding: utf-8 -*-
"""قاعدة التكرار: نفس الاسم = تحديث في المكان، مش فشل ومش نسخة تانية."""
import sys
import harness as H
import model

from structra import naming, params

doc = model.build()
params.ensure(doc)

#  ١) جدول بنفس الاسم مرتين: مرة واحدة بس في الموديل
cat = None
from Autodesk.Revit.DB import Category, BuiltInCategory, ViewSchedule, ViewSheet, FamilySymbol
cat = Category.GetCategory(doc, BuiltInCategory.OST_Rebar)
s1, c1 = naming.ensure_schedule(doc, u"STRUCTRA BBS", cat.Id)
s2, c2 = naming.ensure_schedule(doc, u"STRUCTRA BBS", cat.Id)
H.check(u"الجدول اتعمل مرة واحدة", c1 is True and c2 is False, (c1, c2))
H.check(u"نفس الجدول رجع في المرة التانية", s1 is s2)
s3, c3 = naming.ensure_schedule(doc, u"structra bbs  ", cat.Id)
H.check(u"الاسم بحروف/مسافات مختلفة = نفس الجدول", s3 is s1 and c3 is False)

#  ٢) مفيش استثناء لما نعيد التسمية لنفس الاسم
ok_rename = True
try:
    naming.rename_view(s1, u"STRUCTRA BBS")
except Exception:
    ok_rename = False
H.check(u"إعادة التسمية لنفس الاسم مش بتفشل", ok_rename)

#  ٣) اسم مشغول: بياخد اسم فاضي بدل ما يفشل
v = ViewSchedule("اسم مشغول", doc=doc)
doc.Add(v)
nm = naming.unique_name(doc, u"اسم مشغول")
H.check(u"اسم مشغول -> اسم فاضي", nm != u"اسم مشغول", nm)

#  ٤) شيت بنفس الرقم مرتين
sym = FamilySymbol("A1 metric", "Titleblock", doc)
doc.Add(sym)
sh1, k1 = naming.ensure_sheet(doc, u"SD-01", sym, u"تفاصيل")
sh2, k2 = naming.ensure_sheet(doc, u"SD-01", sym, u"تفاصيل")
H.check(u"الشيت اتعمل مرة واحدة", k1 is True and k2 is False, (k1, k2))
H.check(u"نفس الشيت رجع", sh1 is sh2)
sheets = [e for e in doc._elements if isinstance(e, ViewSheet)]
H.check(u"مفيش شيت مكرر برقم SD-01",
        len([s for s in sheets if (s.SheetNumber or "") == u"SD-01"]) == 1)

#  ٥) تشغيل زرار «جداول» مرتين: مفيش خطأ «Name must be unique»
from structra import buttons, specs, bridge
class _U(object):
    def __init__(self, d, els):
        self.Selection = H.Sel(els)
        self.ActiveView = None
        self.Document = d
els = [e for e in doc._elements if getattr(e, "_bic", None) is not None]
bridge.doc_uidoc = lambda: (doc, _U(doc, els))
t1 = buttons.run("bbs_schedule", specs.ALL.get("bbs_schedule"), u"جداول", show_report=False)
t2 = buttons.run("bbs_schedule", specs.ALL.get("bbs_schedule"), u"جداول", show_report=False)
H.check(u"التشغيل التاني مبيعملش خطأ اسم مكرر",
        isinstance(t2, str) and u"Name must be unique" not in t2, (t2 or u"")[:200])
H.check(u"التشغيل التاني بيقول إنه بيتحدّث",
        isinstance(t2, str) and (u"موجود" in t2 or u"هيتحدّث" in t2))
n_sched = len([e for e in doc._elements if isinstance(e, ViewSchedule) and (e.Name or "").startswith(u"STRUCTRA BBS")])
H.check(u"جدول STRUCTRA BBS واحد بس", n_sched == 1, u"%d" % (n_sched,))

#  ٦) نفس القاعدة على مساحات
from structra import elements
from structra.elements import areas_sched
areas_sched.doc = doc
a1 = areas_sched._create_schedule(u"STRUCTRA المساحات - غرف", cat)
a2 = areas_sched._create_schedule(u"STRUCTRA المساحات - غرف", cat)
H.check(u"جدول المساحات بيتحدّث مش بيتكرر", a1 is a2)

sys.exit(H.summary())
