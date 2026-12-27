# -*- coding: utf-8 -*-
"""بند ١٣ — مستخلص مقاول الباطن: لكل مقاول ولكل بند.

الكمية المتعاقد، المنفذ، الخصومات، المحتجز، المدفوع سابقاً، وصافي المستحق
هذه الفترة — بنفس حماية الزيادة على التعاقدي.
"""
import os

from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List

from structra.elements import _common
from structra.elements._common import _s, err, warn, info, ok, table
from structra import boq, boq_source, sheet_out

doc = None
uidoc = None
LOG = []

CONFIG = {
    "excel_path": u"",
    "retention_pct": 5.0,
    "sheet_number": u"BL-03",
    "sheet_name": u"مستخلص مقاول الباطن",
    "export_folder": u"",
    "export_csv": True,
    "write_params": True,
    "block_on_overclaim": True,
}


def main():
    LOG.append(u"STRUCTRA — مستخلص مقاول الباطن")
    LOG.append(u"=" * 60)
    items, errors, src, headers = boq_source.read(doc, CONFIG.get("excel_path"))
    if errors:
        warn(u"أخطاء في البيانات (%d):" % (len(errors),))
        for e in errors[:10]:
            LOG.append(u"- " + e)
    if not items:
        err(u"مفيش بنود مقروءة من %s." % (src,))
        return u"\n".join(LOG)
    info(u"المصدر: %s — %d بند" % (src, len(items)))

    subs = boq.subcontractor_summary(items, CONFIG.get("retention_pct"))
    cert = boq.certificate(items, CONFIG.get("retention_pct"), 0.0)
    rows = []
    for g in subs["rows"]:
        rows.append([g["subcontractor"], g["items"], boq.money(g["contract_value"]),
                     boq.money(g["executed_value"]), boq.money(g["deductions"]),
                     boq.money(g["retention"]), boq.money(g["previous_value"]),
                     boq.money(g["net"])])
    t = subs["totals"]

    tr = Transaction(doc, u"STRUCTRA subcontractors")
    tr.Start()
    try:
        if CONFIG.get("write_params", True) and src == u"الموديل":
            _write(items, subs)
        out = sheet_out.write_table(
            doc, u"STRUCTRA — مستخلص مقاول الباطن", u"مستخلص مقاول الباطن", rows,
            [u"مقاول الباطن", u"عدد البنود", u"قيمة التعاقد", u"قيمة المنفذ",
             u"خصومات", u"محتجز", u"مدفوع سابقاً", u"صافي المستحق"],
            [60, 22, 36, 36, 26, 26, 34, 36],
            sheet_number=CONFIG.get("sheet_number"), sheet_name=CONFIG.get("sheet_name"),
            notes=[u"الإجمالي: تعاقد %s · منفذ %s · محتجز %s · صافي %s"
                   % (boq.money(t["contract_value"]), boq.money(t["executed_value"]),
                      boq.money(t["retention"]), boq.money(t["net"])),
                   u"نسبة المحتجز: %s%%" % (boq.qty(CONFIG.get("retention_pct"), 1),)])
        tr.Commit()
    except Exception:
        if tr.HasStarted():
            tr.RollBack()
        raise

    LOG.append(u"")
    LOG.append(table(rows, [u"مقاول الباطن", u"بنود", u"التعاقد", u"المنفذ",
                            u"خصومات", u"محتجز", u"سابق", u"الصافي"]))
    LOG.append(u"")
    ok(u"الإجمالي: تعاقد %s · منفذ %s · محتجز %s · صافي مستحق %s"
       % (boq.money(t["contract_value"]), boq.money(t["executed_value"]),
          boq.money(t["retention"]), boq.money(t["net"])))
    if cert["over_claims"]:
        warn(u"بنود زيادة على التعاقدي (%d) — لازم تسوية قبل الاعتماد:" % (len(cert["over_claims"]),))
        for o in cert["over_claims"]:
            LOG.append(u"- %s: زيادة %s %s" % (o["item"], boq.qty(o["qty"]), o["unit"]))
    if out.get("view") is not None:
        ok(u"الجدول على شيت %s" % (CONFIG.get("sheet_number"),))
    folder = CONFIG.get("export_folder") or u""
    if folder and CONFIG.get("export_csv", True):
        p = sheet_out.export_csv(os.path.join(folder, u"STRUCTRA_subcontractors.csv"),
                                 [u"Subcontractor", u"Items", u"Contract", u"Executed",
                                  u"Deductions", u"Retention", u"Previous", u"Net"], rows)
        info(u"CSV: %s" % (p or u"فشل",))
    return u"\n".join(LOG)


def _write(items, subs):
    """يكتب صافي المستحق على عناصر كل مقاول (المصدر: الموديل)."""
    from Autodesk.Revit.DB import FilteredElementCollector
    from structra import params as sp
    per_sub = dict((g["subcontractor"], g) for g in subs["rows"])
    try:
        els = FilteredElementCollector(doc).WhereElementIsNotElementType().ToElements()
    except Exception:
        return
    n = 0
    for el in els:
        item = sheet_out.get_txt(el, [u"STRUCTRA_BOQ_Item"], u"").strip()
        if not item:
            continue
        sub = sheet_out.get_txt(el, [u"STRUCTRA_Subcontractor"], u"").strip() or u"غير محدد"
        g = per_sub.get(sub)
        if g is None:
            continue
        sp.write(el, {u"STRUCTRA_Retention": round(g["retention"], 2),
                      u"STRUCTRA_Net_Payable": round(g["net"], 2),
                      u"STRUCTRA_Subcontractor": sub})
        n += 1
    if n:
        ok(u"اتكتب المحتجز وصافي المستحق على %d عنصر" % (n,))


def run(document, uidocument, overrides=None, elements=None):
    global doc, uidoc, LOG
    doc = document
    uidoc = uidocument
    LOG = []
    _common.set_log(LOG, doc, uidoc)
    for k, v in (overrides or {}).items():
        if v is not None:
            CONFIG[k] = v
    return main()
