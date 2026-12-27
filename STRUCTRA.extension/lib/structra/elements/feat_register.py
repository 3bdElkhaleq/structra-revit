# -*- coding: utf-8 -*-
"""سجل الرسومات + أسماء تصدير PDF/DWG + تصدير فعلي للمجلد اللي المستخدم يختاره."""
import os

from structra.elements._common import ok, info, warn, err
from structra.elements import feat_model_check
from structra import drawing_register


def _flag(value):
    """تحويل صريح لمفتاح منطقي: النص "False"/"0"/"" = لأ، مش True."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "y", u"نعم", u"أيوة", u"ايوه")
    return False


def _sheets(doc):
    from Autodesk.Revit.DB import FilteredElementCollector, ViewSheet
    out = []
    for s in FilteredElementCollector(doc).OfClass(ViewSheet).ToElements():
        try:
            if s.IsPlaceholder:
                continue
        except Exception:
            pass
        out.append({"number": s.SheetNumber, "name": s.Name,
                    "revision": u"", "scale": u"", "_el": s})
    return out


def run(doc, uidoc, ov):
    ov = ov or {}
    sheets = _sheets(doc)
    lines = [u"# سجل الرسومات", u""]
    if not sheets:
        lines.append(u"مفيش لوحات في الموديل — اعمل لوحة الأول.")
        return u"\n".join(lines)
    rows = drawing_register.build_register(sheets)
    lines.append(u"عدد اللوحات: %d" % (len(rows),))
    lines.append(u"")
    lines.append(u"| # | رقم اللوحة | الاسم | ملف PDF | ملف DWG |")
    lines.append(u"|---|---|---|---|---|")
    for i, r in enumerate(rows, 1):
        lines.append(u"| %d | %s | %s | %s | %s |" % (i, r.get("number"), r.get("name"),
                                                      r.get("pdf_name"), r.get("dwg_name")))
    plan = drawing_register.export_plan(rows)
    folder = (ov.get("folder") or u"").strip()
    do_export = bool(ov.get("export"))
    if not do_export:
        lines.append(u"")
        lines.append(u"التصدير مطلوب ولا لأ: **لأ** — دي الأسماء بس. لو عايز يصدّر، فعّل «تصدير» وحدد المجلد.")
        return u"\n".join(lines)
    #  بوابة الإصدار قبل أي تصدير: قاعدة خطأ مفتوحة = التصدير يتوقف (إلا بتجاوز مسجّل)
    g = feat_model_check.export_gate(doc, u"سجل الرسومات", _flag(ov.get("override")))
    if g["blocked"]:
        lines.append(u"")
        lines.append(g["message"])
        lines.extend(g["summary"])
        err(u"سجل الرسومات: البوابة وقفت التصدير")
        return u"\n".join(lines)
    if g["message"]:
        lines.append(u"")
        lines.append(g["message"])
    if not folder:
        lines.append(u"")
        lines.append(u"مفيش مجلد محدد — التصدير ماتعملش. حدد مجلد في الفورم.")
        warn(u"سجل الرسومات: مفيش مجلد تصدير")
        return u"\n".join(lines)
    try:
        os.makedirs(folder, exist_ok=True)
    except Exception as ex:
        lines.append(u"مش قادر أعمل المجلد: %s" % (ex,))
        return u"\n".join(lines)
    from Autodesk.Revit.DB import PDFExportOptions, DWGExportOptions
    done, failed, dwg_done = [], [], 0
    try:
        pdf = PDFExportOptions()
        try:
            pdf.Combine = False  # ملف PDF لكل لوحة، زي تصدير اللوحات
        except Exception as ex:
            warn(u"سجل الرسومات: Combine مش متاح (%s) — التصدير هيكمل بإعداد ريفيت" % (ex,))
        names = [r.get("pdf_name") for r in rows]
        ids = []
        from System.Collections.Generic import List as _List
        from Autodesk.Revit.DB import ElementId
        for r in rows:
            try:
                ids.append(r["_el"].Id)
            except Exception as ex:
                #  لوحة مش قادر أوصل لعنصرها: تتسجل، ومش بتتحسب كمصدَّرة
                failed.append(u"PDF %s: %s" % (r.get("number") or r.get("pdf_name") or u"؟", ex))
        if ids:
            doc.Export(folder, _List[ElementId](ids), pdf)
            done.extend(names[:len(ids)])
    except Exception as ex:
        failed.append(u"PDF: %s" % (ex,))
    try:
        dwg = DWGExportOptions()
        ids = []
        from System.Collections.Generic import List as _List
        from Autodesk.Revit.DB import ElementId
        for r in rows:
            try:
                ids.append(r["_el"].Id)
            except Exception as ex:
                failed.append(u"DWG %s: %s" % (r.get("number") or r.get("dwg_name") or u"؟", ex))
        if ids:
            doc.Export(folder, u"", _List[ElementId](ids), dwg)
            dwg_done = len(ids)
    except Exception as ex:
        failed.append(u"DWG: %s" % (ex,))
    lines.append(u"")
    lines.append(u"المجلد: %s" % (folder,))
    if done:
        lines.append(u"اتصدّر: %d لوحة (PDF)." % (len(done),))
    if dwg_done:
        lines.append(u"اتصدّر: %d لوحة (DWG)." % (dwg_done,))
    if failed:
        lines.append(u"## اللي ماقدرتش أصدّره")
        for f in failed:
            lines.append(u"- %s" % (f,))
    lines.append(u"")
    lines.append(u"ملاحظة: أسماء الملفات جوه السجل جاهزة، لكن ريفيت بيسمّي ملفات التصدير برقم اللوحة — راجع المجلد.")
    ok(u"سجل الرسومات: %d لوحة" % (len(rows),))
    return u"\n".join(lines)
