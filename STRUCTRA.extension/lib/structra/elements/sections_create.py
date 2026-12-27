# -*- coding: utf-8 -*-
# ============================================================================
#  سكشنات وتفاصيل
#  محرك STRUCTRA — اتولد من 22_sections_create.py (نفس المنطق، من غير هيدر دينامو).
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
from structra.elements._common import (_s, err, fmt, get_txt, info, instances_of, ok, section_box, table, view_family_type, warn)

# globals بتتظبط من run()
doc = None
uidoc = None
LOG = []

CONFIG = {
    # ---- مصدر العناصر: selected (اللي مختاره) / beams / columns / walls / footings / all
    "source": u"selected",

    # ---- السكشن (مقطع عند السند / منتصف البحر) — معيار المشروع: 1:50 للتفاصيل
    "section_width_mm": 1600.0,     # عرض صندوق السكشن
    "section_height_mm": 1200.0,
    "section_depth_mm": 2500.0,
    "section_scale": 50,

    # ---- التفصيلة (نفس الموضع بصندوق أصغر ومقياس أكبر)
    "create_details": True,
    "detail_width_mm": 700.0,
    "detail_height_mm": 600.0,
    "detail_depth_mm": 900.0,
    "detail_scale": 20,

    # ---- المواضع
    "at_midspan": True,
    "at_support": True,
    "support_ratio": 0.12,          # نسبة البحر من كل ناحية عند السند

    # ---- التسمية (اسم العرض = اسم العنصر + الموضع)
    "name_section": u"{mark} - SEC {pos}",
    "name_detail": u"{mark} - DET {pos}",

    # ---- بارامترات العلامة على العنصر
    "mark_params": [u"Mark", u"علامة", u"العلامة", u"Type Mark", u"رقم"],
}


# ============================================================================
#  2) مساعدات
# ============================================================================
def get_mark(el, idx):
    v = get_txt(el, CONFIG.get("mark_params"))
    v = (v or u"").strip()
    if not v:
        try:
            v = _s(el.Name)
        except Exception:
            v = u"E{}".format(idx)
    return v.replace(u"\n", u" ").replace(u"\r", u"")


def axis_of(el):
    """اتجاه العنصر في المسقط + مركزه + طوله."""
    try:
        loc = el.Location
        c = loc.Curve
        p0 = c.GetEndPoint(0)
        p1 = c.GetEndPoint(1)
        dx = p1.X - p0.X
        dy = p1.Y - p0.Y
        L = math.sqrt(dx * dx + dy * dy)
        if L < 1e-6:
            return None
        return {"p0": p0, "p1": p1, "dir": (dx / L, dy / L, 0.0), "len": L,
                "z": (p0.Z + p1.Z) / 2.0}
    except Exception:
        pass
    # عناصر بنقطة (قواعد/أعمدة): اتجاه افتراضي X
    p = None
    try:
        p = el.Location.Point
    except Exception:
        pass
    if p is None:
        return None
    return {"p0": p, "p1": p, "dir": (1.0, 0.0, 0.0), "len": 0.0, "z": p.Z}


def positions_for(ax):
    """نقاط المواضع: (اسم الموضع, نسبة على طول العنصر)."""
    out = []
    if CONFIG.get("at_midspan"):
        out.append((u"MID", 0.5))
    if CONFIG.get("at_support") and ax["len"] > 1e-6:
        r = float(CONFIG.get("support_ratio") or 0.12)
        out.append((u"SUP-L", max(0.0, r)))
        out.append((u"SUP-R", min(1.0, 1.0 - r)))
    if not out:
        out.append((u"MID", 0.5))
    return out


def point_at(ax, ratio):
    p0, p1 = ax["p0"], ax["p1"]
    return (p0.X + (p1.X - p0.X) * ratio,
            p0.Y + (p1.Y - p0.Y) * ratio,
            ax["z"])


def source_elements():
    src = (CONFIG.get("source") or u"selected").strip().lower()
    out = []
    if src == u"selected":
        try:
            for eid in uidoc.Selection.GetElementIds():
                e = doc.GetElement(eid)
                if e is not None:
                    out.append(e)
        except Exception:
            pass
        return out
    cats = {
        u"beams": BuiltInCategory.OST_StructuralFraming,
        u"columns": BuiltInCategory.OST_StructuralColumns,
        u"walls": BuiltInCategory.OST_Walls,
        u"footings": BuiltInCategory.OST_StructuralFoundation,
    }
    if src == u"all":
        for bic in cats.values():
            out.extend(instances_of(bic))
        return out
    bic = cats.get(src)
    if bic is None:
        err(u"مصدر غير معروف: {}".format(src))
        return out
    return instances_of(bic)


# ============================================================================
#  3) الشغل
# ============================================================================
def main():
    LOG.append(u"سكريبت 22 — سكشنات وتفاصيل من الموديل (عند السند ومنتصف البحر)")
    LOG.append(u"=" * 60)

    vft_sec = view_family_type(u"Section")
    vft_det = view_family_type(u"Detail")
    if vft_sec is None:
        err(u"مفيش View Family Type من نوع Section في المشروع.")
        return u"\n".join(LOG)
    if CONFIG.get("create_details") and vft_det is None:
        warn(u"مفيش View Family Type من نوع Detail - التفاصيل هتتخطى.")

    els = source_elements()
    if not els:
        err(u"مفيش عناصر. اختار عناصر في ريفيت أو غيّر CONFIG[\"source\"].")
        return u"\n".join(LOG)
    info(u"عناصر المصدر: {}".format(len(els)))

    rows = []
    n_sec = n_det = n_fail = 0
    _tr = Transaction(doc, u"STRUCTRA")
    _tr.Start()
    try:
        for idx, el in enumerate(els):
            ax = axis_of(el)
            if ax is None:
                warn(u"عنصر {} من غير هندسة (Location) - اتجاهل.".format(idx + 1))
                continue
            mark = get_mark(el, idx + 1)
            for pos_name, ratio in positions_for(ax):
                cx, cy, cz = point_at(ax, ratio)
                # --- سكشن
                try:
                    bb = section_box(cx, cy, cz, ax["dir"],
                                     CONFIG["section_width_mm"], CONFIG["section_height_mm"],
                                     CONFIG["section_depth_mm"])
                    from structra import naming as _nm
                    _nm_sec = CONFIG["name_section"].format(mark=mark, pos=pos_name)
                    vs = _nm.find_view(doc, _nm_sec)
                    if vs is None:
                        vs = ViewSection.CreateSection(doc, vft_sec.Id, bb)
                        _nm.rename_view(vs, _nm_sec)
                    else:
                        info(u"السكشن «%s» موجود — اتستخدم بدل ما يتعمل تاني." % (_nm_sec,))
                    try:
                        vs.Scale = int(CONFIG.get("section_scale") or 50)
                    except Exception:
                        pass
                    n_sec += 1
                    rows.append([mark, pos_name, u"سكشن", u"1:{}".format(CONFIG.get("section_scale"))])
                except Exception as ex:
                    n_fail += 1
                    err(u"فشل سكشن {} {}: {}".format(mark, pos_name, _s(ex)))
                # --- تفصيلة
                if CONFIG.get("create_details") and vft_det is not None:
                    try:
                        bbd = section_box(cx, cy, cz, ax["dir"],
                                          CONFIG["detail_width_mm"], CONFIG["detail_height_mm"],
                                          CONFIG["detail_depth_mm"])
                        _nm_det = CONFIG["name_detail"].format(mark=mark, pos=pos_name)
                        vd = _nm.find_view(doc, _nm_det)
                        if vd is None:
                            vd = ViewSection.CreateDetail(doc, vft_det.Id, bbd)
                            _nm.rename_view(vd, _nm_det)
                        else:
                            info(u"التفصيلة «%s» موجودة — اتستخدمت بدل التكرار." % (_nm_det,))
                        try:
                            vd.Scale = int(CONFIG.get("detail_scale") or 20)
                        except Exception:
                            pass
                        n_det += 1
                        rows.append([mark, pos_name, u"تفصيلة", u"1:{}".format(CONFIG.get("detail_scale"))])
                    except Exception as ex:
                        n_fail += 1
                        err(u"فشل تفصيلة {} {}: {}".format(mark, pos_name, _s(ex)))
        _tr.Commit()
    except Exception:
        if _tr.HasStarted():
            _tr.RollBack()
        raise

    LOG.append(u"")
    if rows:
        LOG.append(table(rows[:60], [u"العنصر", u"الموضع", u"النوع", u"المقياس"]))
        if len(rows) > 60:
            info(u"... و{} عرض كمان".format(len(rows) - 60))
    LOG.append(u"")
    ok(u"سكشنات: {}   |   تفاصيل: {}   |   فشل: {}".format(n_sec, n_det, n_fail))
    info(u"المواضع: عند السند (بمسافة {}% من البحر) ومنتصف البحر. "
         u"عدّل support_ratio لو عايز الموضع أقرب أو أبعد من السند.".format(
             fmt(float(CONFIG.get("support_ratio") or 0.12) * 100.0, 0)))
    info(u"العروض دي جاهزة لوضعها على اللوحات بسكريبت 23.")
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
