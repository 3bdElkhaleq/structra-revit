# -*- coding: utf-8 -*-
"""فحص الموديل قبل الإصدار: بيقرا العناصر من الموديل ويفحصها بالمنطق الجاهز."""
from structra.elements._common import (doc as _docmod, ok, info, warn, err, table)
from structra import model_check
from structra.revit_compat import element_id_int

CATS = ("OST_Walls", "OST_Floors", "OST_StructuralColumns", "OST_StructuralFraming",
        "OST_StructuralFoundation", "OST_Stairs", "OST_Roofs")


def _collect(doc):
    from Autodesk.Revit.DB import FilteredElementCollector, BuiltInCategory
    cats = []
    for name in CATS:
        try:
            cats.append(getattr(BuiltInCategory, name))
        except Exception:
            continue
    out = []
    for c in cats:
        try:
            out.extend(list(FilteredElementCollector(doc).OfCategory(c).WhereElementIsNotElementType().ToElements()))
        except Exception:
            continue
    return out


def _row(doc, el):
    """عنصر → dict للمنطق: id/category/mark/level/volume_m3/params."""
    row = {"id": None, "category": u"?", "mark": u"", "level": u"",
           "volume_m3": None, "params": {}}
    try:
        row["id"] = element_id_int(el.Id)
    except Exception:
        pass
    try:
        row["category"] = el.Category.Name if el.Category else u"?"
    except Exception:
        pass
    for pname in (u"STRUCTRA_Mark", u"Mark"):
        try:
            p = el.LookupParameter(pname)
            if p is not None and p.HasValue:
                row["mark"] = p.AsString() or u""
                break
        except Exception:
            continue
    try:
        lv = el.LevelId
        lvi = element_id_int(lv)
        if lvi is not None and lvi not in (0, -1):
            row["level"] = doc.GetElement(lv).Name
    except Exception:
        pass
    try:
        v = el.LookupParameter("Volume")
        if v is not None and v.HasValue:
            row["volume_m3"] = v.AsDouble() * 0.028316846592   #  قدم³ → متر³
    except Exception:
        pass
    for pname in (u"STRUCTRA_Mark", u"STRUCTRA_Level", u"STRUCTRA_Section"):
        try:
            p = el.LookupParameter(pname)
            if p is not None:
                row["params"][pname] = p.AsString() if p.StorageType is not None else u""
        except Exception:
            continue
    return row


def run(doc, uidoc, ov):
    els = _collect(doc)
    lines = [u"# فحص الموديل قبل الإصدار", u""]
    if not els:
        lines.append(u"مفيش عناصر إنشائية في الموديل — مفيش حاجة تتفَحص.")
        return u"\n".join(lines)
    rows = [_row(doc, e) for e in els]
    issues = model_check.check_elements(rows)
    s = model_check.summarize(issues)
    lines.append(u"عناصر اتفَحصت: %d" % (len(rows),))
    lines.append(u"أخطاء: %d   |   تحذيرات: %d" % (s["errors"], s["warnings"]))
    lines.append(u"")
    if not issues:
        lines.append(u"مافيش أي مشكلة — الموديل نضيف للإصدار.")
        ok(u"فحص الموديل: نضيف")
        return u"\n".join(lines)
    errs = [i for i in issues if i["severity"] == "error"]
    wns = [i for i in issues if i["severity"] == "warning"]
    if errs:
        lines.append(u"## أخطاء لازم تتصلح قبل الإصدار (%d)" % (len(errs),))
        for i in errs[:60]:
            lines.append(u"- %s" % (i["text"],))
        if len(errs) > 60:
            lines.append(u"- … و%d كمان" % (len(errs) - 60,))
        lines.append(u"")
    if wns:
        lines.append(u"## تحذيرات (%d)" % (len(wns),))
        for i in wns[:40]:
            lines.append(u"- %s" % (i["text"],))
        if len(wns) > 40:
            lines.append(u"- … و%d كمان" % (len(wns) - 40,))
    info(u"فحص الموديل: %d خطأ / %d تحذير" % (s["errors"], s["warnings"]))
    return u"\n".join(lines)
