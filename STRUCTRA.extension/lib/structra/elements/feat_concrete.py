# -*- coding: utf-8 -*-
"""الخرسانة: حجم العناصر → عدد عربيات الخلطة وأمر توريد. كل المعاملات من المستخدم."""
from structra.elements._common import ok, info, warn, table
from structra import concrete_trips, takeoff
from structra.revit_compat import element_id_int


def _targets(doc, uidoc):
    from structra import bridge
    sel = bridge.selection(uidoc)
    if sel:
        return sel
    from Autodesk.Revit.DB import FilteredElementCollector, BuiltInCategory
    out = []
    for name in ("OST_Walls", "OST_Floors", "OST_StructuralColumns", "OST_StructuralFraming",
                 "OST_StructuralFoundation"):
        try:
            out.extend(list(FilteredElementCollector(doc).OfCategory(getattr(BuiltInCategory, name))
                            .WhereElementIsNotElementType().ToElements()))
        except Exception:
            continue
    return out


def _vol_m3(el):
    try:
        p = el.LookupParameter("Volume")
        if p is not None and p.HasValue:
            return p.AsDouble() * 0.028316846592
    except Exception:
        pass
    try:
        return float(takeoff.geometry(el).get("vol_m3") or 0.0)
    except Exception:
        return 0.0


def run(doc, uidoc, ov):
    ov = ov or {}
    els = _targets(doc, uidoc)
    lines = [u"# الخرسانة — أمر التوريد", u""]
    rows = []
    missing = 0
    for el in els:
        v = _vol_m3(el)
        if not v:
            missing += 1
            continue
        name = u""
        for pn in (u"STRUCTRA_Mark", u"Mark"):
            try:
                p = el.LookupParameter(pn)
                if p is not None and p.HasValue and p.AsString():
                    name = p.AsString()
                    break
            except Exception:
                continue
        if not name:
            try:
                name = u"%s #%d" % (el.Category.Name, element_id_int(el.Id))
            except Exception:
                name = u"عنصر"
        rows.append({"element": name, "volume_m3": v})
    if not rows:
        lines.append(u"مفيش عناصر ليها حجم — اختار عناصر فيها Volume أو راجع الموديل.")
        warn(u"الخرسانة: مفيش أحجام")
        return u"\n".join(lines)
    try:
        cap = float(ov.get("truck_capacity") or 0)
    except Exception:
        cap = 0.0
    if cap <= 0:
        lines.append(u"سعة عربية الخلطة مش مدخلة (أو صفر) — مش هحسب عدد الرحلات. "
                     u"المعامل ده لازم ييجي منك، مش مني.")
        warn(u"الخرسانة: سعة العربية ناقصة")
        return u"\n".join(lines)
    waste = float(ov.get("waste_pct") or 0)
    start = ov.get("start_hour")
    gap = ov.get("minutes_between")
    sheet = concrete_trips.order_sheet(rows, cap, waste, mix_label=ov.get("mix") or u"",
                                       project=ov.get("project") or u"")
    lines.append(u"العناصر: %d   |   عناصر من غير حجم: %d" % (len(rows), missing))
    lines.append(u"الحجم الصافي: %.2f م³   |   الهالك %.1f%%   |   حجم الأمر: %.2f م³"
                 % (sheet["net_volume_m3"], sheet["waste_pct"], sheet["order_volume_m3"]))
    lines.append(u"سعة العربية: %.2f م³   |   عدد الرحلات: **%d**" % (cap, sheet["trips"]))
    lines.append(u"")
    if start is not None and gap is not None:
        try:
            sched = concrete_trips.trip_schedule(sheet["net_volume_m3"], cap, waste,
                                                 float(start), float(gap))
            lines.append(u"| رحلة | الحجم م³ | الوقت |")
            lines.append(u"|---|---|---|")
            for r in sched:
                lines.append(u"| %d | %.2f | %s |" % (r["trip"], r["load_m3"], r.get("time", u"—")))
            lines.append(u"")
        except Exception as ex:
            lines.append(u"جدول الرحلات ماتعملش: %s" % (ex,))
    lines.append(u"## تفصيل العناصر")
    lines.append(u"| العنصر | الحجم م³ |")
    lines.append(u"|---|---|")
    for r in sheet["lines"][:60]:
        lines.append(u"| %s | %.2f |" % (r["element"], r["volume_m3"]))
    ok(u"الخرسانة: %d رحلة" % (sheet["trips"],))
    return u"\n".join(lines)
