from structra.revit_compat import element_id_int
# -*- coding: utf-8 -*-
# ============================================================================
#  المناسيب والمحاور
#  محرك STRUCTRA — اتولد من 14_levels_and_grids.py (نفس المنطق، من غير هيدر دينامو).
#  بينادي عليه من زرار الإضافة: run(doc, uidoc, overrides)
# ============================================================================

import traceback

import Autodesk.Revit.DB
import Autodesk.Revit.DB.Architecture
from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List
from structra.elements import _common
from structra.elements._common import (F, MM, _s, all_levels, apply_inputs, err, fmt, grid_infos, info, level_named, level_table, line_intersect, ok, spacings, split_grids, table, warn)

# globals بتتظبط من run()
doc = None
uidoc = None
LOG = []

CONFIG = {
    "dynamo_inputs": {},
    # ---- مناسيب ناقصة تتضاف (الاسم، المنسوب بالمتر من ±0.00)
    #      اللي موجود بالفعل في الموديل مش هيتلمس خالص.
    "levels_to_create": [
        # (u"Ground Floor", 0.00),
        # (u"First Floor", 3.50),
        # (u"Roof", 7.00),
    ],

    # ---- تعديل منسوب مستويات موجودة؟ (False = سيبها زي ما هي)
    "adjust_existing_elevations": False,

    # ---- مسقط أفقي (Floor Plan) لكل منسوب لسه معندهوش مسقط
    "create_plan_views": True,
    "view_name_pattern": u"{level} - إنشائي",
    "view_template_name": u"",      # اسم View Template موجود، أو فاضي

    # ---- فحص المحاور
    "grid_x_names": [],             # فاضي = تلقائي حسب اتجاه كل محور
    "grid_y_names": [],
}


# ============================================================================
#  2) أدوات خاصة بالسكريبت
# ============================================================================
def floorplan_vft():
    """نوع العرض اللي بيتبني منه Floor Plan."""
    try:
        for v in FilteredElementCollector(doc).OfClass(ViewFamilyType).ToElements():
            try:
                if v.ViewFamily == ViewFamily.FloorPlan:
                    return v
            except Exception:
                pass
    except Exception as ex:
        err(u"مش قادر أقرا أنواع العروض: " + _s(ex))
    return None


def template_named(name):
    if not name:
        return None
    for v in FilteredElementCollector(doc).OfClass(View).ToElements():
        try:
            if v.IsTemplate and (v.Name or u"").strip().lower() == name.strip().lower():
                return v
        except Exception:
            pass
    warn(u"مفيش View Template بالاسم: " + _s(name))
    return None


def plans_of_level(level):
    out = []
    try:
        for v in FilteredElementCollector(doc).OfClass(ViewPlan).ToElements():
            try:
                if v.IsTemplate:
                    continue
                g = v.GenLevel
                if g is not None and element_id_int(g.Id) == element_id_int(level.Id):
                    out.append(v)
            except Exception:
                pass
    except Exception:
        pass
    return out


# ============================================================================
#  3) المناسيب
# ============================================================================
def step_levels():
    lv_all = all_levels()
    if not lv_all:
        err(u"مفيش أي منسوب في الموديل - اعمل منسوب واحد على الأقل الأول.")
        return {}

    info(u"المناسيب الموجودة في الموديل: {}".format(len(lv_all)))
    LOG.append(table(level_table(), [u"المنسوب", u"المنسوب (م)", u"ارتفاع الدور (م)"]))

    # مناسيب مكررة على نفس الارتفاع
    seen = {}
    for lv in lv_all:
        key = int(round(MM(lv.ProjectElevation)))
        if key in seen:
            warn(u"منسوبين على نفس الارتفاع: {} و {} ({} م)".format(
                seen[key], lv.Name, fmt(key / 1000.0, 2)))
        seen[key] = lv.Name

    made = {}
    todo = CONFIG.get("levels_to_create") or []
    if todo:
        _tr = Transaction(doc, u"STRUCTRA")
        _tr.Start()
        try:
            for item in todo:
                name = item[0]
                z_m = float(item[1])
                exist = level_named(name)
                if exist is not None:
                    if CONFIG.get("adjust_existing_elevations"):
                        try:
                            exist.Elevation = F(z_m * 1000.0)
                            ok(u"منسوب {} اتظبط على {} م".format(name, fmt(z_m, 2)))
                        except Exception as ex:
                            err(u"مش قادر أعدّل منسوب {}: {}".format(name, _s(ex)))
                    else:
                        info(u"منسوب {} موجود بالفعل ({}) - مش هيتغير".format(
                            name, fmt(MM(exist.ProjectElevation) / 1000.0, 2)))
                    continue
                try:
                    lv = Level.Create(doc, F(z_m * 1000.0))
                    lv.Name = name
                    made[name] = lv
                    ok(u"منسوب جديد: {} على {} م".format(name, fmt(z_m, 2)))
                except Exception as ex:
                    err(u"فشل إنشاء منسوب {}: {}".format(name, _s(ex)))
            _tr.Commit()
        except Exception:
            if _tr.HasStarted():
                _tr.RollBack()
            raise

    # فحص الارتفاعات بعد الإنشاء
    lv_all = all_levels()
    for i in range(1, len(lv_all)):
        h = MM(lv_all[i].ProjectElevation) - MM(lv_all[i - 1].ProjectElevation)
        if h < 2000.0:
            warn(u"ارتفاع الدور بين {} و {} = {} مم - ده صغير جدًا، راجعه.".format(
                lv_all[i - 1].Name, lv_all[i].Name, fmt(h)))
    return made


# ============================================================================
#  4) المساقط الأفقية
# ============================================================================
def step_views():
    if not CONFIG.get("create_plan_views"):
        info(u"إنشاء المساقط متوقف من CONFIG.")
        return
    vft = floorplan_vft()
    if vft is None:
        err(u"مفيش View Family Type من نوع Floor Plan في الموديل - مش هينفع أعمل مساقط.")
        return
    tpl = template_named(CONFIG.get("view_template_name"))
    pattern = CONFIG.get("view_name_pattern") or u"{level}"

    _tr = Transaction(doc, u"STRUCTRA")

    _tr.Start()
    n_new = 0
    try:
        for lv in all_levels():
            if plans_of_level(lv):
                continue
            try:
                vp = ViewPlan.Create(doc, vft.Id, lv.Id)
                try:
                    vp.Name = pattern.format(level=(lv.Name or u"?"))
                except Exception:
                    pass
                if tpl is not None:
                    try:
                        vp.ViewTemplateId = tpl.Id
                    except Exception as ex:
                        warn(u"مش قادر أطبّق View Template على {}: {}".format(vp.Name, _s(ex)))
                n_new += 1
                ok(u"مسقط جديد للمنسوب {}: {}".format(lv.Name, vp.Name))
            except Exception as ex:
                err(u"فشل إنشاء مسقط للمنسوب {}: {}".format(lv.Name, _s(ex)))
        _tr.Commit()
    except Exception:
        if _tr.HasStarted():
            _tr.RollBack()
        raise
    if n_new == 0:
        info(u"كل المناسيب عندها مساقط - مفيش جديد.")


# ============================================================================
#  5) فحص المحاور
# ============================================================================
def step_grids():
    infos = grid_infos()
    if not infos:
        err(u"مفيش محاور في الموديل - السكريبتات التانية محتاجة شبكة محاور.")
        return

    gx, gy = split_grids(infos, CONFIG.get("grid_x_names"), CONFIG.get("grid_y_names"))
    info(u"محاور في اتجاه X: {}   |   محاور في اتجاه Y: {}".format(len(gx), len(gy)))

    for g in infos:
        if g["curved"]:
            warn(u"المحور {} منحني (مش خط) - سكريبتات النمذجة بتشتغل بالمحاور المستقيمة بس.".format(g["name"]))

    # أسماء مكررة
    names = {}
    for g in infos:
        names[g["name"]] = names.get(g["name"], 0) + 1
    for n, c in names.items():
        if c > 1:
            warn(u"اسم محور متكرر {} مرة: {}".format(c, n))

    xs_mm = [MM(g["coord"]) for g in gy]
    ys_mm = [MM(g["coord"]) for g in gx]

    rows = []
    for g in gx:
        rows.append([g["name"], u"X", fmt(MM(g["coord"]) / 1000.0, 3)])
    for g in gy:
        rows.append([g["name"], u"Y", fmt(MM(g["coord"]) / 1000.0, 3)])
    LOG.append(u"")
    LOG.append(table(rows, [u"المحور", u"الاتجاه", u"الإحداثي (م)"]))

    # المسافات
    if len(xs_mm) > 1:
        sp = spacings(xs_mm)
        LOG.append(u"")
        info(u"مسافات الاتجاه X (مم): " + u" / ".join([fmt(v) for v in sp]) +
             u"   |   الإجمالي: " + fmt(sum(sp)) + u" مم")
    if len(ys_mm) > 1:
        sp = spacings(ys_mm)
        info(u"مسافات الاتجاه Y (مم): " + u" / ".join([fmt(v) for v in sp]) +
             u"   |   الإجمالي: " + fmt(sum(sp)) + u" مم")

    # التعامد
    if gx and gy:
        a = gx[0]["dir"]
        b = gy[0]["dir"]
        dot = a[0] * b[0] + a[1] * b[1]
        if abs(dot) > 0.01:
            warn(u"المحاور مش متعامدة (جيب الزاوية = {}) - الأعمدة هتتحط على نقاط التقاطع الحقيقية، بس الكمرات والبلاطات مفترضة إنها مستطيلة.".format(fmt(dot, 3)))

    # شبكة التقاطعات
    if gx and gy:
        pts = 0
        missing = []
        for gyy in gy:
            for gxx in gx:
                p = line_intersect(gxx, gyy)
                if p is None:
                    missing.append(gyy["name"] + u"/" + gxx["name"])
                else:
                    pts += 1
        ok(u"نقاط تقاطع صالحة: {}  ({} محور × {} محور)".format(pts, len(gx), len(gy)))
        if missing:
            warn(u"تقاطعات مش متصالحة (محاور متوازية): " + u", ".join(missing[:10]))
        info(u"استخدم الأرقام دي في CONFIG السكريبتات التانية: "
             u"محاور X = " + u",".join([g["name"] for g in gy]) +
             u"   |   محاور Y = " + u",".join([g["name"] for g in gx]))


# ============================================================================
#  6) التشغيل
# ============================================================================
def main():
    apply_inputs()
    LOG.append(u"سكريبت 14 — ضبط المناسيب والأدوار وقراءة المحاور")
    LOG.append(u"=" * 60)
    try:
        step_levels()
        step_views()
        step_grids()
    except Exception as ex:
        err(u"المناسيب/المحاور: خطأ غير متوقع: " + _s(ex))
        LOG.append(_s(traceback.format_exc()))
    LOG.append(u"")
    ok(u"خلص سكريبت 14.")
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
