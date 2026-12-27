# -*- coding: utf-8 -*-
# ============================================================================
#  سكريبت 16 — كمرات من شبكة المحاور
#  Revit 2023  +  Dynamo 2.13 (IronPython2 أو CPython3)
# ----------------------------------------------------------------------------
#  خطوات التشغيل (3 خطوات):
#    1) افتح ريفيت 2023 -> Manage > Dynamo > New
#    2) اسحب نود Python Script، الزق الكود كله جوه، وخلي Engine = IronPython2
#    3) دوس Run وشوف تقرير OUT
# ----------------------------------------------------------------------------
#  ملاحظات:
#   - السكريبت بيقرا من الموديل نفسه: المحاور (Grids) والمناسيب (Levels)
#     والعائلات المحمّلة. مش محتاج أي مدخلات من بره.
#   - كل المقاسات والاختيارات في CONFIG تحت - عدّلها على مشروعك.
#   - مفيش رقم مخترع: أي مقاس مش متحدد في CONFIG بيطلع تحذير في التقرير.
#  بيرسم كمرة بين كل عمودين متتاليين على كل محور، على المناسيب المطلوبة،
#  بمقاسات من CONFIG. الكمرات عائلات (Structural Framing) ومربوطة بالمنسوب.
# ============================================================================

import clr
clr.AddReference('RevitAPI')
clr.AddReference('RevitAPIUI')
clr.AddReference('RevitServices')

import math
import traceback

import Autodesk.Revit.DB
import Autodesk.Revit.DB.Architecture
import Autodesk.Revit.DB.Structure
from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from RevitServices.Persistence import DocumentManager
from RevitServices.Transactions import TransactionManager

from System.Collections.Generic import List

doc = DocumentManager.Instance.CurrentDBDocument
uidoc = DocumentManager.Instance.CurrentUIDocument

LOG = []


# ============================================================================
#  الجزء المشترك  -  قراءة الموديل (محاور / مناسيب / عائلات) ووحدات القياس
#  نفس الجزء موجود في كل سكريبتات النمذجة، فمفيش ملفات تانية تتنسخ معاهم.
# ============================================================================

MM_PER_FT = 304.8          # ريفيت شغال بالقدم جوّه، وإحنا بنحسب بالمليمتر


# ---------------------------------------------------------------------------
#  علامة STRUCTRA على الحديد  -  عشان إعادة التشغيل ميتكررش الحديد
# ---------------------------------------------------------------------------
STRUCTRA_PREFIX = u"STRUCTRA-"

_BEND_DONE = {}


def structra_mark(host):
    try:
        return u"{}{}".format(STRUCTRA_PREFIX, host.Id.IntegerValue)
    except Exception:
        return STRUCTRA_PREFIX + u"?"


def existing_structra_rebar(host):
    """عدد الأسياخ اللي STRUCTRA رسمها على العنصر ده قبل كده."""
    try:
        hd = RebarHostData.GetRebarHostData(host)
        if hd is None:
            return 0
        n = 0
        for rb in hd.GetRebarsInHost():
            try:
                c = rb.LookupParameter(u"Comments")
                if c is not None and (c.AsString() or u"").startswith(STRUCTRA_PREFIX):
                    n += 1
            except Exception:
                pass
        return n
    except Exception:
        return 0


def skip_if_done(host):
    n = existing_structra_rebar(host)
    if n > 0:
        info(u"العنصر {} عليه {} سيخ من STRUCTRA بالفعل - اتخطى (مفيش تكرار).".format(
            _s(getattr(host, "Id", u"?")), n))
        return True
    return False


def inp(idx, default):
    """مدخلات نود دينامو (Is Input): لو المستخدم وصّل قيمة، بتغلب CONFIG."""
    try:
        v = IN[idx]
    except Exception:
        return default
    return default if v is None else v


def apply_inputs():
    for key, idx in (CONFIG.get("dynamo_inputs") or {}).items():
        v = inp(idx, None)
        if v is not None:
            CONFIG[key] = v

def F(v):
    """مليمتر -> قدم (وحدة ريفيت الداخلية)."""
    return float(v) / MM_PER_FT


def MM(ft):
    """قدم -> مليمتر."""
    return float(ft) * MM_PER_FT


def fmt(v, d=0):
    try:
        return (u"%." + str(d) + u"f") % float(v)
    except Exception:
        return u"?"


def _s(v):
    try:
        return u"%s" % (v,)
    except Exception:
        return u"?"


def ok(m):
    LOG.append(u"[تم] " + m)


def info(m):
    LOG.append(u"[ملاحظة] " + m)


def warn(m):
    LOG.append(u"[تحذير] " + m)


def err(m):
    LOG.append(u"[خطأ] " + m)


# ---------------------------------------------------------------------------
#  البارامترات
# ---------------------------------------------------------------------------
def get_param(el, names):
    for n in names:
        try:
            p = el.LookupParameter(n)
        except Exception:
            p = None
        if p is not None:
            return p
    return None


def set_num(el, names, value_ft):
    """يحاول يكتب رقم (بالقدم الداخلية) في أول بارامتر موجود من الأسماء."""
    p = get_param(el, names)
    if p is None:
        return False
    try:
        if p.StorageType.ToString() == "Integer":
            p.Set(int(round(value_ft)))
        else:
            p.Set(float(value_ft))
        return True
    except Exception:
        return False


def set_txt(el, names, value):
    p = get_param(el, names)
    if p is None:
        return False
    try:
        p.Set(value)
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
#  المناسيب
# ---------------------------------------------------------------------------
def all_levels():
    out = []
    try:
        for lv in FilteredElementCollector(doc).OfClass(Level).ToElements():
            out.append(lv)
    except Exception as ex:
        err(u"مش قادر أقرا المناسيب: " + _s(ex))
    out.sort(key=lambda l: l.ProjectElevation)
    return out


def level_named(name):
    if name is None:
        return None
    want = (name or u"").strip().lower()
    for lv in all_levels():
        if (lv.Name or u"").strip().lower() == want:
            return lv
    return None


def level_table():
    """جدول المناسيب: الاسم / المنسوب بالمتر / ارتفاع الدور."""
    rows = []
    prev = None
    for lv in all_levels():
        z = MM(lv.ProjectElevation) / 1000.0
        h = u"-" if prev is None else fmt(z - prev, 2)
        rows.append([(lv.Name or u"?"), fmt(z, 2), h])
        prev = z
    return rows


# ---------------------------------------------------------------------------
#  المحاور (Grids)
# ---------------------------------------------------------------------------
def grid_infos():
    """كل محور: الاسم، الاتجاه، الطول، وهل هو محور X ولا Y.

    محور X = المحور اللي ماشي في اتجاه X (خط أفقي في المسقط) وبيتحدد بـ Y ثابت.
    محور Y = المحور اللي ماشي في اتجاه Y (خط رأسي في المسقط) وبيتحدد بـ X ثابت.
    """
    res = []
    try:
        grids = list(FilteredElementCollector(doc).OfClass(Grid).ToElements())
    except Exception as ex:
        err(u"مش قادر أقرا المحاور: " + _s(ex))
        return res
    for g in grids:
        try:
            c = g.Curve
            if c is None:
                warn(u"محور {} من غير Curve - اتجاهل".format(g.Name))
                continue
            p0 = c.GetEndPoint(0)
            p1 = c.GetEndPoint(1)
            dx = p1.X - p0.X
            dy = p1.Y - p0.Y
            L = math.sqrt(dx * dx + dy * dy)
            if L < 1e-6:
                warn(u"محور {} طوله صفر - اتجاهل".format(g.Name))
                continue
            is_x = abs(dx) >= abs(dy)
            res.append({
                "grid": g,
                "name": (g.Name or u"").strip(),
                "p0": p0, "p1": p1,
                "dir": (dx / L, dy / L),
                "len": L,
                "is_x": is_x,
                "coord": (p0.Y if is_x else p0.X),
                "curved": (c.__class__.__name__.lower().find("line") < 0),
            })
        except Exception as ex:
            err(u"محور {} فيه مشكلة: {}".format(_s(getattr(g, "Name", u"?")), _s(ex)))
    return res


def split_grids(infos, names_x, names_y):
    """يفصل المحاور لمجموعتين. لو المستخدم كتب أسماء، بيمشي عليها."""
    gx, gy = [], []
    if names_x:
        want = [n.strip().lower() for n in names_x]
        gx = [g for g in infos if g["name"].lower() in want]
        miss = [n for n in names_x if n.strip().lower() not in [g["name"].lower() for g in infos]]
        for m in miss:
            warn(u"محور مكتوب في CONFIG ومش موجود في الموديل: " + _s(m))
    if names_y:
        want = [n.strip().lower() for n in names_y]
        gy = [g for g in infos if g["name"].lower() in want]
        miss = [n for n in names_y if n.strip().lower() not in [g["name"].lower() for g in infos]]
        for m in miss:
            warn(u"محور مكتوب في CONFIG ومش موجود في الموديل: " + _s(m))
    if not gx:
        gx = [g for g in infos if g["is_x"]]
    if not gy:
        gy = [g for g in infos if not g["is_x"]]
    gx.sort(key=lambda g: g["coord"])
    gy.sort(key=lambda g: g["coord"])
    return gx, gy


def line_intersect(a, b):
    """تقاطع محورين في المسقط (بيرجع (x, y) أو None)."""
    x1, y1 = a["p0"].X, a["p0"].Y
    dx1, dy1 = a["dir"]
    x2, y2 = b["p0"].X, b["p0"].Y
    dx2, dy2 = b["dir"]
    den = dx1 * dy2 - dy1 * dx2
    if abs(den) < 1e-9:
        return None
    t = ((x2 - x1) * dy2 - (y2 - y1) * dx2) / den
    return (x1 + dx1 * t, y1 + dy1 * t)


def spacings(coords_mm):
    """مسافات متتالية بين إحداثيات مرتبة (بالمليمتر)."""
    out = []
    for i in range(1, len(coords_mm)):
        out.append(coords_mm[i] - coords_mm[i - 1])
    return out


# ---------------------------------------------------------------------------
#  العائلات والأنواع
# ---------------------------------------------------------------------------
def symbols_of(bic):
    out = []
    try:
        col = FilteredElementCollector(doc).OfClass(FamilySymbol)
        for s in col.ToElements():
            try:
                if s.Category is not None and s.Category.Id.IntegerValue == int(bic.value__):
                    out.append(s)
            except Exception:
                pass
    except Exception as ex:
        err(u"مش قادر أقرا عائلات الفئة {}: {}".format(_s(bic), _s(ex)))
    return out


def pick_symbol(bic, prefer):
    """يختار أول نوع عائلة موجود، وبيدوّر بالأسماء المفضلة الأول."""
    syms = symbols_of(bic)
    if not syms:
        return None
    for want in (prefer or []):
        w = (want or u"").strip().lower()
        for s in syms:
            try:
                if (s.Name or u"").strip().lower() == w:
                    return s
                if (s.Family.Name or u"").strip().lower() == w:
                    return s
            except Exception:
                pass
    return syms[0]


def family_symbols_of(fam):
    out = []
    try:
        for sid in fam.GetFamilySymbolIds():
            e = doc.GetElement(sid)
            if e is not None:
                out.append(e)
    except Exception:
        pass
    return out


def ensure_type(base, name, pairs):
    """يرجع نوع بنفس الاسم في نفس العائلة، ولو مش موجود يعمل نسخة ويظبط مقاساتها.

    pairs = [([أسماء البارامتر المحتملة], القيمة بالقدم), ...]
    """
    if base is None:
        return None
    try:
        fam = base.Family
    except Exception:
        fam = None
    if fam is not None:
        for s in family_symbols_of(fam):
            try:
                if (s.Name or u"").strip() == name:
                    return s
            except Exception:
                pass
    else:
        # أنواع مش عائلات (FloorType / StairsType): بندور في نفس الكلاس
        try:
            for s in FilteredElementCollector(doc).OfClass(base.__class__).ToElements():
                if (s.Name or u"").strip() == name:
                    return s
        except Exception:
            pass
    new_sym = None
    try:
        new_sym = base.Duplicate(name)
    except Exception as ex:
        warn(u"مش قادر أعمل نوع جديد باسم {} ({}). هستخدم النوع الحالي.".format(_s(name), _s(ex)))
        return base
    done = []
    for names, val in pairs:
        if set_num(new_sym, names, val):
            done.append(names[0])
    if len(done) < len(pairs):
        warn(u"النوع {}: مش كل المقاسات اتظبطت - اللي اتظبط: {}".format(
            _s(name), u", ".join(done) if done else u"ولا حاجة"))
    return new_sym


def activate(sym):
    try:
        if not sym.IsActive:
            sym.Activate()
            doc.Regenerate()
        return True
    except Exception:
        try:
            sym.Activate()
            return True
        except Exception as ex:
            err(u"مش قادر أشغّل النوع {}: {}".format(_s(getattr(sym, "Name", u"?")), _s(ex)))
            return False


# ---------------------------------------------------------------------------
#  العناصر الموجودة
# ---------------------------------------------------------------------------
def instances_of(bic):
    out = []
    try:
        for e in FilteredElementCollector(doc).OfCategory(bic).WhereElementIsNotElementType().ToElements():
            out.append(e)
    except Exception:
        pass
    return out


def point_of(el):
    try:
        loc = el.Location
        if loc is None:
            return None
        return loc.Point
    except Exception:
        return None


def has_instance_at(bic, x, y, tol_ft=None):
    """هل فيه عنصر من نفس الفئة في نفس النقطة؟ (عشان ميتكررش لو شغّلت مرتين)"""
    if tol_ft is None:
        tol_ft = F(5)
    for e in instances_of(bic):
        p = point_of(e)
        if p is None:
            continue
        if abs(p.X - x) <= tol_ft and abs(p.Y - y) <= tol_ft:
            return e
    return None


def bbox_xy(el):
    try:
        bb = el.get_BoundingBox(None)
        if bb is None:
            return None
        return (min(bb.Min.X, bb.Max.X), min(bb.Min.Y, bb.Max.Y),
                max(bb.Min.X, bb.Max.X), max(bb.Min.Y, bb.Max.Y))
    except Exception:
        return None


# ---------------------------------------------------------------------------
#  الهندسة
# ---------------------------------------------------------------------------
def loop_rect(x0, y0, x1, y1, z):
    """CurveLoop مستطيل أفقي (بالقدم الداخلية)."""
    a = XYZ(x0, y0, z)
    b = XYZ(x1, y0, z)
    c = XYZ(x1, y1, z)
    d = XYZ(x0, y1, z)
    lp = CurveLoop()
    lp.Append(Line.CreateBound(a, b))
    lp.Append(Line.CreateBound(b, c))
    lp.Append(Line.CreateBound(c, d))
    lp.Append(Line.CreateBound(d, a))
    return lp


def array_rect(x0, y0, x1, y1, z):
    """CurveArray مستطيل (للفتحات في البلاطات)."""
    a = XYZ(x0, y0, z)
    b = XYZ(x1, y0, z)
    c = XYZ(x1, y1, z)
    d = XYZ(x0, y1, z)
    ca = CurveArray()
    ca.Append(Line.CreateBound(a, b))
    ca.Append(Line.CreateBound(b, c))
    ca.Append(Line.CreateBound(c, d))
    ca.Append(Line.CreateBound(d, a))
    return ca


def table(rows, headers):
    """جدول نصي مرتب للتقرير."""
    if not rows:
        return u"(فاضي)"
    all_rows = [headers] + rows
    w = []
    for i in range(len(headers)):
        w.append(max([len(_s(r[i])) for r in all_rows]))
    lines = []
    for idx, r in enumerate(all_rows):
        cells = []
        for i in range(len(headers)):
            cells.append(_s(r[i]).ljust(w[i]))
        lines.append(u"  ".join(cells))
        if idx == 0:
            lines.append(u"  ".join([u"-" * w[i] for i in range(len(headers))]))
    return u"\n".join(lines)


def levels_in_use(cfg_levels):
    """يرجع ليست المناسيب المطلوبة، ولو CONFIG فاضي بيرجع كل المناسيب."""
    out = []
    if cfg_levels:
        for n in cfg_levels:
            lv = level_named(n)
            if lv is None:
                err(u"المنسوب اللي في CONFIG مش موجود في الموديل: " + _s(n))
            else:
                out.append(lv)
    else:
        out = all_levels()
    return out


# ============================================================================
#  1) الإعدادات
# ============================================================================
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

    TransactionManager.Instance.EnsureInTransaction(doc)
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
    finally:
        TransactionManager.Instance.TransactionTaskDone()

    LOG.append(u"")
    LOG.append(table(rows, [u"المنسوب", u"المقاس", u"اتعمل", u"اتخطى", u"فشل"]))
    LOG.append(u"")
    total = sum([int(r[2]) for r in rows]) if rows else 0
    ok(u"إجمالي الكمرات اللي اتعملت: {}".format(total))
    info(u"الكمرات مرسومة بين مراكز الأعمدة (Line to Line). لو عايز الكمرة توقف على وش العمود، "
         u"استخدم Join/Trim في ريفيت أو عدّل في العائلة.")
    return u"\n".join(LOG)


OUT = main()
