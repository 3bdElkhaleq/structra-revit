from structra.revit_compat import element_id_int
# -*- coding: utf-8 -*-
# ============================================================================
#  الفتحات
#  محرك STRUCTRA — اتولد من 19_openings_model.py (نفس المنطق، من غير هيدر دينامو).
#  بينادي عليه من زرار الإضافة: run(doc, uidoc, overrides)
# ============================================================================

import math

import Autodesk.Revit.DB
import Autodesk.Revit.DB.Architecture
from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List
from structra.elements import _common
from structra.elements._common import (F, _s, apply_inputs, array_rect, bbox_xy, err, grid_infos, info, instances_of, level_named, line_intersect, ok, set_txt, table, warn)

# globals بتتظبط من run()
doc = None
uidoc = None
LOG = []

CONFIG = {
    "dynamo_inputs": {},
    # كل سطر = فتحة واحدة. النوع بيتحدد من "host".
    "openings": [
        # (١) فتحة في بلاطة، موقعها بتقاطع محورين
        # {"host": u"floor", "level": u"Roof", "grid": u"A-2",
        #  "dx_mm": 0, "dy_mm": 0, "w_mm": 800, "d_mm": 800, "mark": u"O-1"},

        # (٢) فتحة في بلاطة بإحداثيات مطلقة
        # {"host": u"floor", "level": u"Roof", "x_mm": 3000, "y_mm": 4500,
        #  "w_mm": 800, "d_mm": 800, "mark": u"O-2"},

        # (٣) فتحة في حيطة (باب أو شباك): الحيطة اللي فيها النقطة
        # {"host": u"wall", "level": u"Ground Floor", "x_mm": 2000, "y_mm": 0,
        #  "w_mm": 1000, "h_mm": 2100, "sill_mm": 0, "mark": u"D-1"},

        # (٤) شافت بين منسوبين
        # {"host": u"shaft", "base": u"Ground Floor", "top": u"Roof",
        #  "x_mm": 2000, "y_mm": 3000, "w_mm": 1200, "d_mm": 1200, "mark": u"SH-1"},
    ],

    # ---- مسامحة البحث بالمليمتر
    "tol_mm": 100,
}


# ============================================================================
#  2) مساعدات
# ============================================================================
def resolve_point(op):
    """يرجع (x_ft, y_ft) من الإعدادات: إما تقاطع محاور أو إحداثيات مطلقة."""
    if op.get("grid"):
        want = (op["grid"] or u"").strip().lower()
        infos = grid_infos()
        # "A-2" -> محورين: الأول في اتجاه X، التاني في اتجاه Y
        parts = [p.strip().lower() for p in (op["grid"] or u"").split(u"-") if p.strip()]
        a = b = None
        for g in infos:
            if g["name"].lower() == parts[0]:
                a = g
        for g in infos:
            if len(parts) > 1 and g["name"].lower() == parts[-1]:
                b = g
        if a is None or b is None:
            err(u"التقاطع {} مش موجود في المحاور.".format(op.get("grid")))
            return None
        p = line_intersect(a, b)
        if p is None:
            err(u"مش قادر أحسب تقاطع {}.".format(op.get("grid")))
            return None
        return (p[0] + F(op.get("dx_mm") or 0.0), p[1] + F(op.get("dy_mm") or 0.0))
    if op.get("x_mm") is not None and op.get("y_mm") is not None:
        return (F(op["x_mm"]), F(op["y_mm"]))
    return None


def floor_at(level, x, y, tol):
    for e in instances_of(BuiltInCategory.OST_Floors):
        bb = bbox_xy(e)
        if bb is None:
            continue
        if bb[0] - tol <= x <= bb[2] + tol and bb[1] - tol <= y <= bb[3] + tol:
            try:
                lid = e.LevelId
                if lid is not None and element_id_int(lid) != element_id_int(level.Id):
                    continue
            except Exception:
                pass
            return e
    return None


def wall_at(x, y, tol):
    """أقرب حيطة مستقيمة النقطة عليها."""
    best = None
    best_d = None
    for w in instances_of(BuiltInCategory.OST_Walls):
        try:
            c = w.Location.Curve
            a = c.GetEndPoint(0)
            b = c.GetEndPoint(1)
        except Exception:
            continue
        dx, dy = b.X - a.X, b.Y - a.Y
        L = math.sqrt(dx * dx + dy * dy)
        if L < 1e-6:
            continue
        # المسافة من النقطة للخط
        t = ((x - a.X) * dx + (y - a.Y) * dy) / (L * L)
        if t < 0.0 or t > 1.0:
            continue
        px, py = a.X + dx * t, a.Y + dy * t
        d = math.sqrt((x - px) ** 2 + (y - py) ** 2)
        if d <= tol and (best_d is None or d < best_d):
            best_d = d
            best = (w, a, (dx / L, dy / L), t, L)
    return best


def make_floor_opening(op):
    lv = level_named(op.get("level"))
    if lv is None:
        err(u"المنسوب {} مش موجود - الفتحة اتجاهلت.".format(op.get("level")))
        return False
    p = resolve_point(op)
    if p is None:
        return False
    tol = F(CONFIG.get("tol_mm") or 100)
    fl = floor_at(lv, p[0], p[1], tol)
    if fl is None:
        err(u"مفيش بلاطة على منسوب {} عند النقطة دي - الفتحة اتجاهلت.".format(lv.Name))
        return False
    w = F(op.get("w_mm") or 0) / 2.0
    d = F(op.get("d_mm") or op.get("w_mm") or 0) / 2.0
    if w <= 0 or d <= 0:
        err(u"الفتحة من غير مقاس (w_mm / d_mm) - اتجاهلت.")
        return False
    z = lv.ProjectElevation
    ca = array_rect(p[0] - w, p[1] - d, p[0] + w, p[1] + d, z)
    o = doc.Create.NewOpening(fl, ca, True)
    set_txt(o, [u"Mark", u"العلامة"], op.get("mark") or u"O")
    return True


def make_wall_opening(op):
    p = resolve_point(op)
    if p is None:
        return False
    tol = F(CONFIG.get("tol_mm") or 100)
    hit = wall_at(p[0], p[1], tol + F(150))
    if hit is None:
        err(u"مفيش حيطة عند النقطة دي - الفتحة اتجاهلت.")
        return False
    wall, a, dirv, t, L = hit
    w = F(op.get("w_mm") or 0)
    h = F(op.get("h_mm") or 0)
    if w <= 0 or h <= 0:
        err(u"الفتحة في الحيطة محتاجة w_mm و h_mm - اتجاهلت.")
        return False
    sill = F(op.get("sill_mm") or 0.0)
    along = t * L
    c1 = along - w / 2.0
    c2 = along + w / 2.0
    if c1 < 0 or c2 > L:
        warn(u"الفتحة بتطلع بره طول الحيطة - هتتظبط على حدودها.")
        c1 = max(0.0, c1)
        c2 = min(L, c2)
    p1 = XYZ(a.X + dirv[0] * c1, a.Y + dirv[1] * c1, sill)
    p2 = XYZ(a.X + dirv[0] * c2, a.Y + dirv[1] * c2, sill + h)
    o = doc.Create.NewOpening(wall, p1, p2)
    set_txt(o, [u"Mark", u"العلامة"], op.get("mark") or u"O")
    return True


def make_shaft(op):
    lb = level_named(op.get("base"))
    lt = level_named(op.get("top"))
    if lb is None or lt is None:
        err(u"مناسيب الشافت مش موجودة - اتجاهل.")
        return False
    p = resolve_point(op)
    if p is None:
        return False
    w = F(op.get("w_mm") or 0) / 2.0
    d = F(op.get("d_mm") or op.get("w_mm") or 0) / 2.0
    if w <= 0 or d <= 0:
        err(u"الشافت من غير مقاس - اتجاهل.")
        return False
    z = lb.ProjectElevation
    ca = array_rect(p[0] - w, p[1] - d, p[0] + w, p[1] + d, z)
    o = doc.Create.NewOpening(lb, lt, ca)
    set_txt(o, [u"Mark", u"العلامة"], op.get("mark") or u"SH")
    return True


# ============================================================================
#  3) الشغل
# ============================================================================
def main():
    apply_inputs()
    LOG.append(u"سكريبت 19 — فتحات (Opening elements) في البلاطات والحيطان والشافتات")
    LOG.append(u"=" * 60)

    ops = CONFIG.get("openings") or []
    if not ops:
        info(u"CONFIG.openings فاضي - مفيش فتحات هتتعمل.")
        info(u"املأ القايمة بالشكل اللي مكتوب في التعليقات فوق (٤ أنواع).")
        return u"\n".join(LOG)

    rows = []
    _tr = Transaction(doc, u"STRUCTRA")
    _tr.Start()
    try:
        for idx, op in enumerate(ops):
            host = (op.get("host") or u"").strip().lower()
            name = op.get("mark") or u"#{}{}".format(idx + 1, host)
            try:
                if host == u"floor":
                    done = make_floor_opening(op)
                elif host == u"wall":
                    done = make_wall_opening(op)
                elif host == u"shaft":
                    done = make_shaft(op)
                else:
                    err(u"نوع الفتحة (host) مش معروف: {} - استخدم floor / wall / shaft".format(_s(host)))
                    done = False
                rows.append([_s(name), _s(host), u"تم" if done else u"لم يتم"])
            except Exception as ex:
                err(u"فشل فتحة {}: {}".format(_s(name), _s(ex)))
                rows.append([_s(name), _s(host), u"خطأ"])
        _tr.Commit()
    except Exception:
        if _tr.HasStarted():
            _tr.RollBack()
        raise

    LOG.append(u"")
    LOG.append(table(rows, [u"الفتحة", u"النوع", u"النتيجة"]))
    LOG.append(u"")
    n_ok = len([r for r in rows if r[2] == u"تم"])
    ok(u"فتحات اتعملت: {} من {}".format(n_ok, len(rows)))
    info(u"الفتحات دي عناصر Opening حقيقية - بتعمل قطع في العنصر المضيف وبتظهر في "
         u"الجداول وفي الرندر، ومش بتتشال مع الحديد.")
    return u"\n".join(LOG)




# ============================================================================
#  نقطة الدخول من الإضافة
# ============================================================================
class _SelShim(object):
    """بيدّي المحرك عناصر محددة من برّه (للاستيراد من إكسل) بدل اختيار المستخدم."""

    def __init__(self, ids):
        self._ids = ids

    def GetElementIds(self):
        return self._ids


class _UIShim(object):
    def __init__(self, document, els):
        self.Document = document
        self.Selection = _SelShim([e.Id for e in els])
        self.ActiveView = None


_STAMP_MISSING = []


def _stamp(el):
    """يكتب بيانات STRUCTRA على العنصر (تلقائي بعد كل تنفيذ)."""
    try:
        from structra import params as _sp
    except Exception:
        return
    if el is None:
        return
    vals = {}
    for k, pn in ((u"exposure_class", u"STRUCTRA_Exposure"),
                  (u"fcu_n_mm2", u"STRUCTRA_fcu"),
                  (u"ld_mm", u"STRUCTRA_Ld"),
                  (u"cover_override_mm", u"STRUCTRA_Cover")):
        v = CONFIG.get(k)
        if v not in (None, u""):
            vals[pn] = v
    sz = CONFIG.get("default_size_mm")
    if isinstance(sz, (tuple, list)):
        for i, pn in enumerate([u"STRUCTRA_b", u"STRUCTRA_h", u"STRUCTRA_d",
                                u"STRUCTRA_l", u"STRUCTRA_t"]):
            if i < len(sz) and sz[i]:
                vals[pn] = float(sz[i])
    for nm in (u"Mark", u"علامة", u"العلامة"):
        try:
            p = el.LookupParameter(nm)
            if p is not None:
                v = (p.AsString() or u"").strip()
                if v:
                    vals[u"STRUCTRA_Mark"] = v
                    break
        except Exception:
            pass
    try:
        vals[u"STRUCTRA_Source"] = u"%s" % (getattr(el, "Id", u""),)
    except Exception:
        pass
    try:
        done, missing = _sp.write(el, vals)
        if missing and len(_STAMP_MISSING) == 0:
            _STAMP_MISSING.extend(missing)
            LOG.append(u"[تحذير] بارامترات STRUCTRA مش موجودة على العنصر: " + u"، ".join(missing))
            LOG.append(u"[ملاحظة] شغّل زرار «بارامترات STRUCTRA» مرة واحدة، وبعدها التنفيذ هيكتب البيانات.")
    except Exception:
        pass


def _stamp_all(elements):
    try:
        tr = Transaction(doc, u"STRUCTRA data")
        tr.Start()
        try:
            els = list(elements or [])
            for e in els:
                _stamp(e)
            tr.Commit()
        except Exception:
            try:
                tr.RollBack()
            except Exception:
                pass
    except Exception:
        pass


def run(document, uidocument, overrides=None, elements=None):
    """يشغّل المحرك.

    overrides = قيم من الفورم (بتغلب CONFIG).
    elements  = عناصر محددة (لو جاي من إكسل) بدل اختيار المستخدم.
    """
    global doc, uidoc, LOG
    doc = document
    uidoc = _UIShim(document, elements) if elements else uidocument
    LOG = []
    _common.set_log(LOG, doc, uidoc)
    if overrides:
        for k, v in overrides.items():
            if v is not None:
                CONFIG[k] = v
    _txt = main()
    try:
        els = list(elements or [])
        if not els:
            for _i in uidoc.Selection.GetElementIds():
                _e = doc.GetElement(_i)
                if _e is not None:
                    els.append(_e)
        _stamp_all(els)
    except Exception:
        pass
    return _txt
