# -*- coding: utf-8 -*-
"""بند ١١ — الزمن والتكلفة على العناصر (4D/5D).

كل عنصر: تاريخ بداية، تاريخ نهاية، الحالة، التكلفة. التواريخ بتتقرا من
STRUCTRA_StartDate / STRUCTRA_FinishDate بصيغة YYYY-MM-DD، والتكلفة من
STRUCTRA_Cost. أي عنصر ناقص بياناته بيتكتب في التقرير — مفيش تاريخ مخترع.
الحالة بتتحسب بالنسبة لتاريخ مرجعي (as_of) بتحدده انت.
"""
from structra.revit_compat import element_id_int
import datetime
import os

from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List

from structra.elements import _common
from structra.elements._common import _s, err, warn, info, ok, table
from structra import sheet_out

doc = None
uidoc = None
LOG = []

CONFIG = {
    "as_of": u"",            # YYYY-MM-DD — فاضي = الحالة مش هتتحسب
    "sheet_number": u"DT-02",
    "export_folder": u"",
    "export_csv": True,
    "write_status": True,
}

CATEGORIES = [u"OST_StructuralFoundation", u"OST_StructuralColumns", u"OST_StructuralFraming",
              u"OST_Floors", u"OST_Walls", u"OST_Stairs"]


def parse_date(txt):
    t = (u"%s" % (txt or u"")).strip()
    if not t:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.datetime.strptime(t, fmt).date()
        except Exception:
            continue
    return None


def collect():
    out = []
    for name in CATEGORIES:
        try:
            bic = getattr(BuiltInCategory, name)
        except Exception:
            continue
        try:
            els = FilteredElementCollector(doc).OfCategory(bic).WhereElementIsNotElementType().ToElements()
        except Exception:
            continue
        for el in els:
            out.append(el)
    return out


def main():
    LOG.append(u"STRUCTRA — الزمن والتكلفة (4D/5D)")
    LOG.append(u"=" * 60)
    els = collect()
    if not els:
        err(u"مفيش عناصر إنشائية — مفيش بيانات زمن ولا تكلفة.")
        return u"\n".join(LOG)

    as_of = parse_date(CONFIG.get("as_of"))
    if CONFIG.get("as_of") and as_of is None:
        warn(u"تاريخ المرجع مش مفهوم: %s — الحالة مش هتتحسب." % (CONFIG.get("as_of"),))

    from structra import params as sp
    rows, missing, by_status, by_level = [], [], {}, {}
    total_cost = 0.0
    cost_known = 0
    tr = Transaction(doc, u"STRUCTRA time cost")
    tr.Start()
    try:
        for el in els:
            start = parse_date(sheet_out.get_txt(el, [u"STRUCTRA_StartDate"], u""))
            finish = parse_date(sheet_out.get_txt(el, [u"STRUCTRA_FinishDate"], u""))
            cost = sheet_out.get_num(el, [u"STRUCTRA_Cost"], None)
            mark = sheet_out.get_txt(el, [u"Mark", u"العلامة", u"STRUCTRA_Mark"], u"").strip()
            label = mark or u"%s" % (element_id_int(el.Id),)
            status = u""
            dur = None
            if start and finish:
                dur = (finish - start).days
            else:
                missing.append(u"%s: تاريخ البداية/النهاية ناقص" % (label,))
            if as_of and start and finish:
                if as_of < start:
                    status = u"لم يبدأ"
                elif as_of > finish:
                    status = u"منتهي"
                else:
                    status = u"جاري"
            if cost is None:
                missing.append(u"%s: التكلفة مش مكتوبة" % (label,))
            else:
                total_cost += cost
                cost_known += 1
            by_status[status or u"غير محدد"] = by_status.get(status or u"غير محدد", 0) + 1
            lv = u""
            try:
                lv = (doc.GetElement(el.LevelId).Name or u"") if el.LevelId is not None else u""
            except Exception:
                lv = u""
            if lv:
                by_level[lv] = by_level.get(lv, 0.0) + (cost or 0.0)
            if status and CONFIG.get("write_status", True):
                sp.write(el, {u"STRUCTRA_Status": status})
            rows.append([label, start.isoformat() if start else u"—",
                         finish.isoformat() if finish else u"—",
                         u"—" if dur is None else u"%d" % (dur,),
                         status or u"—",
                         u"—" if cost is None else u"%.0f" % (cost,)])

        tr2_rows = [[k, v] for k, v in sorted(by_status.items())]
        out = sheet_out.write_table(
            doc, u"STRUCTRA — الزمن والتكلفة", u"الزمن والتكلفة", rows[:80],
            [u"العنصر", u"البداية", u"النهاية", u"المدة (يوم)", u"الحالة", u"التكلفة"],
            [40, 30, 30, 26, 26, 34],
            sheet_number=CONFIG.get("sheet_number"), sheet_name=u"الزمن والتكلفة",
            notes=[u"عناصر: %d · عناصر بتكلفة: %d · إجمالي التكلفة: %.0f"
                   % (len(rows), cost_known, total_cost),
                   u"تاريخ المرجع: %s" % (CONFIG.get("as_of") or u"—",)])
        tr.Commit()
    except Exception:
        if tr.HasStarted():
            tr.RollBack()
        raise

    LOG.append(u"")
    LOG.append(table(rows[:60], [u"العنصر", u"البداية", u"النهاية", u"المدة", u"الحالة", u"التكلفة"]))
    LOG.append(u"")
    ok(u"إجمالي التكلفة: %.0f على %d عنصر" % (total_cost, cost_known))
    for k in sorted(by_status.keys()):
        LOG.append(u"- %s: %d عنصر" % (k, by_status[k]))
    for k in sorted(by_level.keys()):
        LOG.append(u"- %s: %.0f" % (k, by_level[k]))
    if missing:
        warn(u"ناقص (%d):" % (len(missing),))
        for m in missing[:12]:
            LOG.append(u"- " + m)

    folder = CONFIG.get("export_folder") or u""
    if folder and CONFIG.get("export_csv", True):
        p = sheet_out.export_csv(os.path.join(folder, u"STRUCTRA_time_cost.csv"),
                                 [u"Element", u"Start", u"Finish", u"Days", u"Status", u"Cost"], rows)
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
