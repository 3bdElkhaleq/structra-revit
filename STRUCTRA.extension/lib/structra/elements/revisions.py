# -*- coding: utf-8 -*-
"""بند ٨ — المراجعات: تسجيل المراجعة على المشروع وعلى الشيتات + سجل مراجعات.

بيتعامل مع Revision الحقيقي في ريفيت (Revision.Create)، وبيكتب رقم المراجعة
على الشيتات في بارامتر STRUCTRA_Revision، وبيعمل سجل مراجعات على شيت.
لو خاصية في واجهة ريفيت مش متاحة في النسخة اللي عندك، بتتكتب في التقرير —
مفيش تخمين.
"""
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

CONFIG = {
    "revisions": [
        # {"number": u"0", "date": u"2026-12-26", "description": u"إصدار للتنفيذ",
        #  "by": u"DETA", "to": u"الجهة"},
    ],
    "sheets": u"",          # أرقام شيتات مفصولة بفاصلة — فاضي = كل الشيتات
    "create_revisions": True,
    "log_sheet": u"SD-REV",
}


def _all_revisions():
    try:
        return list(FilteredElementCollector(doc).OfClass(Revision).ToElements())
    except Exception:
        return []


def _rev_num(r):
    try:
        return u"%s" % (r.Number,)
    except Exception:
        return u""


def _rev_desc(r):
    try:
        return u"%s" % (r.Description or u"",)
    except Exception:
        return u""


def ensure_revision(spec, existing, gaps):
    """يرجع (revision, created?)."""
    num = u"%s" % (spec.get("number") or u"",)
    desc = u"%s" % (spec.get("description") or u"",)
    for r in existing:
        if (num and _rev_num(r) == num) or (desc and _rev_desc(r) == desc):
            return (r, False)
    if not CONFIG.get("create_revisions", True):
        return (None, False)
    try:
        r = Revision.Create(doc)
    except Exception as ex:
        gaps.append(u"Revision.Create مش متاحة: %s" % (_s(ex),))
        return (None, False)
    for attr, key in (("RevisionDate", "date"), ("Description", "description"),
                      ("IssuedBy", "by"), ("IssuedTo", "to"), ("Number", "number")):
        v = spec.get(key)
        if not v:
            continue
        try:
            setattr(r, attr, v)
        except Exception as ex:
            gaps.append(u"%s مش متاحة على Revision: %s" % (attr, _s(ex)))
    return (r, True)


def sheets():
    want = [x.strip() for x in (CONFIG.get("sheets") or u"").replace(u"،", u",").split(u",") if x.strip()]
    out = []
    try:
        for sh in FilteredElementCollector(doc).OfClass(ViewSheet).ToElements():
            try:
                if want and (sh.SheetNumber or u"").strip() not in want:
                    continue
                out.append(sh)
            except Exception:
                continue
    except Exception:
        pass
    return out


def main():
    LOG.append(u"STRUCTRA — المراجعات")
    LOG.append(u"=" * 60)
    specs = CONFIG.get("revisions") or []
    if not specs:
        info(u"مفيش مراجعات في الفورم — اكتب رقم المراجعة وتاريخها ووصفها وشغّل تاني.")
        return u"\n".join(LOG)

    from structra import params as sp
    existing = _all_revisions()
    gaps = []
    rows = []
    created = 0
    tr = Transaction(doc, u"STRUCTRA revisions")
    tr.Start()
    try:
        made = []
        for spec in specs:
            r, is_new = ensure_revision(spec, existing, gaps)
            if is_new:
                created += 1
                existing.append(r)
            if r is not None:
                made.append((r, spec))
            rows.append([spec.get("number") or u"—", spec.get("date") or u"—",
                         spec.get("description") or u"—", spec.get("by") or u"—",
                         u"جديدة" if is_new else u"موجودة"])

        # رقم المراجعة على الشيتات
        shs = sheets()
        stamped = 0
        for sh in shs:
            if not made:
                break
            num = made[-1][1].get("number") or u""
            try:
                done, miss = sp.write(sh, {u"STRUCTRA_Revision": num})
                if done:
                    stamped += 1
                elif miss:
                    gaps.append(u"بارامتر STRUCTRA_Revision مش مربوط بفئة الشيتات")
                    break
            except Exception:
                break
        if stamped:
            ok(u"اتكتب رقم المراجعة على %d شيت" % (stamped,))

        # سجل المراجعات على شيت
        log_rows = [[r[0], r[1], r[2], r[3], r[4]] for r in rows]
        out = sheet_out.write_table(
            doc, u"STRUCTRA — سجل المراجعات", u"سجل المراجعات", log_rows,
            [u"رقم المراجعة", u"التاريخ", u"الوصف", u"الجهة", u"الحالة"],
            [30, 30, 120, 40, 30],
            sheet_number=CONFIG.get("log_sheet"), sheet_name=u"سجل المراجعات",
            notes=[u"عدد المراجعات: %d" % (len(rows),)])
        tr.Commit()
    except Exception:
        if tr.HasStarted():
            tr.RollBack()
        raise

    LOG.append(u"")
    LOG.append(table(rows, [u"رقم المراجعة", u"التاريخ", u"الوصف", u"الجهة", u"الحالة"]))
    LOG.append(u"")
    ok(u"مراجعات جديدة: %d — موجودة قبل كده: %d" % (created, len(rows) - created))
    if gaps:
        warn(u"حاجات واجهة ريفيت مش متاحة في النسخة دي (%d):" % (len(gaps),))
        for g in gaps[:8]:
            LOG.append(u"- " + g)
    if out.get("view") is not None:
        ok(u"سجل المراجعات على شيت %s" % (CONFIG.get("log_sheet"),))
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
