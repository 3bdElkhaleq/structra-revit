# -*- coding: utf-8 -*-
# ============================================================================
#  سكريبت 14 — ضبط المناسيب والأدوار + قراءة المحاور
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
#  بيضيف المناسيب الناقصة، بيعمل مسقط لكل منسوب، وبيقرا شبكة المحاور
#  وبيطلعلك المسافات وعدد البحور اللي السكريبتات التانية بتحتاجها.
#  من غير أي تعديل في عناصر موجودة (إلا لو ظبطت adjust_existing_elevations).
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
                if g is not None and g.Id.IntegerValue == level.Id.IntegerValue:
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
        TransactionManager.Instance.EnsureInTransaction(doc)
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
        finally:
            TransactionManager.Instance.TransactionTaskDone()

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

    TransactionManager.Instance.EnsureInTransaction(doc)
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
    finally:
        TransactionManager.Instance.TransactionTaskDone()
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


OUT = main()
