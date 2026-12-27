# -*- coding: utf-8 -*-
"""بند ٩ — المستندات والتقارير PDF: IR / اعتماد مواد / استفسار فني / تقرير يومي / أسبوعي.

كل مستند: رقم + تاريخ + موضوع + الموقع + العناصر المرتبطة + النص، بيتعمل في
Drafting View باسم ثابت وعلى شيت برقم المستند، ويتصدّر PDF لو المجلد متحدد.
التشغيل التاني على نفس الرقم بيحدّث المستند (مفيش نسخة تانية).
"""
from structra.revit_compat import element_id_int

from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List

from structra.elements import _common
from structra.elements._common import (_s, err, warn, info, ok, table, get_txt)
from structra import sheet_out

doc = None
uidoc = None
LOG = []

TYPES = {
    "ir": (u"طلب استلام أعمال", u"Request for Inspection", u"IR"),
    "material": (u"اعتماد مواد", u"Material Approval", u"MA"),
    "rfi": (u"استفسار فني", u"Request for Information", u"RFI"),
    "daily": (u"تقرير يومي", u"Daily Report", u"DR"),
    "weekly": (u"تقرير أسبوعي", u"Weekly Report", u"WR"),
}

CONFIG = {
    "type": u"ir",
    "number": u"",            # فاضي = يترقم تلقائي (IR-001)
    "date": u"",
    "subject": u"",
    "location": u"",
    "item": u"",
    "to": u"",
    "body": u"",
    "linked": u"",            # أرقام/علامات العناصر المرتبطة
    "export_folder": u"",
    "export_pdf": False,
}


def next_number(kind):
    """أول رقم فاضي للنوع ده (بيعتمد على المستندات الموجودة)."""
    prefix = TYPES[kind][2]
    used = set()
    try:
        for v in FilteredElementCollector(doc).OfClass(ViewDrafting).ToElements():
            nm = (v.Name or u"")
            if nm.startswith(u"STRUCTRA DOC %s-" % (prefix,)):
                used.add(nm.replace(u"STRUCTRA DOC ", u"").strip())
    except Exception:
        pass
    n = 1
    while (u"%s-%03d" % (prefix, n)) in used:
        n += 1
    return u"%s-%03d" % (prefix, n)


def project_name():
    try:
        pi = doc.ProjectInformation
        return (pi.Name or u"") if pi is not None else u""
    except Exception:
        return u""


def main():
    kind = (CONFIG.get("type") or u"ir").strip().lower()
    if kind not in TYPES:
        err(u"نوع المستند مش معروف: %s (المتاح: %s)" % (kind, u"، ".join(TYPES.keys())))
        return u"\n".join(LOG)
    ar, en, prefix = TYPES[kind]
    num = (CONFIG.get("number") or u"").strip() or next_number(kind)

    LOG.append(u"STRUCTRA — %s / %s" % (ar, en))
    LOG.append(u"=" * 60)

    body = (CONFIG.get("body") or u"").strip()
    if not body:
        warn(u"النص فاضي — المستند هيتطبع بالبيانات بس. اكتب النص في خانة «النص» عشان يبقى كامل.")

    head = [
        [u"المشروع", project_name() or u"—", u"رقم المستند", num],
        [u"التاريخ", CONFIG.get("date") or u"—", u"الجهة", CONFIG.get("to") or u"—"],
        [u"الموضوع", CONFIG.get("subject") or u"—", u"الموقع", CONFIG.get("location") or u"—"],
        [u"البند", CONFIG.get("item") or u"—", u"العناصر المرتبطة", CONFIG.get("linked") or u"—"],
    ]
    rows = [list(r) for r in head]
    if body:
        rows.append([u"النص", body, u"", u""])
    rows.append([u"توقيع المقاول", u"", u"توقيع الاستشاري", u""])

    tr = Transaction(doc, u"STRUCTRA document")
    tr.Start()
    try:
        out = sheet_out.write_table(
            doc, u"STRUCTRA DOC %s" % (num,), u"%s / %s" % (ar, en), rows,
            [u"البيان", u"القيمة", u"البيان", u"القيمة"],
            [30, 95, 30, 95], row_h=10.0,
            sheet_number=num, sheet_name=u"%s %s" % (prefix, CONFIG.get("subject") or ar),
            notes=[u"%s — %s" % (ar, en), u"STRUCTRA · %s" % (project_name() or u"",)])
        tr.Commit()
    except Exception:
        if tr.HasStarted():
            tr.RollBack()
        raise

    LOG.append(u"")
    LOG.append(table(rows, [u"البيان", u"القيمة", u"البيان", u"القيمة"]))
    LOG.append(u"")
    ok(u"المستند %s / %s اتعمل على شيت %s" % (ar, num, num))
    if out.get("view") is None:
        warn(u"المستند مش اترسم: %s" % (out.get("error") or u"مفيش Drafting View",))

    folder = CONFIG.get("export_folder") or u""
    if folder and CONFIG.get("export_pdf", False) and out.get("sheet") is not None:
        good, msg = sheet_out.export_pdf(doc, folder, [element_id_int(out["sheet"].Id)], num)
        (ok if good else warn)(u"PDF: %s" % (msg,))
    elif not folder:
        info(u"مفيش مجلد تصدير — المستند جوه ريفيت بس. حدّد مجلد لو عايز PDF.")
    info(u"رقم المستند اللي بعده: %s" % (next_number(kind),))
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
