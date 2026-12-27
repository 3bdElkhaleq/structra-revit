# -*- coding: utf-8 -*-
"""بند ٣ — التشطيبات والبلاط: مساحات من الغرف نفسها.

المساحة من الغرفة (Room.Area)، والمحيط من الغرفة. ارتفاع الحائط مدخل من الفورم
(أو من بارامتر الغرفة لو موجود) — مفيش ارتفاع مخترع.
البلاط والدهان والمحارة بيتحسبوا من المساحة والمحيط، وبيتكتبوا في بارامترات
STRUCTRA المشتركة، وجدول واحد اسمه «STRUCTRA التشطيبات».
"""
from structra.units import MM_PER_FT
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
FT_TO_M = 0.3048

CONFIG = {
    "room_height_mm": None,      # فاضي = من بارامتر الغرفة
    "floor_finish": u"",         # نص حر: بلاط / بورسلين / ...
    "wall_finish": u"",
    "ceiling_finish": u"",
    "wall_tile_pct": 0.0,        # نسبة من مساحة الحوائط تبقى بلاط (0 = مفيش)
    "schedule_name": u"STRUCTRA التشطيبات",
    "write_params": True,
}

HEIGHT_NAMES = [u"Unbounded Height", u"Height", u"ارتفاع الغرفة", u"الارتفاع"]


def rooms():
    out = []
    try:
        for r in FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_Rooms).WhereElementIsNotElementType().ToElements():
            out.append(r)
    except Exception:
        pass
    return out


def room_area_m2(r):
    try:
        return float(r.Area) * FT2_TO_M2
    except Exception:
        pass
    v = None
    p = get_param(r, [u"Area", u"المساحة"])
    if p is not None:
        try:
            v = float(p.AsDouble())
        except Exception:
            v = None
    return None if v is None else v * FT2_TO_M2


def room_perimeter_m(r):
    p = get_param(r, [u"Perimeter", u"المحيط"])
    if p is None:
        return None
    try:
        return float(p.AsDouble()) * FT_TO_M
    except Exception:
        return None


def room_height_mm(r):
    if CONFIG.get("room_height_mm") is not None:
        return float(CONFIG["room_height_mm"])
    p = get_param(r, HEIGHT_NAMES)
    if p is None:
        return None
    try:
        return float(p.AsDouble()) * MM_PER_FT
    except Exception:
        return None


def schedule(name):
    """جدول الغرف (واحد بالاسم، مفيش تكرار)."""
    try:
        for v in FilteredElementCollector(doc).OfClass(ViewSchedule).ToElements():
            try:
                if not v.IsTitle and (v.Name or u"").strip().lower() == name.strip().lower():
                    return v
            except Exception:
                pass
    except Exception:
        pass
    try:
        cat = Category.GetCategory(doc, BuiltInCategory.OST_Rooms)
        if cat is None:
            return None
        s = ViewSchedule.CreateSchedule(doc, cat.Id)
        s.Name = name
        return s
    except Exception as ex:
        warn(u"مش قادر أعمل جدول التشطيبات: %s" % (_s(ex),))
        return None


def add_fields(sched, wanted):
    d = sched.Definition
    have = set()
    for i in range(d.GetFieldCount()):
        try:
            have.add((d.GetField(i).GetName() or u"").strip().lower())
        except Exception:
            pass
    added, missing = [], []
    pool = {}
    try:
        for sf in d.GetSchedulableFields():
            pool[(sf.GetName(doc) or u"").strip().lower()] = sf
    except Exception:
        pass
    for nm in wanted:
        key = nm.strip().lower()
        if key in have:
            added.append(nm)
            continue
        sf = pool.get(key)
        if sf is None:
            missing.append(nm)
            continue
        try:
            d.AddField(sf)
            added.append(nm)
        except Exception:
            missing.append(nm)
    return added, missing


def main():
    LOG.append(u"STRUCTRA — التشطيبات والبلاط (من الغرف)")
    LOG.append(u"=" * 60)
    rs = rooms()
    if not rs:
        err(u"مفيش غرف في المشروع. اعمل Rooms الأول (Architecture > Room).")
        return u"\n".join(LOG)

    from structra import params as sp
    param_missing = []
    rows, missing, totals = [], [], {"area": 0.0, "plaster": 0.0, "tile_floor": 0.0, "tile_wall": 0.0}
    tr = Transaction(doc, u"STRUCTRA finishes")
    tr.Start()
    try:
        for r in rs:
            name = u"%s %s" % (get_txt(r, [u"Number", u"رقم الغرفة"]) or u"", r.Name or u"")
            a = room_area_m2(r)
            per = room_perimeter_m(r)
            h = room_height_mm(r)
            if a is None:
                missing.append(u"%s: مساحة الغرفة مش مقروءة" % (name.strip(),))
                a = 0.0
            plaster = None
            if per is not None and h is not None:
                plaster = per * (h / 1000.0)
            elif per is None:
                missing.append(u"%s: محيط الغرفة مش مقروء" % (name.strip(),))
            else:
                missing.append(u"%s: ارتفاع الحائط مش محدد (املأه في الفورم)" % (name.strip(),))
            tile_wall = (plaster * float(CONFIG.get("wall_tile_pct") or 0.0) / 100.0) if plaster else 0.0
            vals = {
                u"STRUCTRA_Area_m2": round(a, 3),
                u"STRUCTRA_Tile_Floor_m2": round(a, 3),
                u"STRUCTRA_Tile_Wall_m2": round(tile_wall, 3),
                u"STRUCTRA_Plaster_m2": None if plaster is None else round(plaster, 3),
                u"STRUCTRA_Paint_m2": None if plaster is None else round(plaster, 3),
                u"STRUCTRA_Finish_Floor": CONFIG.get("floor_finish") or u"",
                u"STRUCTRA_Finish_Wall": CONFIG.get("wall_finish") or u"",
                u"STRUCTRA_Finish_Ceiling": CONFIG.get("ceiling_finish") or u"",
                u"STRUCTRA_Element_Type": u"Room",
            }
            vals = dict((k, v) for k, v in vals.items() if v is not None and v != u"")
            if CONFIG.get("write_params", True):
                _done, miss = sp.write(r, vals)
                for m in miss:
                    if m not in param_missing:
                        param_missing.append(m)
            totals["area"] += a
            totals["tile_floor"] += a
            totals["tile_wall"] += tile_wall
            if plaster:
                totals["plaster"] += plaster
            rows.append([name.strip() or u"—", u"%.1f" % a,
                         u"—" if plaster is None else u"%.1f" % plaster,
                         u"%.1f" % a, u"%.1f" % tile_wall,
                         CONFIG.get("floor_finish") or u"—"])

        sched = schedule(CONFIG.get("schedule_name") or u"STRUCTRA التشطيبات")
        if sched is not None:
            added, miss = add_fields(sched, [u"Number", u"Name", u"Area",
                                             u"STRUCTRA_Area_m2", u"STRUCTRA_Tile_Floor_m2",
                                             u"STRUCTRA_Plaster_m2", u"STRUCTRA_Paint_m2"])
            info(u"جدول التشطيبات: %d حقل (%s)" % (len(added), u"، ".join(added)))
            if miss:
                warn(u"حقول مش موجودة في ريفيت واتخطت: %s" % (u"، ".join(miss),))
        tr.Commit()
    except Exception:
        if tr.HasStarted():
            tr.RollBack()
        raise

    LOG.append(u"")
    LOG.append(table(rows, [u"الغرفة", u"المساحة (م²)", u"المحارة (م²)", u"بلاط أرضية (م²)",
                            u"بلاط حوائط (م²)", u"تشطيب الأرضية"]))
    LOG.append(u"")
    ok(u"الإجمالي: مساحة %.1f م² · محارة %.1f م² · بلاط أرضية %.1f م² · بلاط حوائط %.1f م²"
       % (totals["area"], totals["plaster"], totals["tile_floor"], totals["tile_wall"]))
    if param_missing:
        warn(u"بارامترات STRUCTRA مش مربوطة بالفئة: %s" % (u"، ".join(param_missing),))
        info(u"شغّل زرار «بارامترات STRUCTRA» مرة واحدة، وبعدها القيم هتتكتب.")
    if missing:
        warn(u"ناقص (%d):" % (len(missing),))
        for m in missing[:15]:
            LOG.append(u"- " + m)
    info(u"القيم دي اتكتبت على الغرف في بارامترات STRUCTRA، والجدول بيتحدث لوحده.")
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
