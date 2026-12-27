# -*- coding: utf-8 -*-
# ============================================================================
#  قواعد من المحاور
#  محرك STRUCTRA — اتولد من 18_footings_from_grid.py (نفس المنطق، من غير هيدر دينامو).
#  بينادي عليه من زرار الإضافة: run(doc, uidoc, overrides)
# ============================================================================


import Autodesk.Revit.DB
import Autodesk.Revit.DB.Architecture
from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List
from structra.elements import _common
from structra.elements._common import (F, _s, activate, all_levels, apply_inputs, ensure_type, err, grid_infos, has_instance_at, info, level_named, line_intersect, ok, pick_symbol, set_txt, split_grids, table, warn)

# globals بتتظبط من run()
doc = None
uidoc = None
LOG = []

CONFIG = {
    "dynamo_inputs": {},
    "footing_family_pref": [
        u"Concrete-Rectangular Footing",
        u"M_Concrete-Rectangular Footing",
        u"Rectangular Footing",
        u"قاعدة خرسانة",
    ],

    # ---- منسوب القواعد (فاضي = أقل منسوب في الموديل)
    "footing_level": u"",

    # ---- مقاس القاعدة الافتراضي (b العرض, l الطول, t السمك) بالمليمتر
    "default_size_mm": (1600, 1600, 400),

    # ---- مقاسات خاصة بتقاطعات معيّنة: {"A-1": (1800, 1800, 450)}
    "size_by_intersection": {},

    "grid_x_names": [],
    "grid_y_names": [],
    "skip_intersections": [],

    "mark_prefix": u"F",
}


# ============================================================================
#  2) مساعدات
# ============================================================================
B_PARAMS = [u"b", u"Width", u"عرض", u"B"]
L_PARAMS = [u"l", u"Length", u"طول", u"L"]
T_PARAMS = [u"t", u"Thickness", u"Height", u"سماكة", u"T"]


def in_list(names, value):
    v = (value or u"").strip().lower()
    return v in [(n or u"").strip().lower() for n in (names or [])]


def size_for(lb):
    for k, v in (CONFIG.get("size_by_intersection") or {}).items():
        if (k or u"").strip().lower() == (lb or u"").strip().lower():
            return v
    return CONFIG.get("default_size_mm")


# ============================================================================
#  3) الشغل
# ============================================================================
def main():
    apply_inputs()
    LOG.append(u"سكريبت 18 — قواعد منفصلة تحت الأعمدة (من المحاور)")
    LOG.append(u"=" * 60)

    sym = pick_symbol(BuiltInCategory.OST_StructuralFoundation, CONFIG.get("footing_family_pref"))
    if sym is None:
        err(u"مفيش أي عائلة قواعد إنشائية (Structural Foundation) في المشروع.")
        err(u"الحل: Load Family > Structural Foundations > Concrete > "
            u"Concrete-Rectangular Footing.rfa، وبعدها شغّل السكريبت تاني.")
        return u"\n".join(LOG)
    info(u"عائلة القواعد: {} / {}".format(sym.Family.Name, sym.Name))

    lv = level_named(CONFIG.get("footing_level"))
    if lv is None:
        lvls = all_levels()
        if not lvls:
            err(u"مفيش مناسيب في الموديل.")
            return u"\n".join(LOG)
        lv = lvls[0]
        info(u"منسوب القواعد: {} (أقل منسوب في الموديل)".format(lv.Name))
    else:
        info(u"منسوب القواعد: {}".format(lv.Name))

    infos = grid_infos()
    gx, gy = split_grids(infos, CONFIG.get("grid_x_names"), CONFIG.get("grid_y_names"))
    if not gx or not gy:
        err(u"محتاج محاور في الاتجاهين. لقيت: X={} , Y={}".format(len(gx), len(gy)))
        return u"\n".join(LOG)

    # الأنواع
    types = {}
    sizes = [tuple(CONFIG.get("default_size_mm") or ())]
    for v in (CONFIG.get("size_by_intersection") or {}).values():
        sizes.append(tuple(v))
    for sz in sizes:
        if len(sz) < 3:
            continue
        key = (int(sz[0]), int(sz[1]), int(sz[2]))
        if key in types:
            continue
        nm = u"FTG {}x{}x{}".format(key[0], key[1], key[2])
        types[key] = ensure_type(sym, nm, [(B_PARAMS, F(key[0])),
                                          (L_PARAMS, F(key[1])),
                                          (T_PARAMS, F(key[2]))])
    ok(u"أنواع القواعد: {}".format(len(types)))

    made = skipped = failed = 0
    rows = []
    _tr = Transaction(doc, u"STRUCTRA")
    _tr.Start()
    try:
        for gyy in gy:
            for gxx in gx:
                lb = u"{}-{}".format(gxx["name"], gyy["name"])
                if in_list(CONFIG.get("skip_intersections"), lb):
                    skipped += 1
                    continue
                p = line_intersect(gxx, gyy)
                if p is None:
                    failed += 1
                    continue
                if has_instance_at(BuiltInCategory.OST_StructuralFoundation, p[0], p[1],
                                   F(100)) is not None:
                    skipped += 1
                    continue
                sz = size_for(lb)
                if sz is None or len(sz) < 3:
                    warn(u"مقاس القاعدة عند {} مش مظبوط - اتجاهل".format(lb))
                    failed += 1
                    continue
                key = (int(sz[0]), int(sz[1]), int(sz[2]))
                tsym = types.get(key)
                if tsym is None or not activate(tsym):
                    failed += 1
                    continue
                try:
                    pt = XYZ(p[0], p[1], lv.ProjectElevation)
                    try:
                        ftg = doc.Create.NewFamilyInstance(pt, tsym, lv, StructuralType.Footing)
                    except Exception:
                        ftg = doc.Create.NewFamilyInstance(pt, tsym, StructuralType.Footing)
                    set_txt(ftg, [u"Mark", u"العلامة"], u"{}-{}".format(
                        CONFIG.get("mark_prefix") or u"F", lb))
                    made += 1
                    rows.append([lb, u"{}x{}x{}".format(key[0], key[1], key[2])])
                except Exception as ex:
                    failed += 1
                    if failed <= 5:
                        err(u"فشل قاعدة عند {}: {}".format(lb, _s(ex)))
        _tr.Commit()
    except Exception:
        if _tr.HasStarted():
            _tr.RollBack()
        raise

    LOG.append(u"")
    if rows:
        LOG.append(table(rows[:40], [u"التقاطع", u"المقاس"]))
        if len(rows) > 40:
            info(u"... و{} قاعدة كمان".format(len(rows) - 40))
    LOG.append(u"")
    ok(u"قواعد اتعملت: {}   |   اتخطت: {}   |   فشلت: {}".format(made, skipped, failed))
    info(u"القاعدة اتحطت على منسوب {}، ووشها عند المنسوب. لو عايزها تحت المنسوب "
         u"بمسافة، ظبط البارامتر (Offset) في العائلة.".format(lv.Name))
    info(u"القواعد المشتركة واللبشة ليهم سكريبتات لوحدهم (07 و 08).")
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
