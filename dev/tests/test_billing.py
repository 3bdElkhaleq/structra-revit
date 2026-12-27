# -*- coding: utf-8 -*-
import sys, os
import harness as H
import model

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, "fixture_boq.csv")
doc = model.bind_params(model.build())
uid = H.UIDoc(doc)

cert = H.engine("certificate")
txt = cert.run(doc, uid, {"excel_path": CSV, "retention_pct": 5.0, "advance": 120000.0,
                          "month": u"ديسمبر 2026"})
H.check(u"مستخلص: قيمة الأعمال المنفذة ظهرت", u"قيمة الأعمال المنفذة" in txt)
H.check(u"مستخلص: حماية الزيادة اشتغلت (محارة/بلاط)", u"بنود زيادة" in txt, [l for l in txt.splitlines() if u"زيادة" in l][:2])
H.check(u"مستخلص: الجدول اترسم على الشيت", u"اترسم على شيت" in txt)
H.check(u"مستخلص: التأمين اتحسب", u"تأمين 5" in txt)
sheets = [e for e in doc._elements if e.__class__.__name__ == "ViewSheet"]
H.check(u"مستخلص: شيت واحد", len(sheets) == 1, u"عدد=%d" % len(sheets))

# تشغيل تاني: نفس الشيت، مفيش شيت ولا جدول جديد
cert.run(doc, uid, {"excel_path": CSV, "retention_pct": 5.0, "advance": 120000.0})
H.check(u"مستخلص: التشغيل التاني ميعملش شيت جديد",
        len([e for e in doc._elements if e.__class__.__name__ == "ViewSheet"]) == 1)
drafts = [e for e in doc._elements if e.__class__.__name__ == "ViewDrafting"]
H.check(u"مستخلص: Drafting View واحد بس (بيتعاد بناؤه)", len(drafts) == 1, u"عدد=%d" % len(drafts))

# أعمدة بأسماء مختلفة: الخريطة تتعدل من غير كود
import io
alt = os.path.join(HERE, "fixture_alt.csv")
io.open(alt, "w", encoding="utf-8").write(
    u"Item No,Unit,BOQ Qty,Unit Rate,Executed Qty,Previous Qty,Deduction,Retention,Sub\n"
    u"حفر,م3,100,50,90,80,0,0,مقاول أ\n")
txt_alt = cert.run(doc, uid, {"excel_path": alt, "sheet_number": u"BL-09"})
H.check(u"مستخلص: أعمدة إنجليزية اتقرأت بالخريطة الافتراضية", u"حفر" in txt_alt, txt_alt[-200:])

ce = H.engine("contract_exec")
txt2 = ce.run(doc, uid, {"excel_path": CSV})
H.check(u"تعاقدي/منفذ: التقرير فيه الفرق", u"الفرق" in txt2)
H.check(u"تعاقدي/منفذ: قايمة الزيادة", u"بنود زيادة" in txt2)
H.check(u"تعاقدي/منفذ: شيت BL-02 اتعمل", u"BL-02" in [e.SheetNumber for e in doc._elements if e.__class__.__name__ == "ViewSheet"],
        [e.SheetNumber for e in doc._elements if e.__class__.__name__ == "ViewSheet"])
sys.exit(H.summary())
