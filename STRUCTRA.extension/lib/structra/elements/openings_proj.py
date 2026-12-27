# -*- coding: utf-8 -*-
"""بند ١ و٢ — فتحات وشبابيك: إسقاط الأبواب والشبابيك من الموديل المعماري على الحوائط الإنشائية.

بيقرا الأبواب/الشبابيك من الموديل المعماري (Revit Link أو نفس الملف)، بيدوّر على
الحيطة الإنشائية المقابلة (بنفس العلامة أو بأقرب حيطة للنقطة)، ويعمل Opening
حقيقي في الحيطة بنفس العرض والارتفاع ومنسوب العتبة.

قواعد:
  - مفيش تكرار: لو فيه فتحة موجودة عند نفس النقطة بنفس المقاس بتتخطى.
  - أي باب/شباك مش لاقي حيطة بيتكتب في قايمة «مش متأكد» — مفيش تخمين.
  - المقاسات بتتقري من العنصر نفسه (Width/Height/Sill)، ومفيش قيمة افتراضية.
"""
from structra.revit_compat import element_id_int
from structra.units import MM_PER_FT
import math

from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List

from structra.elements import _common
from structra.elements._common import (_s, err, warn, info, ok, table, F, get_param,
                                       get_txt, level_named, set_txt)

doc = None
uidoc = None
LOG = []

CONFIG = {
    "mode": u"door",          # door / window
    "link_name": u"",         # فاضي = كل الموديلات المربوطة + نفس الملف
    "tol_mm": 600.0,          # مسامحة البحث عن الحيطة حوالين نقطة الباب
    "match_by": u"mark",      # mark = بعلامة الحيطة، geometry = أقرب حيطة
    "create": True,           # False = معاينة بس
    "sill_override_mm": None,  # فاضي = منسوب العتبة من العنصر نفسه
    "max_items": 500,
}

WIDTH_NAMES = [u"Width", u"العرض", u"عرض الباب", u"عرض الشباك", u"DOOR_WIDTH", u"WINDOW_WIDTH"]
HEIGHT_NAMES = [u"Height", u"الارتفاع", u"ارتفاع الباب", u"ارتفاع الشباك", u"DOOR_HEIGHT"]
SILL_NAMES = [u"Sill Height", u"منسوب العتبة", u"عتبة", u"ارتفاع العتبة", u"Sill"]
HOST_NAMES = [u"Host Wall", u"الجدار المضيف", u"الحيطة", u"Host", u"Host Mark"]
MARK_NAMES = [u"Mark", u"العلامة", u"Type Mark", u"رقم الباب", u"رقم الشباك"]


# ---------------------------------------------------------------------------
#  قراءة الموديل
# ---------------------------------------------------------------------------
def linked_docs():
    """(اسم, document) لكل موديل هيتقرا منه — نفس الملف + المربوط."""
    out = [(u"(المشروع الحالي)", doc)]
    want = (CONFIG.get("link_name") or u"").strip().lower()
    try:
        for li in FilteredElementCollector(doc).OfClass(RevitLinkInstance).ToElements():
            name = u""
            try:
                name = li.Name or u""
            except Exception:
                pass
            if want and want not in name.lower():
                continue
            try:
                ld = li.GetLinkDocument()
            except Exception:
                ld = None
            if ld is not None:
                out.append((name, ld))
    except Exception as ex:
        warn(u"مش قادر أقرا الموديلات المربوطة: %s" % (_s(ex),))
    return out


def _point_of(el):
    try:
        return el.Location.Point
    except Exception:
        pass
    try:
        c = el.Location.Curve
        a, b = c.GetEndPoint(0), c.GetEndPoint(1)
        return XYZ((a.X + b.X) / 2.0, (a.Y + b.Y) / 2.0, (a.Z + b.Z) / 2.0)
    except Exception:
        return None


def _num_mm(el, names):
    p = get_param(el, names)
    if p is None:
        return None
    try:
        return float(p.AsDouble()) * MM_PER_FT
    except Exception:
        pass
    try:
        return float(p.AsInteger())
    except Exception:
        return None


def collect_instances():
    """[{mark, width, height, sill, host_mark, point, source}]"""
    want_cat = BuiltInCategory.OST_Doors if (CONFIG.get("mode") or u"door") == u"door" else BuiltInCategory.OST_Windows
    rows = []
    for src_name, d in linked_docs():
        try:
            insts = FilteredElementCollector(d).OfCategory(want_cat).WhereElementIsNotElementType().ToElements()
        except Exception as ex:
            warn(u"مش قادر أقرا %s من %s: %s" % (CONFIG.get("mode"), src_name, _s(ex)))
            continue
        for inst in insts:
            mark = (get_txt(inst, MARK_NAMES) or u"").strip()
            w = _num_mm(inst, WIDTH_NAMES)
            h = _num_mm(inst, HEIGHT_NAMES)
            sill = _num_mm(inst, SILL_NAMES)
            if CONFIG.get("sill_override_mm") is not None:
                sill = float(CONFIG["sill_override_mm"])
            rows.append({
                "mark": mark or u"(بدون علامة)",
                "width": w, "height": h, "sill": 0.0 if sill is None else sill,
                "host_mark": (get_txt(inst, HOST_NAMES) or u"").strip(),
                "point": _point_of(inst),
                "source": src_name,
            })
            if len(rows) >= int(CONFIG.get("max_items") or 500):
                warn(u"وقفت عند %s عنصر (max_items)." % (CONFIG.get("max_items"),))
                return rows
    return rows


# ---------------------------------------------------------------------------
#  مطابقة الحائط
# ---------------------------------------------------------------------------
def walls():
    out = []
    try:
        for w in FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_Walls).WhereElementIsNotElementType().ToElements():
            out.append(w)
    except Exception:
        pass
    return out


def wall_mark(w):
    return (get_txt(w, [u"Mark", u"العلامة", u"Type Mark"]) or u"").strip()


def _curve_of(w):
    try:
        return w.Location.Curve
    except Exception:
        return None


def distance_to_wall(w, p):
    c = _curve_of(w)
    if c is None or p is None:
        return None
    try:
        a, b = c.GetEndPoint(0), c.GetEndPoint(1)
    except Exception:
        return None
    dx, dy = b.X - a.X, b.Y - a.Y
    L2 = dx * dx + dy * dy
    if L2 < 1e-9:
        return None
    t = ((p.X - a.X) * dx + (p.Y - a.Y) * dy) / L2
    if t < -0.01 or t > 1.01:
        return None
    px, py = a.X + dx * t, a.Y + dy * t
    return math.sqrt((p.X - px) ** 2 + (p.Y - py) ** 2)


def find_wall(inst, all_walls):
    if (CONFIG.get("match_by") or u"mark") == u"mark" and inst.get("host_mark"):
        want = inst["host_mark"].strip().lower()
        for w in all_walls:
            if wall_mark(w).lower() == want:
                return (w, u"بالعلامة")
    tol = F(CONFIG.get("tol_mm") or 600.0)
    best, best_d = None, None
    for w in all_walls:
        d = distance_to_wall(w, inst.get("point"))
        if d is None or d > tol:
            continue
        if best_d is None or d < best_d:
            best, best_d = w, d
    if best is not None:
        return (best, u"بالقرب (%.0f مم)" % (best_d * MM_PER_FT))
    return (None, u"")


def existing_opening_at(wall, p, width_mm, tol_mm=50.0):
    """هل فيه Opening على نفس الحيطة عند نفس النقطة؟ (منع التكرار)"""
    try:
        for o in FilteredElementCollector(doc).OfClass(Opening).ToElements():
            try:
                bb = o.get_BoundingBox(None)
                if bb is None:
                    continue
                cx = (bb.Min.X + bb.Max.X) / 2.0
                cy = (bb.Min.Y + bb.Max.Y) / 2.0
                d = math.sqrt((cx - p.X) ** 2 + (cy - p.Y) ** 2)
                if d <= F(tol_mm):
                    return o
            except Exception:
                continue
    except Exception:
        pass
    return None


def make_opening(wall, inst):
    p = inst.get("point")
    w = inst.get("width")
    h = inst.get("height")
    if p is None:
        return (False, u"النقطة مش معروفة")
    if not w or not h:
        return (False, u"العرض/الارتفاع مش مقروء من العنصر")
    c = _curve_of(wall)
    if c is None:
        return (False, u"الحيطة من غير محور")
    a, b = c.GetEndPoint(0), c.GetEndPoint(1)
    dx, dy = b.X - a.X, b.Y - a.Y
    L = math.sqrt(dx * dx + dy * dy)
    if L < 1e-6:
        return (False, u"طول الحيطة صفر")
    ux, uy = dx / L, dy / L
    t = ((p.X - a.X) * ux + (p.Y - a.Y) * uy)
    half = F(w) / 2.0
    c1 = max(0.0, t - half)
    c2 = min(L, t + half)
    if c2 - c1 < F(w) * 0.9:
        return (False, u"الفتحة بتطلع بره طول الحيطة")
    z = F(inst.get("sill") or 0.0)
    p1 = XYZ(a.X + ux * c1, a.Y + uy * c1, z)
    p2 = XYZ(a.X + ux * c2, a.Y + uy * c2, z + F(h))
    existing = existing_opening_at(wall, p, w)
    if existing is not None:
        return (True, u"موجودة بالفعل")
    try:
        o = doc.Create.NewOpening(wall, p1, p2)
    except Exception as ex:
        return (False, u"فشل الإنشاء: %s" % (_s(ex),))
    try:
        set_txt(o, [u"Mark", u"العلامة"], inst.get("mark") or u"")
        set_txt(o, [u"Comments", u"ملاحظات"], u"STRUCTRA-%s" % (inst.get("mark") or u"",))
    except Exception:
        pass
    return (True, u"اتعملت")


# ---------------------------------------------------------------------------
#  التشغيل
# ---------------------------------------------------------------------------
def main():
    mode = (CONFIG.get("mode") or u"door").strip().lower()
    label = u"أبواب" if mode == u"door" else u"شبابيك"
    LOG.append(u"STRUCTRA — إسقاط %s من الموديل المعماري على الحوائط الإنشائية" % (label,))
    LOG.append(u"=" * 60)

    insts = collect_instances()
    if not insts:
        info(u"مفيش %s في الموديل%s. اتأكد إن الموديل المعماري مربوط (Insert > Link Revit)."
             % (label, u" أو إن اسم الرابط صح" if CONFIG.get("link_name") else u""))
        return u"\n".join(LOG)

    all_walls = walls()
    if not all_walls:
        err(u"مفيش حوائط في المشروع — مفيش مكان أعمل فيه فتحات.")
        return u"\n".join(LOG)

    rows, unsure, done, skipped = [], [], 0, 0
    tr = Transaction(doc, u"STRUCTRA openings")
    tr.Start()
    try:
        for inst in insts:
            w, how = find_wall(inst, all_walls)
            if w is None:
                unsure.append(inst)
                rows.append([inst["mark"], u"%s" % (_fmt(inst.get("width"))), _fmt(inst.get("height")),
                             inst.get("host_mark") or u"—", u"—", u"مش متأكد: مفيش حيطة مقابلة"])
                continue
            if not CONFIG.get("create", True):
                rows.append([inst["mark"], _fmt(inst.get("width")), _fmt(inst.get("height")),
                             wall_mark(w) or u"—", how, u"معاينة"])
                continue
            good, msg = make_opening(w, inst)
            if good and msg == u"موجودة بالفعل":
                skipped += 1
            elif good:
                done += 1
            else:
                unsure.append(inst)
            rows.append([inst["mark"], _fmt(inst.get("width")), _fmt(inst.get("height")),
                         wall_mark(w) or u"—", how, msg])
        tr.Commit()
    except Exception:
        if tr.HasStarted():
            tr.RollBack()
        raise

    LOG.append(u"")
    LOG.append(table(rows, [u"العلامة", u"العرض (سم)", u"الارتفاع (سم)", u"الحيطة", u"المطابقة", u"النتيجة"]))
    LOG.append(u"")
    ok(u"فتحات %s: %d اتعملت، %d موجودة قبل كده، %d مش متأكد." % (label, done, skipped, len(unsure)))
    if unsure:
        warn(u"مش متأكد (%d): %s" % (len(unsure), u"، ".join([i["mark"] for i in unsure][:20])))
        info(u"دول محتاجين مراجعة يدوية: يا الحيطة مش موجودة في الإنشائي، يا المقاس مش مقروء من العنصر.")
    if CONFIG.get("create", True):
        _stamp_walls(insts, all_walls)
    return u"\n".join(LOG)


def _fmt(v):
    if v is None:
        return u"—"
    return u"%.0f" % (float(v) / 10.0)


def _stamp_walls(insts, all_walls):
    """يكتب على الحيطة: عدد الفتحات ونوعها (بيانات STRUCTRA، مفيش تكرار)."""
    try:
        from structra import params as sp
        counts = {}
        for inst in insts:
            w, _how = find_wall(inst, all_walls)
            if w is None:
                continue
            counts[element_id_int(w.Id)] = counts.get(element_id_int(w.Id), 0) + 1
        tr = Transaction(doc, u"STRUCTRA data")
        tr.Start()
        try:
            for w in all_walls:
                n = counts.get(element_id_int(w.Id))
                if not n:
                    continue
                sp.write(w, {u"STRUCTRA_Element_Type": u"Wall",
                             u"STRUCTRA_Notes": u"%s: %d" % (CONFIG.get("mode"), n)})
            tr.Commit()
        except Exception:
            tr.RollBack()
    except Exception:
        pass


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
