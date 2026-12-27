# -*- coding: utf-8 -*-
# ============================================================================
#  بلاطات من المحاور
#  محرك STRUCTRA — اتولد من 17_slabs_from_grid.py (نفس المنطق، من غير هيدر دينامو).
#  بينادي عليه من زرار الإضافة: run(doc, uidoc, overrides)
# ============================================================================


import Autodesk.Revit.DB
import Autodesk.Revit.DB.Architecture
from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List
from structra.elements import _common
from structra.elements._common import (F, _s, apply_inputs, bbox_xy, ensure_type, err, grid_infos, info, instances_of, level_named, levels_in_use, loop_rect, ok, set_num, set_txt, split_grids, table, warn)

# globals بتتظبط من run()
doc = None
uidoc = None
LOG = []

CONFIG = {
    "dynamo_inputs": {},
    "floor_type_pref": [u"Concrete", u"Slab", u"Generic Floor", u"بلاطة", u"خرسانة"],

    # ---- سماكة البلاطة بالمليمتر لكل منسوب
    "thickness_by_level": {
        # u"Roof": 150,
    },
    "default_thickness_mm": 150,

    # ---- المناسيب (فاضي = كل اللي في thickness_by_level، ولو فاضي = كل المناسيب)
    "levels": [],

    "grid_x_names": [],
    "grid_y_names": [],

    # ---- بحور من غير بلاطة (اسم تقاطع الركن السفلي: "A-1")
    "skip_bays": [],

    # ---- مستوى وش البلاطة تحت المنسوب بكام (مم)
    "slab_offset_mm": 0.0,

    "mark_prefix": u"S",
}


# ============================================================================
#  2) مساعدات
# ============================================================================
T_PARAMS = [u"Thickness", u"السماكة", u"Default Thickness", u"t", u"T"]


def thickness_for_level(lv):
    for k, v in (CONFIG.get("thickness_by_level") or {}).items():
        if (k or u"").strip().lower() == (lv.Name or u"").strip().lower():
            return v
    return CONFIG.get("default_thickness_mm")


def in_list(names, value):
    v = (value or u"").strip().lower()
    return v in [(n or u"").strip().lower() for n in (names or [])]


def base_floor_type():
    try:
        ft = Floor.GetDefaultFloorType(doc, False)
        if ft is not None:
            return ft
    except Exception:
        pass
    try:
        for t in FilteredElementCollector(doc).OfClass(FloorType).ToElements():
            return t
    except Exception:
        pass
    return None


def floor_covers_point(pt_x, pt_y):
    """هل فيه بلاطة موجودة بتغطي النقطة دي؟"""
    for e in instances_of(BuiltInCategory.OST_Floors):
        bb = bbox_xy(e)
        if bb is None:
            continue
        if bb[0] - 0.01 <= pt_x <= bb[2] + 0.01 and bb[1] - 0.01 <= pt_y <= bb[3] + 0.01:
            return e
    return None


# ============================================================================
#  3) الشغل
# ============================================================================
def main():
    apply_inputs()
    LOG.append(u"سكريبت 17 — بلاطات من شبكة المحاور")
    LOG.append(u"=" * 60)

    ft = base_floor_type()
    if ft is None:
        err(u"مفيش Floor Type في المشروع - اعمل نوع بلاطة الأول.")
        return u"\n".join(LOG)
    info(u"نوع البلاطة الأساسي: {}".format(ft.Name))

    infos = grid_infos()
    gx, gy = split_grids(infos, CONFIG.get("grid_x_names"), CONFIG.get("grid_y_names"))
    if len(gx) < 2 or len(gy) < 2:
        err(u"محتاج محورين على الأقل في كل اتجاه عشان تتكوّن بحور. "
            u"لقيت: X={} , Y={}".format(len(gx), len(gy)))
        return u"\n".join(LOG)

    levels = levels_in_use(CONFIG.get("levels"))
    if not levels and CONFIG.get("thickness_by_level"):
        levels = [level_named(n) for n in CONFIG["thickness_by_level"].keys()]
        levels = [l for l in levels if l is not None]
    if not levels:
        err(u"مفيش مناسيب للتشغيل عليها.")
        return u"\n".join(LOG)

    # أنواع البلاطات حسب السماكة
    types = {}
    for lv in levels:
        t = thickness_for_level(lv)
        if t is None:
            warn(u"منسوب {} من غير سماكة - هيتخطى.".format(lv.Name))
            continue
        key = int(t)
        if key not in types:
            nm = u"SLAB {}".format(key)
            types[key] = ensure_type(ft, nm, [(T_PARAMS, F(key))])
            if types[key] is not None and (types[key].Name or u"") == (ft.Name or u""):
                warn(u"سماكة النوع {} مش اتظبطت من السكريبت - ظبطها من Type Properties.".format(nm))
    ok(u"أنواع البلاطات: {}".format(len(types)))

    rows = []
    _tr = Transaction(doc, u"STRUCTRA")
    _tr.Start()
    try:
        for lv in levels:
            t = thickness_for_level(lv)
            if t is None:
                continue
            tsym = types.get(int(t))
            if tsym is None:
                continue
            z = lv.ProjectElevation - F(CONFIG.get("slab_offset_mm") or 0.0)
            made = skipped = failed = 0
            for j in range(len(gx) - 1):
                for i in range(len(gy) - 1):
                    bay = u"{}-{}".format(gx[j]["name"], gy[i]["name"])
                    if in_list(CONFIG.get("skip_bays"), bay):
                        skipped += 1
                        continue
                    x0, x1 = gy[i]["coord"], gy[i + 1]["coord"]
                    y0, y1 = gx[j]["coord"], gx[j + 1]["coord"]
                    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
                    if floor_covers_point(cx, cy) is not None:
                        skipped += 1
                        continue
                    try:
                        lp = loop_rect(x0, y0, x1, y1, z)
                        loops = List[CurveLoop]()
                        loops.Add(lp)
                        fl = Floor.Create(doc, loops, tsym.Id, lv.Id)
                        set_num(fl, [u"Structural", u"إنشائي"], 1)
                        set_txt(fl, [u"Mark", u"العلامة"], u"{}-{}".format(
                            CONFIG.get("mark_prefix") or u"S", bay))
                        made += 1
                    except Exception as ex:
                        failed += 1
                        if failed <= 5:
                            err(u"فشل بلاطة البحر {} على {}: {}".format(bay, lv.Name, _s(ex)))
            rows.append([lv.Name, u"{}".format(int(t)), str(made), str(skipped), str(failed)])
        _tr.Commit()
    except Exception:
        if _tr.HasStarted():
            _tr.RollBack()
        raise

    LOG.append(u"")
    LOG.append(table(rows, [u"المنسوب", u"السماكة (مم)", u"اتعمل", u"اتخطى", u"فشل"]))
    LOG.append(u"")
    total = sum([int(r[2]) for r in rows]) if rows else 0
    ok(u"إجمالي البلاطات: {}".format(total))
    info(u"كل بلاطة اتاخدت كبحر لوحده (أسهل في التسليح والحصر). "
         u"لو عايز بلاطة واحدة على كل المسقط، ادمجهم بـ Modify > Join أو غيّر "
         u"CONFIG وتشيل المحاور الداخلية من grid_x_names / grid_y_names.")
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
