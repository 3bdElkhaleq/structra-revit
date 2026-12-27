# -*- coding: utf-8 -*-
"""بند ٤ — جداول المساحات: غرف + مناطق، ولكل منسوب، جدول واحد لكل غرض.

بيقرا المساحات من الغرف/المناطق نفسها (مفيش مساحة مكتوبة بالإيد)، بيكتب
STRUCTRA_Area_m2 على العنصر، ويعمل جدولين بالاسم:
  «STRUCTRA المساحات - غرف»    (رقم، اسم، مساحة، منسوب)
  «STRUCTRA المساحات - مناسيب» (تجميع على المنسوب)
"""
from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List

from structra.elements import _common
from structra.elements._common import (_s, err, warn, info, ok, table, get_param, get_txt)

doc = None
uidoc = None
LOG = []

FT2_TO_M2 = 0.09290304

CONFIG = {
    "rooms_schedule": u"STRUCTRA المساحات - غرف",
    "levels_schedule": u"STRUCTRA المساحات - مناسيب",
    "include_areas": True,
    "write_params": True,
}


def _collect(bic):
    try:
        return list(FilteredElementCollector(doc).OfCategory(bic).WhereElementIsNotElementType().ToElements())
    except Exception:
        return []


def _area_m2(el):
    try:
        return float(el.Area) * FT2_TO_M2
    except Exception:
        p = get_param(el, [u"Area", u"المساحة"])
        if p is None:
            return None
        try:
            return float(p.AsDouble()) * FT2_TO_M2
        except Exception:
            return None


def _level_name(el):
    try:
        lv = doc.GetElement(el.LevelId)
        if lv is not None:
            return lv.Name or u""
    except Exception:
        pass
    p = get_param(el, [u"Level", u"المنسوب"])
    if p is not None:
        try:
            return p.AsValueString() or u""
        except Exception:
            return u""
    return u""


def _find_schedule(name):
    try:
        for v in FilteredElementCollector(doc).OfClass(ViewSchedule).ToElements():
            try:
                if not v.IsTitle and (v.Name or u"").strip().lower() == name.strip().lower():
                    return v
            except Exception:
                pass
    except Exception:
        pass
    return None


def _create_schedule(name, cat):
    from structra import naming as _nm
    try:
        s, created = _nm.ensure_schedule(doc, name, cat.Id)
    except Exception as ex:
        err(u"مش قادر أعمل الجدول «%s»: %s" % (name, _s(ex)))
        return None
    if s is None:
        err(u"مش قادر أعمل الجدول «%s»." % (name,))
        return None
    if created:
        ok(u"جدول جديد: «%s»" % (name,))
    else:
        info(u"الجدول «%s» موجود — هيتحدّث في نفس المكان." % (name,))
        _nm.clear_schedule(s)
    return s


def _fill(sched, wanted, group_by=None):
    d = sched.Definition
    have = {}
    for i in range(d.GetFieldCount()):
        try:
            f = d.GetField(i)
            have[(f.GetName() or u"").strip().lower()] = f
        except Exception:
            pass
    pool = {}
    try:
        for sf in d.GetSchedulableFields():
            pool[(sf.GetName(doc) or u"").strip().lower()] = sf
    except Exception:
        pass
    added, missing = [], []
    for nm in wanted:
        k = nm.strip().lower()
        if k in have:
            added.append(nm)
            continue
        sf = pool.get(k)
        if sf is None:
            missing.append(nm)
            continue
        try:
            d.AddField(sf)
            added.append(nm)
        except Exception:
            missing.append(nm)
    if group_by:
        f = have.get(group_by.strip().lower())
        if f is None:
            try:
                sf = pool.get(group_by.strip().lower())
                f = d.AddField(sf) if sf is not None else None
            except Exception:
                f = None
        if f is not None:
            try:
                d.AddSortGroupField(ScheduleSortGroupField(f.FieldId))
            except Exception:
                pass
    return added, missing


def main():
    LOG.append(u"STRUCTRA — جداول المساحات")
    LOG.append(u"=" * 60)

    rooms = _collect(BuiltInCategory.OST_Rooms)
    areas = _collect(BuiltInCategory.OST_Areas) if CONFIG.get("include_areas", True) else []
    if not rooms and not areas:
        err(u"مفيش غرف ولا مناطق في المشروع — مفيش مساحات تتحسب.")
        return u"\n".join(LOG)

    from structra import params as sp
    param_missing = []
    by_level = {}
    rows = []
    total = 0.0
    missing = []
    tr = Transaction(doc, u"STRUCTRA areas")
    tr.Start()
    try:
        for el in rooms + areas:
            a = _area_m2(el)
            lv = _level_name(el) or u"(بدون منسوب)"
            kind = u"غرفة" if el in rooms else u"منطقة"
            if a is None:
                missing.append(u"%s %s: مساحة مش مقروءة" % (kind, getattr(el, "Name", u"")))
                continue
            total += a
            by_level[lv] = by_level.get(lv, 0.0) + a
            if CONFIG.get("write_params", True):
                try:
                    _done, miss = sp.write(el, {u"STRUCTRA_Area_m2": round(a, 3),
                                                u"STRUCTRA_Element_Type": kind})
                    for m in miss:
                        if m not in param_missing:
                            param_missing.append(m)
                except Exception:
                    pass
            rows.append([kind, get_txt(el, [u"Number", u"رقم الغرفة"]) or u"—",
                         el.Name or u"—", lv, u"%.1f" % a])

        cat_rooms = Category.GetCategory(doc, BuiltInCategory.OST_Rooms)
        if cat_rooms is not None:
            s1 = _create_schedule(CONFIG.get("rooms_schedule"), cat_rooms)
            if s1 is not None:
                added, miss = _fill(s1, [u"Number", u"Name", u"Area", u"Level", u"STRUCTRA_Area_m2"],
                                    group_by=u"Level")
                info(u"حقول جدول الغرف: %s" % (u"، ".join(added) or u"—",))
                if miss:
                    warn(u"حقول مش موجودة: %s" % (u"، ".join(miss),))
            s2 = _create_schedule(CONFIG.get("levels_schedule"), cat_rooms)
            if s2 is not None:
                added2, miss2 = _fill(s2, [u"Level", u"Area", u"STRUCTRA_Area_m2"], group_by=u"Level")
                info(u"حقول جدول المناسيب: %s" % (u"، ".join(added2) or u"—",))
                if miss2:
                    warn(u"حقول مش موجودة: %s" % (u"، ".join(miss2),))
        tr.Commit()
    except Exception:
        if tr.HasStarted():
            tr.RollBack()
        raise

    LOG.append(u"")
    LOG.append(table(rows[:60], [u"النوع", u"الرقم", u"الاسم", u"المنسوب", u"المساحة (م²)"]))
    if len(rows) > 60:
        LOG.append(u"... و%d سطر كمان" % (len(rows) - 60,))
    LOG.append(u"")
    for lv in sorted(by_level.keys()):
        LOG.append(u"- %s: %.1f م²" % (lv, by_level[lv]))
    ok(u"الإجمالي: %.1f م² في %d عنصر" % (total, len(rows)))
    if param_missing:
        warn(u"بارامترات STRUCTRA مش مربوطة: %s" % (u"، ".join(param_missing),))
    if missing:
        warn(u"مساحات ناقصة: %d" % (len(missing),))
        for m in missing[:10]:
            LOG.append(u"- " + m)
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
