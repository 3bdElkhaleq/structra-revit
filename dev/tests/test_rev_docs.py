# -*- coding: utf-8 -*-
import sys
import harness as H
import model

doc = model.bind_params(model.build())
uid = H.UIDoc(doc)

rev = H.engine("revisions")
txt = rev.run(doc, uid, {"revisions": [
    {"number": u"0", "date": u"2026-12-01", "description": u"إصدار للتنفيذ", "by": u"DETA", "to": u"الجهة"},
    {"number": u"1", "date": u"2026-12-26", "description": u"تعديل فتحات", "by": u"DETA", "to": u"الجهة"}],
    "log_sheet": u"SD-REV"})
H.check(u"مراجعات: اتنين مراجعة اتعملوا", u"مراجعات جديدة: 2" in txt, [l for l in txt.splitlines() if u"مراجعات جديدة" in l])
revs = [e for e in doc._elements if e.__class__.__name__ == "Revision"]
H.check(u"مراجعات: Revision حقيقي في المشروع", len(revs) == 2, u"عدد=%d" % len(revs))
H.check(u"مراجعات: سجل على شيت SD-REV", u"SD-REV" in [e.SheetNumber for e in doc._elements if e.__class__.__name__=="ViewSheet"])
rev.run(doc, uid, {"revisions": [{"number": u"0", "description": u"إصدار للتنفيذ"}]})
H.check(u"مراجعات: مفيش تكرار عند إعادة التشغيل",
        len([e for e in doc._elements if e.__class__.__name__ == "Revision"]) == 2)

docs = H.engine("documents")
t1 = docs.run(doc, uid, {"type": u"ir", "subject": u"استلام حوائط خرسانية",
                         "location": u"B-C المستوى 1", "to": u"DETA",
                         "body": u"نشهد بأن أعمال الحوائط الخرسانية تم تنفيذها طبقاً للرسومات المعتمدة.",
                         "linked": u"W-01, W-02", "date": u"2026-12-26"})
H.check(u"مستندات: IR-001 اتعمل", u"IR-001" in t1, [l for l in t1.splitlines() if u"IR-" in l][:2])
H.check(u"مستندات: الشيت بتاع المستند", u"IR-001" in [e.SheetNumber for e in doc._elements if e.__class__.__name__=="ViewSheet"],
        [e.SheetNumber for e in doc._elements if e.__class__.__name__=="ViewSheet"])
t2 = docs.run(doc, uid, {"type": u"ir", "subject": u"استلام تاني"})
H.check(u"مستندات: الترقيم التلقائي بيمشي (IR-002)", u"IR-002" in t2)
t3 = docs.run(doc, uid, {"type": u"rfi", "subject": u"استفسار عن منسوب"})
H.check(u"مستندات: RFI بيبدأ من RFI-001", u"RFI-001" in t3)
# إعادة نفس الرقم: مفيش شيت جديد
before = len([e for e in doc._elements if e.__class__.__name__=="ViewSheet"])
docs.run(doc, uid, {"type": u"ir", "number": u"IR-001", "subject": u"استلام حوائط"})
after = len([e for e in doc._elements if e.__class__.__name__=="ViewSheet"])
H.check(u"مستندات: نفس الرقم ميعملش شيت جديد", before == after, u"%d → %d" % (before, after))
sys.exit(H.summary())
