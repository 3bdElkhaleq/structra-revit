# -*- coding: utf-8 -*-
"""بند ٦ — المستخلص الشهري: من المقايسة (إكسل أو الموديل) بحماية الزيادة على التعاقدي.

المخرجات:
  - جدول على الشيت برقم ثابت (يتعمل من جديد كل تشغيل، مفيش تكرار).
  - تصدير PDF + CSV لو المسارات متحددة.
  - كتابة صافي المستحق على العناصر لما المصدر يبقى الموديل.
التأمين والدفعة المقدمة مدخلات من الفورم — مش أرقام مخترعة.
"""
from structra.revit_compat import element_id_int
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
    "advance": 0.0,
    "month": u"",
    "sheet_number": u"BL-01",
    "sheet_name": u"المستخلص الشهري",
    "export_folder": u"",
    "export_pdf": False,
    "export_csv": True,
    "write_params": True,
    "block_on_overclaim": True,
}


def _fmt_pct(v):
    return u"—" if v is None else u"%.0f%%" % (v,)


def main():
    LOG.append(u"STRUCTRA — المستخلص الشهري")
    LOG.append(u"=" * 60)

    items, errors, src, headers = boq_source.read(doc, CONFIG.get("excel_path"))
    if errors:
        warn(u"أخطاء في البيانات (%d):" % (len(errors),))
        for e in errors[:12]:
            LOG.append(u"- " + e)
    if not items:
        err(u"مفيش بنود مقروءة من %s — راجع الملف أو بارامترات البنود على العناصر." % (src,))
        return u"\n".join(LOG)
    info(u"المصدر: %s — %d بند" % (src, len(items)))

    res = boq.certificate(items, CONFIG.get("retention_pct"), CONFIG.get("advance"),
                          CONFIG.get("month"))
    t = res["totals"]

    rows = []
    for i, r in enumerate(res["rows"], start=1):
        rows.append([i, r["item"], r["unit"], boq.qty(r["contract_qty"]), boq.qty(r["previous"]),
                     boq.qty(r["this_month"]), boq.qty(r["total"]), _fmt_pct(r["pct"]),
                     boq.money(r["contract_value"]), r["status"]])

    tr = Transaction(doc, u"STRUCTRA certificate")
    tr.Start()
    try:
        if CONFIG.get("write_params", True) and src == u"الموديل":
            _write_net(res)
        out = sheet_out.write_table(
            doc, u"STRUCTRA — المستخلص الشهري",
            u"المستخلص الشهري", rows,
            [u"#", u"البند", u"الوحدة", u"المتعاقد", u"منفذ سابقاً", u"هذا الشهر",
             u"الإجمالي", u"النسبة", u"القيمة التعاقدية", u"الحالة"],
            [12, 95, 20, 25, 25, 22, 22, 20, 32, 22],
            sheet_number=CONFIG.get("sheet_number"), sheet_name=CONFIG.get("sheet_name"),
            notes=[
                u"قيمة الأعمال المنفذة: %s" % (boq.money(t["executed_value"]),),
                u"تأمين %s%%: -%s" % (boq.qty(t["retention_pct"], 1), boq.money(t["retention"])),
                u"خصم دفعة مقدمة: -%s" % (boq.money(t["advance"]),),
                u"قيمة المستخلص: %s" % (boq.money(t["net"]),),
                u"نسبة الإنجاز: %s" % (_fmt_pct(t["progress"]),),
                u"الشهر: %s" % (CONFIG.get("month") or u"—",),
            ])
        tr.Commit()
    except Exception:
        if tr.HasStarted():
            tr.RollBack()
        raise

    LOG.append(u"")
    LOG.append(table(rows, [u"#", u"البند", u"الوحدة", u"المتعاقد", u"سابق", u"الشهر",
                            u"الإجمالي", u"النسبة", u"القيمة", u"الحالة"]))
    LOG.append(u"")
    ok(u"قيمة الأعمال المنفذة: %s" % (boq.money(t["executed_value"]),))
    ok(u"تأمين %s%%: -%s" % (boq.qty(t["retention_pct"], 1), boq.money(t["retention"])))
    if t["advance"]:
        ok(u"خصم دفعة مقدمة: -%s" % (boq.money(t["advance"]),))
    ok(u"قيمة المستخلص: %s" % (boq.money(t["net"]),))
    ok(u"نسبة الإنجاز: %s" % (_fmt_pct(t["progress"]),))

    if res["over_claims"]:
        warn(u"بنود زيادة على التعاقدي (%d): المستخلص مش هيتعتمد قبل تسوية البنود."
             % (len(res["over_claims"]),))
        for o in res["over_claims"]:
            LOG.append(u"- %s: زيادة %s %s (%s) — محتاجة أمر تغيير أو تسوية"
                       % (o["item"], boq.qty(o["qty"]), o["unit"], _fmt_pct(o["pct"])))
    else:
        ok(u"مفيش زيادة على التعاقدي — كل البنود في الحدود.")

    if out.get("view") is not None:
        ok(u"الجدول اترسم على شيت %s" % (CONFIG.get("sheet_number"),))
        _export(out, res["rows"])
    else:
        warn(u"الجدول مش اترسم: %s" % (out.get("error") or u"مفيش Drafting View",))

    if CONFIG.get("block_on_overclaim") and res["over_claims"]:
        info(u"الاعتماد متوقف على تسوية بنود الزيادة (زي ما في التصميم المعتمد).")
    return u"\n".join(LOG)


def _write_net(res):
    from Autodesk.Revit.DB import FilteredElementCollector
    from structra import params as sp
    try:
        els = FilteredElementCollector(doc).WhereElementIsNotElementType().ToElements()
    except Exception:
        return
    by_item = {}
    for r in res["rows"]:
        by_item[r["item"]] = r
    n = 0
    for el in els:
        item = sheet_out.get_txt(el, [u"STRUCTRA_BOQ_Item"], u"").strip()
        if not item or item not in by_item:
            continue
        r = by_item[item]
        sp.write(el, {u"STRUCTRA_Executed_Qty": r["total"],
                      u"STRUCTRA_Previous_Qty": r["previous"],
                      u"STRUCTRA_Net_Payable": r["executed_value"],
                      u"STRUCTRA_Progress": r["pct"]})
        n += 1
    if n:
        ok(u"اتكتب على %d عنصر: المنفذ، السابق، صافي المستحق، نسبة الإنجاز" % (n,))


def _export(out, cert_rows):
    folder = CONFIG.get("export_folder") or u""
    if not folder:
        info(u"مفيش مجلد تصدير — الجدول جوه ريفيت بس.")
        return
    if CONFIG.get("export_csv", True):
        p = os.path.join(folder, u"STRUCTRA_certificate.csv")
        data = [[i, r["item"], r["unit"], round(r["contract_qty"], 2), round(r["previous"], 2),
                 round(r["this_month"], 2), round(r["total"], 2),
                 None if r["pct"] is None else round(r["pct"], 2),
                 round(r["executed_value"], 2), r["status"]]
                for i, r in enumerate(cert_rows or [], start=1)]
        done = sheet_out.export_csv(p, [u"#", u"item", u"unit", u"contract", u"previous",
                                        u"this_month", u"total", u"pct", u"value", u"status"],
                                    data)
        info(u"CSV: %s" % (done or u"فشل",))
    if CONFIG.get("export_pdf", False):
        sh = out.get("sheet")
        if sh is not None:
            good, msg = sheet_out.export_pdf(doc, folder, [element_id_int(sh.Id)],
                                             u"STRUCTRA_certificate")
            (ok if good else warn)(u"PDF: %s" % (msg,))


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
