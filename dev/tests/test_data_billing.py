# -*- coding: utf-8 -*-
import sys, os, tempfile
import harness as H
import model

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, "fixture_boq.csv")
TMP = tempfile.mkdtemp()

doc = model.bind_params(model.build())
uid = H.UIDoc(doc)

# ---- ١٠ IFC
txt = H.engine("ifc_data").run(doc, uid, {"export_folder": TMP})
walls = [e for e in doc._elements if e.__class__.__name__ == "Wall"]
ent = [w.LookupParameter("STRUCTRA_IFC_Entity").AsString() for w in walls if w.LookupParameter("STRUCTRA_IFC_Entity")]
H.check(u"IFC: الحوائط اتكتب عليها IfcWall", ent and all(x == "IfcWall" for x in ent), ent)
guid = [w.LookupParameter("STRUCTRA_IFC_Guid").AsString() for w in walls if w.LookupParameter("STRUCTRA_IFC_Guid")]
H.check(u"IFC: GUID التصدير اتكتب", guid and guid[0].startswith("3xAbc"), guid[:1])
H.check(u"IFC: CSV اتصدّر", os.path.exists(os.path.join(TMP, "STRUCTRA_ifc_data.csv")))

# ---- ١١ زمن وتكلفة
from structra import params as sp
els = [e for e in doc._elements if e.__class__.__name__ == "Wall"]
sp.write(els[0], {"STRUCTRA_StartDate": "2026-12-01", "STRUCTRA_FinishDate": "2026-12-10",
                  "STRUCTRA_Cost": 50000.0})
sp.write(els[1], {"STRUCTRA_StartDate": "2026-12-15", "STRUCTRA_FinishDate": "2026-12-25",
                  "STRUCTRA_Cost": 25000.0})
t2 = H.engine("time_cost").run(doc, uid, {"as_of": "2026-12-20", "export_folder": TMP})
H.check(u"زمن/تكلفة: الإجمالي 75,000", u"75000" in t2.replace(",", ""), [l for l in t2.splitlines() if u"إجمالي التكلفة" in l])
st = [e.LookupParameter("STRUCTRA_Status").AsString() for e in els]
H.check(u"زمن/تكلفة: الحالة حسب تاريخ المرجع", st[0] == u"منتهي" and st[1] == u"جاري", st)

# ---- ١٢ BCF تصدير/استيراد
bcf_path = os.path.join(TMP, "test.bcf")
t3 = H.engine("bcf").run(doc, H.UIDoc(doc, els=els[:2]), {"mode": u"export", "file_path": bcf_path,
                                                          "title": u"ملاحظة تنسيق"})
H.check(u"BCF: الملف اتصدّر", os.path.exists(bcf_path), t3[-200:])
t4 = H.engine("bcf").run(doc, uid, {"mode": u"import", "file_path": bcf_path})
H.check(u"BCF: الاستيراد قرا موضوعين", u"اتقرأ 2 موضوع" in t4, [l for l in t4.splitlines() if u"اتقرأ" in l])

# ---- ١٣ مقاول باطن
t5 = H.engine("sub_billing").run(doc, uid, {"excel_path": CSV, "retention_pct": 5.0, "export_folder": TMP})
H.check(u"مقاول باطن: ٤ مقاولين", u"غير محدد" not in t5.split(u"الإجمالي")[0] and u"مقاول التشطيبات" in t5)
H.check(u"مقاول باطن: حماية الزيادة", u"بنود زيادة" in t5)
H.check(u"مقاول باطن: CSV", os.path.exists(os.path.join(TMP, "STRUCTRA_subcontractors.csv")))

# ---- ١٤ مستوى الشركة
COMP = os.path.join(TMP, "company")
t6 = H.engine("company").run(doc, uid, {"mode": u"export", "folder": COMP, "excel_path": CSV,
                                        "project_name": u"عمارة سكنية SAMPLE"})
H.check(u"شركة: ملف المشروع اتصدّر", any(f.startswith("STRUCTRA_company_") for f in os.listdir(COMP)), os.listdir(COMP))
t7 = H.engine("company").run(doc, uid, {"mode": u"aggregate", "folder": COMP})
H.check(u"شركة: جدول التجميع اتعمل", u"1 مشروع" in t7, [l for l in t7.splitlines() if u"مشروع" in l][:2])
sys.exit(H.summary())
