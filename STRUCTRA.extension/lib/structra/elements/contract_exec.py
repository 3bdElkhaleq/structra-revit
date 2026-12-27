# -*- coding: utf-8 -*-
"""بند ٧ — التعاقدي مقابل المنفذ: كل بند والفارق، والزيادة والنقص.

بيقرا من الإكسل أو من العناصر، وبيطلع جدول على الشيت + قايمة الزيادة والنقص.
مفيش بند بيتقفل لوحده: أي بند مش موجود في البيانات بيتكتب في التقرير.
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
    "tolerance_pct": 0.0,
    "sheet_number": u"BL-02",
    "sheet_name": u"التعاقدي والمنفذ",
    "export_folder": u"",
    "export_csv": True,
}


def main():
    LOG.append(u"STRUCTRA — التعاقدي مقابل المنفذ")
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

    res = boq.contract_vs_executed(items, CONFIG.get("tolerance_pct") or 0.0)
    t = res["totals"]
    rows = []
    for i, r in enumerate(res["rows"], start=1):
        rows.append([i, r["item"], r["unit"], boq.qty(r["contract_qty"]), boq.qty(r["executed"]),
                     boq.qty(r["diff"]),
                     u"—" if r["pct"] is None else u"%.0f%%" % (r["pct"],),
                     boq.money(r["contract_value"]), boq.money(r["executed_value"]), r["status"]])

    tr = Transaction(doc, u"STRUCTRA contract vs executed")
    tr.Start()
    try:
        out = sheet_out.write_table(
            doc, u"STRUCTRA — التعاقدي والمنفذ", u"التعاقدي مقابل المنفذ", rows,
            [u"#", u"البند", u"الوحدة", u"المتعاقد", u"المنفذ", u"الفرق", u"النسبة",
             u"قيمة المتعاقد", u"قيمة المنفذ", u"الحالة"],
            [12, 95, 20, 25, 25, 22, 20, 34, 32, 22],
            sheet_number=CONFIG.get("sheet_number"), sheet_name=CONFIG.get("sheet_name"),
            notes=[u"إجمالي المتعاقد: %s" % (boq.money(t["contract_value"]),),
                   u"إجمالي المنفذ: %s" % (boq.money(t["executed_value"]),),
                   u"الفرق: %s" % (boq.money(t["diff_value"]),),
                   u"نسبة الإنجاز: %s" % (u"—" if t["progress"] is None else u"%.0f%%" % (t["progress"],),)])
        tr.Commit()
    except Exception:
        if tr.HasStarted():
            tr.RollBack()
        raise

    LOG.append(u"")
    LOG.append(table(rows, [u"#", u"البند", u"الوحدة", u"المتعاقد", u"المنفذ", u"الفرق",
                            u"النسبة", u"قيمة المتعاقد", u"قيمة المنفذ", u"الحالة"]))
    LOG.append(u"")
    ok(u"إجمالي المتعاقد %s · المنفذ %s · الفرق %s"
       % (boq.money(t["contract_value"]), boq.money(t["executed_value"]), boq.money(t["diff_value"])))
    if res["over"]:
        warn(u"بنود زيادة (%d): %s" % (len(res["over"]), u"، ".join([r["item"] for r in res["over"]][:10])))
    if res["under"]:
        info(u"بنود ناقصة (%d): %s" % (len(res["under"]), u"، ".join([r["item"] for r in res["under"]][:10])))
    if out.get("view") is not None:
        ok(u"الجدول على شيت %s" % (CONFIG.get("sheet_number"),))
        folder = CONFIG.get("export_folder") or u""
        if folder and CONFIG.get("export_csv", True):
            p = sheet_out.export_csv(os.path.join(folder, u"STRUCTRA_contract_vs_executed.csv"),
                                     [u"#", u"item", u"unit", u"contract", u"executed",
                                      u"diff", u"pct", u"contract_value", u"executed_value", u"status"],
                                     [[i, r["item"], r["unit"], r["contract_qty"], r["executed"],
                                       r["diff"], r["pct"], r["contract_value"], r["executed_value"],
                                       r["status"]] for i, r in enumerate(res["rows"], start=1)])
            info(u"CSV: %s" % (p or u"فشل",))
    return u"\n".join(LOG)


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
