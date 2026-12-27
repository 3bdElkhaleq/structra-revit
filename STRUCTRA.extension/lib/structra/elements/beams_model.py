# -*- coding: utf-8 -*-
# ============================================================================
#  كمرات من المحاور
#  محرك STRUCTRA — اتولد من 16_beams_from_grid.py (نفس المنطق، من غير هيدر دينامو).
#  بينادي عليه من زرار الإضافة: run(doc, uidoc, overrides)
# ============================================================================


import Autodesk.Revit.DB
import Autodesk.Revit.DB.Architecture
from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List
from structra.elements import _common
from structra.elements._common import (F, _s, activate, apply_inputs, ensure_type, err, grid_infos, info, instances_of, level_named, levels_in_use, ok, pick_symbol, set_txt, split_grids, table, warn)

# globals بتتظبط من run()
doc = None
uidoc = None
LOG = []

CONFIG = {
    "dynamo_inputs": {},
    "beam_family_pref": [
        u"Concrete-Rectangular Beam",
        u"M_Concrete-Rectangular Beam",
        u"Rectangular Beam",
        u"كمرة خرسانة",
    ],

    # ---- مقاس الكمرة (b العرض, d العمق) بالمليمتر لكل منسوب
    "size_by_level": {
        # u"Ground Floor": (250, 600),
        # u"Roof":         (250, 500),
    },
    "default_size_mm": (250, 600),

    # ---- المناسيب (فاضي = كل اللي في size_by_level، ولو فاضي = كل المناسيب)
    "levels": [],

    # ---- المحاور
    "grid_x_names": [],
    "grid_y_names": [],

    # ---- محاور من غير كمرات (زي محور في نص بحر كبير)
    "skip_axes": [],
    # ---- بحر معيّن من غير كمرة، بالشكل "A-1:A-2"
    "skip_segments": [],

    # ---- أعلى الكمرة تحت المنسوب بكام (مم)
    "top_offset_mm": 0.0,

    "mark_prefix": u"B",
}


# ============================================================================
#  2) مساعدات
# ============================================================================
B_PARAMS = [u"b", u"Width", u"عرض", u"B", u"Section Width"]
D_PARAMS = [u"d", u"Depth", u"Height", u"ارتفاع", u"D", u"Structural Framing Depth"]

_BEAMS = []


def size_for_level(lv):
    for k, v in (CONFIG.get("size_by_level") or {}).items():
        if (k or u"").strip().lower() == (lv.Name or u"").strip().lower():
            return v
    return CONFIG.get("default_size_mm")


def in_list(names, value):
    v = (value or u"").strip().lower()
    return v in [(n or u"").strip().lower() for n in (names or [])]


def beam_exists(x1, y1, x2, y2, tol_ft):
    for e in _BEAMS:
        try:
            c = e.Location.Curve
            a = c.GetEndPoint(0)
            b = c.GetEndPoint(1)
        except Exception:
            continue
        if ((abs(a.X - x1) <= tol_ft and abs(a.Y - y1) <= tol_ft and
             abs(b.X - x2) <= tol_ft and abs(b.Y - y2) <= tol_ft) or
                (abs(a.X - x2) <= tol_ft and abs(a.Y - y2) <= tol_ft and
                 abs(b.X - x1) <= tol_ft and abs(b.Y - y1) <= tol_ft)):
            return e
    return None


def seg_key(n1, n2):
    a, b = (n1 or u"").strip(), (n2 or u"").strip()
    if a > b:
        a, b = b, a
    return u"{}:{}".format(a, b)


def run_line(lv, tsym, fixed_xy, coords, horizontal, z, tol_ft, stats, axis_name):
    """كمرات على محور واحد بين كل عمودين متتاليين.

    coords = [(اسم المحور, الإحداثي), ...] مرتبة.
    """
    for i in range(len(coords) - 1):
        n1, c1 = coords[i]
        n2, c2 = coords[i + 1]
        if in_list(CONFIG.get("skip_segments"), seg_key(axis_name, n1)) or \
                in_list(CONFIG.get("skip_segments"), seg_key(axis_name, n2)):
            stats["skipped"] += 1
            continue
        if horizontal:
            x1, y1, x2, y2 = c1, fixed_xy, c2, fixed_xy
        else:
            x1, y1, x2, y2 = fixed_xy, c1, fixed_xy, c2
        if abs(c2 - c1) < tol_ft:
            continue
        if beam_exists(x1, y1, x2, y2, tol_ft) is not None:
            stats["skipped"] += 1
            continue
        try:
            ln = Line.CreateBound(XYZ(x1, y1, z), XYZ(x2, y2, z))
            bm = doc.Create.NewFamilyInstance(ln, tsym, lv, StructuralType.Beam)
            set_txt(bm, [u"Mark", u"العلامة"], u"{}-{}".format(
                CONFIG.get("mark_prefix") or u"B", axis_name))
            _BEAMS.append(bm)
            stats["made"] += 1
        except Exception as ex:
            stats["failed"] += 1
            if stats["failed"] <= 5:
                err(u"فشل كمرة على المحور {}: {}".format(axis_name, _s(ex)))


# ============================================================================
#  3) الشغل
# ============================================================================
def main():
    apply_inputs()
    LOG.append(u"سكريبت 16 — كمرات من شبكة المحاور")
    LOG.append(u"=" * 60)

    sym = pick_symbol(BuiltInCategory.OST_StructuralFraming, CONFIG.get("beam_family_pref"))
    if sym is None:
        err(u"مفيش أي عائلة كمرات إنشائية في المشروع.")
        err(u"الحل: Load Family > Structural Framing > Concrete > "
            u"Concrete-Rectangular Beam.rfa، وبعدها شغّل السكريبت تاني.")
        return u"\n".join(LOG)
    info(u"عائلة الكمرات المستخدمة: {} / {}".format(sym.Family.Name, sym.Name))

    infos = grid_infos()
    gx, gy = split_grids(infos, CONFIG.get("grid_x_names"), CONFIG.get("grid_y_names"))
    if not gx or not gy:
        err(u"محتاج محاور في الاتجاهين. لقيت: X={} , Y={}".format(len(gx), len(gy)))
        return u"\n".join(LOG)

    levels = levels_in_use(CONFIG.get("levels"))
    if not levels and CONFIG.get("size_by_level"):
        levels = [level_named(n) for n in CONFIG["size_by_level"].keys()]
        levels = [l for l in levels if l is not None]
    if not levels:
        err(u"مفيش مناسيب للتشغيل عليها.")
        return u"\n".join(LOG)

    # أنواع الكمرات
    types = {}
    for lv in levels:
        sz = size_for_level(lv)
        if sz is None:
            warn(u"منسوب {} من غير مقاس كمرة - هيتخطى.".format(lv.Name))
            continue
        key = (int(sz[0]), int(sz[1]))
        if key not in types:
            types[key] = ensure_type(sym, u"BM {}x{}".format(key[0], key[1]),
                                     [(B_PARAMS, F(key[0])), (D_PARAMS, F(key[1]))])
    ok(u"أنواع الكمرات: {}".format(len(types)))

    xs = [(g["name"], g["coord"]) for g in gy]
    ys = [(g["name"], g["coord"]) for g in gx]
    tol_ft = F(20)

    # الكمرات الموجودة في الموديل (عشان ميتكررش)
    try:
        _BEAMS.extend(instances_of(BuiltInCategory.OST_StructuralFraming))
    except Exception:
        pass
    info(u"كمرات موجودة بالفعل في الموديل: {}".format(len(_BEAMS)))
    rows = []

    _tr = Transaction(doc, u"STRUCTRA")

    _tr.Start()
    try:
        for lv in levels:
            sz = size_for_level(lv)
            if sz is None:
                continue
            tsym = types.get((int(sz[0]), int(sz[1])))
            if tsym is None:
                continue
            if not activate(tsym):
                continue
            z = lv.ProjectElevation - F(CONFIG.get("top_offset_mm") or 0.0)
            stats = {"made": 0, "skipped": 0, "failed": 0}

            # كمرات في اتجاه X (على محاور X، بين محاور Y)
            for g in gx:
                if in_list(CONFIG.get("skip_axes"), g["name"]):
                    continue
                if in_list(CONFIG.get("skip_axes"), u"X:" + g["name"]):
                    continue
                run_line(lv, tsym, g["coord"], xs, True, z, tol_ft, stats, g["name"])

            # كمرات في اتجاه Y (على محاور Y، بين محاور X)
            for g in gy:
                if in_list(CONFIG.get("skip_axes"), g["name"]):
                    continue
                if in_list(CONFIG.get("skip_axes"), u"Y:" + g["name"]):
                    continue
                run_line(lv, tsym, g["coord"], ys, False, z, tol_ft, stats, g["name"])

            rows.append([lv.Name, u"{}x{}".format(int(sz[0]), int(sz[1])),
                         str(stats["made"]), str(stats["skipped"]), str(stats["failed"])])
        _tr.Commit()
    except Exception:
        if _tr.HasStarted():
            _tr.RollBack()
        raise

    LOG.append(u"")
    LOG.append(table(rows, [u"المنسوب", u"المقاس", u"اتعمل", u"اتخطى", u"فشل"]))
    LOG.append(u"")
    total = sum([int(r[2]) for r in rows]) if rows else 0
    ok(u"إجمالي الكمرات اللي اتعملت: {}".format(total))
    info(u"الكمرات مرسومة بين مراكز الأعمدة (Line to Line). لو عايز الكمرة توقف على وش العمود، "
         u"استخدم Join/Trim في ريفيت أو عدّل في العائلة.")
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
