# -*- coding: utf-8 -*-
"""فحص الموديل قبل الإصدار: بيقرا العناصر من الموديل ويفحصها بالمنطق الجاهز.

ومعاه بوابة الإصدار (gate.py): قواعد مرقمة من rules_catalogue.json،
والتصدير (سجل الرسومات والمستخلص المطبوع) بيتوقف لو فيه قاعدة خطأ، إلا بتجاوز مسجّل.
"""
import datetime
import io
import os

from structra.elements._common import (doc as _docmod, ok, info, warn, err, table)
from structra import model_check, gate, ld, logs, sessionlog
from structra.revit_compat import element_id_int

CATS = ("OST_Walls", "OST_Floors", "OST_StructuralColumns", "OST_StructuralFraming",
        "OST_StructuralFoundation", "OST_Stairs", "OST_Roofs")
# أنواع المناظر اللي لازم تتحط على لوحة قبل الإصدار (من غير القوالب والمناظر التابعة)
PLACED_VIEW_TYPES = ("FloorPlan", "CeilingPlan", "Elevation", "Section", "Detail", "DraftingView")
OVERRIDE_LOG_NAME = "gate_overrides.jsonl"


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


def _views(doc):
    """المناظر اللي بتتطبع: مين فيهم متحط على لوحة ومين لأ."""
    from Autodesk.Revit.DB import FilteredElementCollector, View, Viewport
    placed = set()
    for vp in FilteredElementCollector(doc).OfClass(Viewport).ToElements():
        try:
            placed.add(element_id_int(vp.ViewId))
        except Exception:
            continue
    out = []
    for v in FilteredElementCollector(doc).OfClass(View).ToElements():
        try:
            if v.IsTemplate or str(v.ViewType) not in PLACED_VIEW_TYPES:
                continue
            pid = element_id_int(v.GetPrimaryViewId())
            if pid not in (None, -1, 0):
                continue  # منظر تابع لمنظر تاني: مش بيتحط لوحده
            vid = element_id_int(v.Id)
            out.append({"id": vid, "name": v.Name, "on_sheet": vid in placed})
        except Exception:
            continue
    return out


def _revit_warnings(doc):
    """تحذيرات ريفيت نفسها على الموديل."""
    out = []
    for w in doc.GetWarnings():
        try:
            text = u"%s" % (w.GetDescriptionText(),)
        except Exception:
            text = u""
        eid = None
        try:
            failing = list(w.GetFailingElements())
            if failing:
                eid = element_id_int(failing[0])
        except Exception:
            pass
        out.append({"text": text[:200], "element_id": eid})
    return out


def _try(fn, doc):
    """الحاجة دي لو وقعت بتتسجل، وبتترجع None (يعني ما اتفحصتش، مش نجاح)."""
    try:
        return fn(doc)
    except Exception as ex:
        logs.swallowed("gate.%s" % (fn.__name__,), ex)
        return None


def _gate_report(doc, rows):
    """بيشغّل القواعد كلها على الموديل. لو وقع → بيرمي استثناء عشان التصدير يتوقف."""
    return gate.evaluate(elements=rows,
                         views=_try(_views, doc),
                         revit_warnings=_try(_revit_warnings, doc),
                         ld_unverified=list(ld.UNVERIFIED_ITEMS))


def _reports_dir():
    d = os.environ.get("STRUCTRA_REPORT_DIR") or os.path.join(
        os.path.expanduser("~"), "Documents", "STRUCTRA", "reports")
    if not os.path.isdir(d):
        os.makedirs(d)
    return d


def has_findings(rep):
    """فيه حاجة تستاهل تقرير؟ (أي قاعدة فيها مخالفات) — مفيش مخالفات = مفيش ملفات."""
    return any(r.get("count", 0) > 0 for r in (rep or {}).get("rules") or [])


def write_reports(rep, stamp=None):
    """بيكتب تقرير البوابة: CSV + صفحة HTML للطباعة. بيرجّع المسارين."""
    stamp = stamp or datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    d = _reports_dir()
    csv_path = os.path.join(d, u"بوابة_%s.csv" % (stamp,))
    html_path = os.path.join(d, u"بوابة_%s.html" % (stamp,))
    gate.write_csv(rep, csv_path)
    with io.open(html_path, "w", encoding="utf-8") as f:
        f.write(gate.render_html(rep, generated=u"اتولّد: %s" % (stamp,)))
    return csv_path, html_path


def export_gate(doc, context, override=False):
    """بتتنادى قبل أي تصدير. لو البوابة نفسها وقعت → التصدير بيتوقف (وده مش بيتجاوز بالتجاوز)."""
    blocked_generic = u"البوابة ماقدرتش تفحص الموديل، فالتصدير اتوقف. جرّب تاني، ولو اتكرر راجع سجل الأداة."
    try:
        rows = [_row(doc, e) for e in _collect(doc)]
        rep = _gate_report(doc, rows)
        dec = gate.decide(rep, override)
    except Exception as ex:
        logs.swallowed("gate.export", ex)
        return {"blocked": True, "override_used": False, "message": blocked_generic,
                "summary": [], "csv": None, "html": None}
    csv_path = html_path = None
    if has_findings(rep):
        try:
            csv_path, html_path = write_reports(rep)
        except Exception as ex:
            logs.swallowed("gate.reports", ex)
    message = dec["message_ar"]
    if dec["override_used"]:
        try:
            gate.log_override(os.path.join(sessionlog.log_dir(), OVERRIDE_LOG_NAME), context, rep)
        except Exception as ex:
            #  التجاوز لازم يتسجل، ولو التسجيل وقع التصدير بيتوقف
            logs.swallowed("gate.override_log", ex)
            return {"blocked": True, "override_used": False,
                    "message": u"ماقدرتش أسجّل التجاوز، فالتصدير اتوقف.",
                    "summary": gate.summary_lines_ar(rep), "csv": csv_path, "html": html_path}
    return {"blocked": dec["blocked"], "override_used": dec["override_used"],
            "message": message, "summary": gate.summary_lines_ar(rep),
            "csv": csv_path, "html": html_path}


def _save_lines(rep):
    if not has_findings(rep):
        return []          #  مفيش مخالفات: مفيش ملفات تقرير تتكتب
    try:
        csv_path, html_path = write_reports(rep)
        return [u"ملف التقرير (جدول): %s" % (csv_path,),
                u"ملف التقرير (للطباعة): %s" % (html_path,)]
    except Exception as ex:
        logs.swallowed("gate.reports", ex)
        return [u"تقرير البوابة ماتكتبش على الجهاز — شوف سجل الأداة."]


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
    if issues:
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
            lines.append(u"")
    rep = None
    try:
        rep = _gate_report(doc, rows)
    except Exception as ex:
        logs.swallowed("gate.run", ex)
    if rep is not None:
        lines.append(u"## بوابة الإصدار: القواعد المرقمة")
        lines.extend(gate.summary_lines_ar(rep))
        lines.append(u"")
        lines.extend(_save_lines(rep))
    else:
        lines.append(u"البوابة ماقدرتش تفحص القواعد دي دلوقتي — شوف سجل الأداة.")
    clean = (not issues) and (rep is None or (rep["errors"] == 0 and rep["warnings"] == 0))
    if clean:
        lines.append(u"")
        lines.append(u"مافيش أي مشكلة — الموديل نضيف للإصدار.")
        ok(u"فحص الموديل: نضيف")
        return u"\n".join(lines)
    info(u"فحص الموديل: %d خطأ / %d تحذير" % (s["errors"], s["warnings"]))
    return u"\n".join(lines)
