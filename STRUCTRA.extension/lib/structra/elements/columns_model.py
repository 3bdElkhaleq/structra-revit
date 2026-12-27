# -*- coding: utf-8 -*-
# ============================================================================
#  أعمدة من المحاور
#  محرك STRUCTRA — اتولد من 15_columns_from_grid.py (نفس المنطق، من غير هيدر دينامو).
#  بينادي عليه من زرار الإضافة: run(doc, uidoc, overrides)
# ============================================================================


import Autodesk.Revit.DB
import Autodesk.Revit.DB.Architecture
from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List
from structra.elements import _common
from structra.elements._common import (F, _s, activate, apply_inputs, ensure_type, err, grid_infos, has_instance_at, info, level_named, levels_in_use, line_intersect, ok, pick_symbol, set_txt, split_grids, table, warn)

# globals بتتظبط من run()
doc = None
uidoc = None
LOG = []

CONFIG = {
    "dynamo_inputs": {},
    # ---- عائلة الأعمدة (أول اسم موجود هو اللي هيتستخدم)
    "column_family_pref": [
        u"Concrete-Rectangular-Column",
        u"M_Concrete-Rectangular-Column",
        u"Rectangular Column",
        u"عمود خرسانة",
    ],

    # ---- مقاس العمود (b, h) بالمليمتر لكل منسوب
    #      b = العرض في اتجاه X، h = العمق في اتجاه Y
    "size_by_level": {
        # u"Ground Floor": (300, 600),
        # u"First Floor":  (300, 500),
    },
    "default_size_mm": (300, 500),

    # ---- المناسيب اللي هيتحط عليها أعمدة (فاضي = كل اللي في size_by_level،
    #      ولو ده كمان فاضي = كل مناسيب الموديل)
    "levels": [],

    # ---- المحاور (فاضي = تلقائي حسب اتجاه المحور)
    "grid_x_names": [],
    "grid_y_names": [],

    # ---- استثناءات
    "skip_intersections": [],      # مثال: [u"A-1", u"D-5"]  (محور X - محور Y)
    "rotate_intersections": [],    # نفس العمود بس b و h بيتعاكسوا

    # ---- تسمية
    "mark_prefix": u"C",
    "base_offset_mm": 0.0,         # إزاحة قاعدة العمود تحت/فوق المنسوب
}


# ============================================================================
#  2) مساعدات
# ============================================================================
B_PARAMS = [u"b", u"Width", u"عرض", u"B", u"Section Width"]
H_PARAMS = [u"h", u"Depth", u"Height", u"عمق", u"ارتفاع", u"H", u"Section Height"]


def size_for_level(lv):
    sizes = CONFIG.get("size_by_level") or {}
    for k, v in sizes.items():
        if (k or u"").strip().lower() == (lv.Name or u"").strip().lower():
            return v
    return CONFIG.get("default_size_mm")


def label(gx, gy):
    return u"{}-{}".format(gx["name"], gy["name"])


def in_list(names, value):
    v = (value or u"").strip().lower()
    return v in [(n or u"").strip().lower() for n in (names or [])]


# ============================================================================
#  3) الشغل
# ============================================================================
def main():
    apply_inputs()
    LOG.append(u"سكريبت 15 — أعمدة من شبكة المحاور")
    LOG.append(u"=" * 60)

    sym = pick_symbol(BuiltInCategory.OST_StructuralColumns, CONFIG.get("column_family_pref"))
    if sym is None:
        err(u"مفيش أي عائلة أعمدة إنشائية في المشروع.")
        err(u"الحل: Insert > Load Family > Structural Columns > Concrete > "
            u"Concrete-Rectangular-Column.rfa، وبعدها شغّل السكريبت تاني.")
        return u"\n".join(LOG)
    info(u"عائلة الأعمدة المستخدمة: {} / {}".format(sym.Family.Name, sym.Name))

    infos = grid_infos()
    gx, gy = split_grids(infos, CONFIG.get("grid_x_names"), CONFIG.get("grid_y_names"))
    if not gx or not gy:
        err(u"محتاج محاور في الاتجاهين. اللي لقيتهم: X={} , Y={}".format(len(gx), len(gy)))
        return u"\n".join(LOG)
    info(u"محاور: {} في اتجاه X و {} في اتجاه Y".format(len(gx), len(gy)))

    levels = levels_in_use(CONFIG.get("levels"))
    if not levels and CONFIG.get("size_by_level"):
        levels = [level_named(n) for n in CONFIG["size_by_level"].keys()]
        levels = [l for l in levels if l is not None]
    if not levels:
        err(u"مفيش مناسيب للتشغيل عليها.")
        return u"\n".join(LOG)

    # الأنواع مرة واحدة لكل مقاس
    types = {}
    for lv in levels:
        sz = size_for_level(lv)
        if sz is None:
            warn(u"منسوب {} من غير مقاس - هيتخطى.".format(lv.Name))
            continue
        for (b, h) in [tuple(sz), (sz[1], sz[0])]:
            key = (int(b), int(h))
            if key not in types:
                nm = u"COL {}x{}".format(int(b), int(h))
                types[key] = ensure_type(sym, nm, [(B_PARAMS, F(b)), (H_PARAMS, F(h))])
    ok(u"أنواع الأعمدة المتاحة: {}".format(len(types)))

    rows = []
    total = 0
    _tr = Transaction(doc, u"STRUCTRA")
    _tr.Start()
    try:
        for lv in levels:
            sz = size_for_level(lv)
            if sz is None:
                continue
            made = 0
            skipped = 0
            failed = 0
            z = lv.ProjectElevation + F(CONFIG.get("base_offset_mm") or 0.0)
            for gyy in gy:
                for gxx in gx:
                    lb = label(gxx, gyy)
                    if in_list(CONFIG.get("skip_intersections"), lb):
                        skipped += 1
                        continue
                    p = line_intersect(gxx, gyy)
                    if p is None:
                        failed += 1
                        continue
                    if has_instance_at(BuiltInCategory.OST_StructuralColumns, p[0], p[1]) is not None:
                        skipped += 1
                        continue
                    b, h = int(sz[0]), int(sz[1])
                    if in_list(CONFIG.get("rotate_intersections"), lb):
                        b, h = h, b
                    tsym = types.get((b, h)) or types.get((int(sz[0]), int(sz[1])))
                    if tsym is None:
                        warn(u"مفيش نوع للمقاس {}x{} - العمود {} اتجاهل".format(b, h, lb))
                        failed += 1
                        continue
                    if not activate(tsym):
                        failed += 1
                        continue
                    try:
                        pt = XYZ(p[0], p[1], z)
                        col = doc.Create.NewFamilyInstance(pt, tsym, lv, StructuralType.Column)
                        set_txt(col, [u"Mark", u"العلامة"], u"{}-{}-{}".format(
                            CONFIG.get("mark_prefix") or u"C", lb, (lv.Name or u"")[:6]))
                        made += 1
                    except Exception as ex:
                        err(u"فشل إنشاء عمود {} على {}: {}".format(lb, lv.Name, _s(ex)))
                        failed += 1
            total += made
            rows.append([lv.Name, u"{}x{}".format(int(sz[0]), int(sz[1])),
                         str(made), str(skipped), str(failed)])
        _tr.Commit()
    except Exception:
        if _tr.HasStarted():
            _tr.RollBack()
        raise

    LOG.append(u"")
    LOG.append(table(rows, [u"المنسوب", u"المقاس", u"اتعمل", u"اتخطى", u"فشل"]))
    LOG.append(u"")
    ok(u"إجمالي الأعمدة اللي اتعملت: {}".format(total))
    if total == 0:
        info(u"لو ده مش متوقع: راجع أسماء المحاور والمناسيب فوق، أو إن الأعمدة موجودة بالفعل.")
    info(u"ارتفاع العمود وعلويته بيتحددوا من بارامترات العائلة (Top Level / Top Offset) - راجعهم بعد التشغيل.")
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
