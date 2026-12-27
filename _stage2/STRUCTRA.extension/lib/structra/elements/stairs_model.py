# -*- coding: utf-8 -*-
# ============================================================================
#  السلم كعنصر
#  محرك STRUCTRA — اتولد من 20_stairs_model.py (نفس المنطق، من غير هيدر دينامو).
#  بينادي عليه من زرار الإضافة: run(doc, uidoc, overrides)
# ============================================================================

import math
import traceback

import Autodesk.Revit.DB
import Autodesk.Revit.DB.Architecture
import Autodesk.Revit.DB.Structure
from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List
from structra.elements import _common
from structra.elements._common import (F, MM, _s, all_levels, apply_inputs, ensure_type, err, fmt, info, level_named, ok, set_txt, warn)

# globals بتتظبط من run()
doc = None
uidoc = None
LOG = []

CONFIG = {
    "dynamo_inputs": {},
    "stairs_type_pref": [u"Stairs 1", u"Concrete", u"خرسانة", u"Precast"],

    "base_level": u"Ground Floor",     # المنسوب اللي السلم بيبدأ منه
    "top_level": u"First Floor",       # المنسوب اللي السلم بيوصل له

    "run_width_mm": 1200,              # عرض الدورة
    "tread_mm": 300,                   # عمق القائمة (النائمة)
    "max_riser_mm": 175,               # أقصى ارتفاع قائمة - راجعه على الكود عندك

    "start_x_mm": 0.0,                 # بداية السلم (بالنسبة لأصل المشروع)
    "start_y_mm": 0.0,
    "direction": u"+X",                # +X / -X / +Y / -Y

    "two_runs": True,                  # دروة رايحة ودرورة جاية بدرة (بسطة) في النص
    "mark": u"ST-1",
}


# ============================================================================
#  2) مساعدات
# ============================================================================
try:
    class _StairsFHP(IFailuresPreprocessor):
        def PreprocessFailures(self, accessor):
            return FailureProcessingResult.Continue
    _HAS_FHP = True
except Exception:
    _HAS_FHP = False


def unit_dir(s):
    k = (s or u"+X").strip().upper()
    table = {u"+X": (1.0, 0.0), u"-X": (-1.0, 0.0), u"+Y": (0.0, 1.0), u"-Y": (0.0, -1.0)}
    return table.get(k, (1.0, 0.0))


def stairs_type():
    base = None
    try:
        for t in FilteredElementCollector(doc).OfClass(StairsType).ToElements():
            if base is None:
                base = t
            for want in CONFIG.get("stairs_type_pref") or []:
                if (t.Name or u"").strip().lower() == (want or u"").strip().lower():
                    base = t
                    break
    except Exception as ex:
        err(u"مش قادر أقرا أنواع السلالم: " + _s(ex))
    return base


# ============================================================================
#  3) الشغل
# ============================================================================
def main():
    apply_inputs()
    LOG.append(u"سكريبت 20 — السلم كعنصر نمذجة (Stairs + Runs + Landing)")
    LOG.append(u"=" * 60)

    base_lv = level_named(CONFIG.get("base_level"))
    top_lv = level_named(CONFIG.get("top_level"))
    if base_lv is None or top_lv is None:
        err(u"منسوب البداية أو النهاية مش موجود. المتاح: " +
            u", ".join([lv.Name for lv in all_levels()]))
        return u"\n".join(LOG)

    h_ft = top_lv.ProjectElevation - base_lv.ProjectElevation
    h_mm = MM(h_ft)
    if h_mm <= 100.0:
        err(u"ارتفاع السلم بين {} و {} = {} مم - مش منطقي.".format(
            base_lv.Name, top_lv.Name, fmt(h_mm)))
        return u"\n".join(LOG)

    max_riser = float(CONFIG.get("max_riser_mm") or 175.0)
    tread = float(CONFIG.get("tread_mm") or 300.0)
    width = float(CONFIG.get("run_width_mm") or 1200.0)

    n_riser = int(math.ceil(h_mm / max_riser))
    if n_riser < 2:
        n_riser = 2
    riser = h_mm / n_riser
    if riser > max_riser + 0.01:
        warn(u"ارتفاع القائمة المحسوب {} مم أكبر من الحد {} - راجع المقاسات.".format(
            fmt(riser, 1), fmt(max_riser, 1)))

    info(u"ارتفاع السلم: {} مم   |   عدد القوائم: {}   |   ارتفاع القائمة: {} مم".format(
        fmt(h_mm), n_riser, fmt(riser, 1)))

    two = bool(CONFIG.get("two_runs"))
    n1 = n2 = 0
    if two:
        n1 = int(math.ceil(n_riser / 2.0))
        n2 = n_riser - n1 - 1          # البسطة بتتحسب قائمة واحدة
        if n2 < 1:
            warn(u"عدد القوائم قليل لدروتين - هيتعمل دروة واحدة مستقيمة.")
            two = False
    if not two:
        n1 = n_riser
        n2 = 0

    L1 = max(0.0, (n1 - 1) * tread)
    L2 = max(0.0, (n2 - 1) * tread) if two else 0.0

    d = unit_dir(CONFIG.get("direction"))
    nrm = (-d[1], d[0])
    x0 = F(CONFIG.get("start_x_mm") or 0.0)
    y0 = F(CONFIG.get("start_y_mm") or 0.0)
    z0 = base_lv.ProjectElevation

    ax, ay = x0, y0
    bx, by = ax + d[0] * F(L1), ay + d[1] * F(L1)

    info(u"دروة 1: {} قائمة، طول {} مم".format(n1, fmt(L1)))
    if two:
        info(u"دروة 2: {} قائمة، طول {} مم، البسطة {}×{} مم".format(n2, fmt(L2), fmt(width), fmt(width)))

    stype = stairs_type()
    if stype is None:
        err(u"مفيش Stairs Type في المشروع - اعمل نوع سلم الأول.")
        return u"\n".join(LOG)
    info(u"نوع السلم الأساسي: {}".format(stype.Name))
    try:
        stype2 = ensure_type(stype, u"ST {}-{}".format(int(width), int(tread)), [])
    except Exception as ex:
        warn(u"مش قادر أعمل نوع سلم خاص: " + _s(ex))
        stype2 = stype
    # خصائص نوع السلم بتتظبط كخصائص (properties) مش بارامترات
    if stype2 is not None and stype2 is not stype:
        for attr, val in [(u"MaxRiserHeight", max_riser), (u"MinTreadDepth", tread),
                          (u"MinRunWidth", width)]:
            try:
                setattr(stype2, attr, F(val))
            except Exception as ex:
                warn(u"مش قادر أظبط {} في نوع السلم: {}".format(attr, _s(ex)))

    scope = None
    stairs_id = None
    try:
        scope = StairsEditScope(doc, u"STRUCTRA stairs")
        stairs_id = scope.Start(base_lv.Id, top_lv.Id)
        info(u"اتفتح وضع تعديل السلم على العنصر {}".format(_s(stairs_id)))
    except Exception as ex:
        err(u"مش قادر أبدأ إنشاء السلم: " + _s(ex))
        info(u"راجع إن مفيش سلم تاني في نفس المناسيب في وضع تعديل.")
        return u"\n".join(LOG)

    tr = Transaction(doc, u"STRUCTRA stairs runs")
    committed = False
    try:
        tr.Start()
        # النوع
        try:
            st_el = doc.GetElement(stairs_id)
            if st_el is not None and stype2 is not None:
                st_el.ChangeTypeId(stype2.Id)
        except Exception as ex:
            warn(u"نوع السلم مش اتغير: " + _s(ex))

        # الدروة الأولى
        ln1 = Line.CreateBound(XYZ(ax, ay, z0), XYZ(bx, by, z0))
        run1 = StairsRun.CreateStraightRun(doc, stairs_id, ln1, StairsRunJustification.Center)
        run1.ActualRunWidth = F(width)
        ok(u"دروة 1 اتعملت (عرض {} مم)".format(fmt(width)))

        if two:
            elev1 = run1.TopElevation
            # البسطة
            c1 = (bx, by)
            c2 = (bx + d[0] * F(width), by + d[1] * F(width))
            c3 = (c2[0] + nrm[0] * F(width), c2[1] + nrm[1] * F(width))
            c4 = (c1[0] + nrm[0] * F(width), c1[1] + nrm[1] * F(width))
            lp = CurveLoop()
            pts = [c1, c2, c3, c4, c1]
            for i in range(4):
                lp.Append(Line.CreateBound(XYZ(pts[i][0], pts[i][1], elev1),
                                           XYZ(pts[i + 1][0], pts[i + 1][1], elev1)))
            land = StairsLanding.CreateSketchedLanding(doc, stairs_id, lp, elev1)
            ok(u"البسطة اتعملت على منسوب {} م".format(fmt(MM(elev1) / 1000.0, 3)))

            # الدروة التانية (رجوع)
            dx2, dy2 = c4[0], c4[1]
            ex2, ey2 = dx2 - d[0] * F(L2), dy2 - d[1] * F(L2)
            ln2 = Line.CreateBound(XYZ(dx2, dy2, elev1), XYZ(ex2, ey2, elev1))
            run2 = StairsRun.CreateStraightRun(doc, stairs_id, ln2, StairsRunJustification.Center)
            run2.ActualRunWidth = F(width)
            ok(u"دروة 2 اتعملت (عرض {} مم)".format(fmt(width)))

        tr.Commit()
        committed = True
    except Exception as ex:
        err(u"فشل إنشاء دورات السلم: " + _s(ex))
        LOG.append(_s(traceback.format_exc()))
        try:
            tr.RollBack()
        except Exception:
            pass
    finally:
        if committed:
            try:
                if _HAS_FHP:
                    scope.Commit(_StairsFHP())
                else:
                    scope.Commit(None)
                ok(u"السلم اتقفل واتحفظ في الموديل.")
                try:
                    st = doc.GetElement(stairs_id)
                    set_txt(st, [u"Mark", u"العلامة"], CONFIG.get("mark") or u"ST")
                except Exception:
                    pass
            except Exception as ex:
                err(u"مشكلة في إغلاق وضع تعديل السلم: " + _s(ex))
                info(u"لو ريفيت سابك في وضع تعديل السلم، اضغط Finish Edit Mode من الشريط.")
        else:
            try:
                scope.Cancel()
                info(u"اتلغى وضع تعديل السلم (مفيش تغييرات اتحفظت).")
            except Exception:
                pass

    LOG.append(u"")
    info(u"السلم ده Stairs element حقيقي: بيتعمل له مسقط وقطاع وجداول، وبيتسحّل "
         u"في الجدول كعنصر واحد. الحديد بتاعه في سكريبت 12.")
    info(u"لو ريفيت عدّل عدد القوائم تلقائيًا، راجع العدد في Properties وعدّل "
         u"max_riser_mm / tread_mm في CONFIG وشغّل تاني على سلم جديد.")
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
