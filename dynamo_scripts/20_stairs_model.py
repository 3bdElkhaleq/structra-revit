# -*- coding: utf-8 -*-
# ============================================================================
#  سكريبت 20 — السلم كعنصر نمذجة (Stairs + Runs + Landing)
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
#  بيعمل سلم حقيقي (Stairs element) بين منسوبين: دروة أو دروتين ببسطة،
#  بعدد قوائم وارتفاع قائمة محسوب من ارتفاع الدور والحد الأقصى في CONFIG.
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


OUT = main()
