# -*- coding: utf-8 -*-
# ============================================================================
#  سكريبت 19 — فتحات (Openings) في البلاطات والحيطان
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
#  بيعمل فتحات كعناصر Opening حقيقية: في بلاطة، في حيطة (باب/شباك)،
#  أو شافت بين منسوبين. كل فتحة بتتحدد في CONFIG بتقاطع محاور أو بإحداثيات.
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
                if lid is not None and lid.IntegerValue != level.Id.IntegerValue:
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
    TransactionManager.Instance.EnsureInTransaction(doc)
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
    finally:
        TransactionManager.Instance.TransactionTaskDone()

    LOG.append(u"")
    LOG.append(table(rows, [u"الفتحة", u"النوع", u"النتيجة"]))
    LOG.append(u"")
    n_ok = len([r for r in rows if r[2] == u"تم"])
    ok(u"فتحات اتعملت: {} من {}".format(n_ok, len(rows)))
    info(u"الفتحات دي عناصر Opening حقيقية - بتعمل قطع في العنصر المضيف وبتظهر في "
         u"الجداول وفي الرندر، ومش بتتشال مع الحديد.")
    return u"\n".join(LOG)


OUT = main()
