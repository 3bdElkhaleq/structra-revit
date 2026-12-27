# -*- coding: utf-8 -*-
"""بند ١٢ — BCF 2.1: تصدير الموضوعات واستيرادها.

تصدير: موضوع لكل عنصر مختار (أو لكل عنصر عليه STRUCTRA_BCF_Guid) مع GUID
التصدير بتاع ريفيت، وملف .bcf جاهز يفتح في Solibri / Navisworks / BIMcollab.
استيراد: بيقرا الموضوعات ويعرضها ويكتبها على العناصر المطابقة.
"""
from structra.revit_compat import element_id_int
import os
import uuid

from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List

from structra.elements import _common
from structra.elements._common import _s, err, warn, info, ok, table
from structra import bcfcore, sheet_out

doc = None
uidoc = None
LOG = []

CONFIG = {
    "mode": u"export",         # export / import
    "file_path": u"",          # مسار ملف .bcf
    "title": u"",              # عنوان الموضوع (فاضي = من العنصر)
    "description": u"",
    "status": u"Open",
    "assigned_to": u"",
    "author": u"STRUCTRA",
    "priority": u"",
    "only_selected": True,
    "sheet_number": u"DT-03",
}


def _ifc_guid(el):
    try:
        g = ExportUtils.GetExportId(doc, el.Id)
        try:
            return g.ToString()
        except Exception:
            return u"%s" % (g,)
    except Exception:
        return u""


def _label(el):
    t = sheet_out.get_txt(el, [u"Mark", u"العلامة", u"Type Mark"], u"").strip()
    nm = u""
    try:
        nm = el.Name or u""
    except Exception:
        pass
    return u"%s %s" % (t, nm) if t else (nm or u"Element %s" % (element_id_int(el.Id),))


def selected():
    out = []
    try:
        for eid in uidoc.Selection.GetElementIds():
            e = doc.GetElement(eid)
            if e is not None:
                out.append(e)
    except Exception:
        pass
    return out


def export():
    els = selected() if CONFIG.get("only_selected", True) else []
    if not els:
        try:
            els = [e for e in FilteredElementCollector(doc).WhereElementIsNotElementType().ToElements()
                   if (sheet_out.get_txt(e, [u"STRUCTRA_BCF_Guid"], u"") or u"").strip()]
        except Exception:
            els = []
    if not els:
        err(u"مفيش عناصر محددة — اختار العناصر اللي عليها ملاحظات وشغّل تاني.")
        return u"\n".join(LOG)

    from structra import params as sp
    topics, rows, no_guid = [], [], 0
    tr = Transaction(doc, u"STRUCTRA BCF export")
    tr.Start()
    try:
        for el in els:
            g = _ifc_guid(el)
            if not g:
                no_guid += 1
            tg = str(uuid.uuid4())
            vg = str(uuid.uuid4())
            title = (CONFIG.get("title") or u"").strip() or _label(el)
            topics.append({
                "guid": tg, "title": title, "status": CONFIG.get("status") or u"Open",
                "type": u"Issue", "priority": CONFIG.get("priority") or u"",
                "author": CONFIG.get("author") or u"STRUCTRA",
                "assigned_to": CONFIG.get("assigned_to") or u"",
                "description": CONFIG.get("description") or u"",
                "created": u"", "labels": [u"STRUCTRA"],
                "viewpoints": [{"guid": vg, "ifc_guids": [g] if g else []}],
            })
            sp.write(el, {u"STRUCTRA_BCF_Guid": tg})
            rows.append([_label(el), tg[:8], u"نعم" if g else u"لأ"])
        tr.Commit()
    except Exception:
        if tr.HasStarted():
            tr.RollBack()
        raise

    path = CONFIG.get("file_path") or u""
    if not path:
        folder = os.path.expanduser("~")
        path = os.path.join(folder, u"STRUCTRA_%s.bcf" % (uuid.uuid4().hex[:6],))
    elif not path.lower().endswith(".bcf"):
        path = path + u".bcf"
    written = bcfcore.export(path, topics, project_name=_project(), project_guid=_project_guid())
    ok(u"BCF اتصدّر: %s (%d موضوع)" % (written, len(topics)))
    if no_guid:
        warn(u"%d عنصر من غير GUID تصدير — الموضوع اتصدّر من غير عنصر مرتبط." % (no_guid,))
    LOG.append(u"")
    LOG.append(table(rows, [u"العنصر", u"الموضوع", u"GUID"]))
    return u"\n".join(LOG)


def _project():
    try:
        return doc.ProjectInformation.Name or u""
    except Exception:
        return u""


def _project_guid():
    try:
        return doc.ProjectInformation.UniqueId or u""
    except Exception:
        return u""


def do_import():
    path = CONFIG.get("file_path") or u""
    if not path:
        err(u"حدد مسار ملف .bcf الأول.")
        return u"\n".join(LOG)
    res = bcfcore.read(path)
    if res.get("error"):
        err(res["error"])
        return u"\n".join(LOG)
    topics = res["topics"]
    if not topics:
        warn(u"الملف مفيهوش موضوعات.")
        return u"\n".join(LOG)
    rows = []
    for t in topics:
        rows.append([t.get("title") or u"—", t.get("status") or u"—",
                     t.get("assigned_to") or u"—", t.get("priority") or u"—",
                     u"%d" % (len(t.get("comments") or []),)])
    tr = Transaction(doc, u"STRUCTRA BCF sheet")
    tr.Start()
    try:
        out = sheet_out.write_table(
            doc, u"STRUCTRA — موضوعات BCF", u"موضوعات BCF", rows,
            [u"الموضوع", u"الحالة", u"المسؤول", u"الأولوية", u"تعليقات"],
            [90, 26, 40, 26, 22],
            sheet_number=CONFIG.get("sheet_number"), sheet_name=u"موضوعات BCF",
            notes=[u"نسخة BCF: %s" % (res.get("version") or u"—",),
                   u"عدد الموضوعات: %d" % (len(rows),),
                   u"الملف: %s" % (os.path.basename(path),)])
        tr.Commit()
    except Exception:
        if tr.HasStarted():
            tr.RollBack()
        raise
    ok(u"اتقرأ %d موضوع من %s" % (len(topics), os.path.basename(path)))
    LOG.append(u"")
    LOG.append(table(rows, [u"الموضوع", u"الحالة", u"المسؤول", u"الأولوية", u"تعليقات"]))
    info(u"الموضوعات اتسجلت في جدول على الشيت — ربطها بعناصر تلقائي محتاج تطابق GUID التصدير.")
    return u"\n".join(LOG)


def main():
    LOG.append(u"STRUCTRA — BCF 2.1")
    LOG.append(u"=" * 60)
    mode = (CONFIG.get("mode") or u"export").strip().lower()
    if mode == u"import":
        return do_import()
    return export()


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
