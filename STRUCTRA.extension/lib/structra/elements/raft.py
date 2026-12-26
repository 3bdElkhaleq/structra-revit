# -*- coding: utf-8 -*-
# ============================================================================
#  تسليح اللبشة
#  محرك STRUCTRA — اتولد من 08_raft_rebar.py (نفس المنطق، من غير هيدر دينامو).
#  بينادي عليه من زرار الإضافة: run(doc, uidoc, overrides)
# ============================================================================

import math
import re
import traceback

import Autodesk.Revit.DB
import Autodesk.Revit.DB.Architecture
import Autodesk.Revit.DB.Structure
from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List

# توافق IronPython2 / CPython3: unicode مش موجودة في بايثون 3
try:
    unicode
except NameError:
    unicode = str

# globals بتتظبط من run()
doc = None
uidoc = None
LOG = []

CONFIG = {
    # ---- الغطاء: جدول (4-13) - PDF 75 / مطبوعة 74
    "exposure_class": "II",       # I/II/III/IV  (⚠ "II" اختياري مني)
    "fcu_n_mm2": None,            # None = يقراها من العنصر / اسم المادة
    "cover_override_mm": None,

    # ---- الانحناءات: بند (3-3) - PDF 13 / مطبوعة 12
    "steel_type": "hss",
    "bend_factor_mild": 4.0,
    "bend_factor_hss_le25": 6.0,
    "bend_factor_hss_gt25": 8.0,
    "hook_extension_s_mm": None,   # جدول 3-2 مش في الدليل كأرقام

    # ---- التراكب: بند (4-3) - PDF 15 / مطبوعة 14
    "lap_factor_ribbed": 1.70,
    "lap_min_ribbed_mm": 200.0,
    "lap_factor_plain": 1.50,
    "lap_min_plain_mm": 150.0,
    "bar_surface": "ribbed",
    "ld_mm": None,                 # Ld مش في الدليل (الكود 1-5-2-4)

    # ---- هندسة الشبكات
    "bottom_outer_layer": "X",     # الشبكة الأقرب لسطح الخرسانة السفلي
    "top_outer_layer": "Y",        # الشبكة الأقرب لسطح الخرسانة العلوي
    "max_bar_spacing_mm": None,    # تصميمي، None = بلا فحص
    "report_rounding_mm": 5.0,
    #      عرض شريط العمود (column strip) حول كل عمود - مش في الدليل -> None
    #      لو None: الشرايط العلوية مااتعملتش والسكريبت بيقولك.
    "column_strip_width_mm": None,
    #      هل يدوّر على الأعمدة ويقول عددهم (لتسليح الثقب)؟
    "detect_columns": True,

    # ---- أسماء البارامترات
    "params": {
        "mark": [u"Mark", u"علامة", u"العلامة", u"Type Mark", u"رقم اللبشة",
                 u"رقم البلاطة"],
        "bottom_x": [u"Raft Bottom Bars X", u"Bottom Bars X", u"تسليح سفلي X",
                     u"السفلي X", u"Bottom X", u"سفلي في اتجاه X"],
        "bottom_y": [u"Bottom Bars Y", u"تسليح سفلي Y", u"السفلي Y", u"Bottom Y",
                     u"سفلي في اتجاه Y"],
        "top_x": [u"Raft Top Bars X", u"Top Bars X", u"تسليح علوي X", u"العلوي X",
                  u"Top X"],
        "top_y": [u"Top Bars Y", u"تسليح علوي Y", u"العلوي Y", u"Top Y"],
        # شرايط فوق الأعمدة (لو الشيت بيفرّقها)
        "strip_x": [u"Top Bars X Column Strip", u"شرايط علوي X", u"علوي شرايط X",
                    u"Column Strip X", u"Top Strip X"],
        "strip_y": [u"Top Bars Y Column Strip", u"شرايط علوي Y", u"علوي شرايط Y",
                    u"Column Strip Y", u"Top Strip Y"],
    },
}

COVER_TABLE = {   # جدول 4-13
    ("I",   False): 25.0, ("I",   True): 20.0,
    ("II",  False): 30.0, ("II",  True): 25.0,
    ("III", False): 35.0, ("III", True): 30.0,
    ("IV",  False): 45.0, ("IV", True): 40.0,
}

STEEL_DENSITY = 7850.0


# ============================================================================
#  2) أدوات
# ============================================================================

def ok(m):   LOG.append(u"[تم] " + m)
def info(m): LOG.append(u"[ملاحظة] " + m)
def warn(m): LOG.append(u"[تحذير] " + m)
def err(m):  LOG.append(u"[خطأ] " + m)

try:
    _text_type = unicode
except NameError:
    _text_type = str

def _s(v):
    try:
        return v if isinstance(v, _text_type) else _text_type(v)
    except Exception:
        return u"?"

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


def mm(v):
    return v / 304.8

def to_mm(feet):
    """وحدة ريفيت الداخلية -> مليمتر عبر UnitUtils."""
    try:
        return UnitUtils.ConvertFromInternalUnits(float(feet), UnitTypeId.Millimeters)
    except Exception:
        return float(feet) * 304.8

def fmt(v, d=1):
    try:
        return u"{0:.{1}f}".format(v, d)
    except Exception:
        return _s(v)


ARABIC_DIGITS = {u"٠": u"0", u"١": u"1", u"٢": u"2", u"٣": u"3", u"٤": u"4",
                 u"٥": u"5", u"٦": u"6", u"٧": u"7", u"٨": u"8", u"٩": u"9",
                 u"۰": u"0", u"۱": u"1", u"۲": u"2", u"۳": u"3", u"۴": u"4",
                 u"۵": u"5", u"۶": u"6", u"۷": u"7", u"۸": u"8", u"۹": u"9"}

def normalize_digits(text):
    return u"".join([ARABIC_DIGITS.get(ch, ch) for ch in text])


def parse_bars(text):
    if not text:
        return None
    t = normalize_digits(_s(text)).upper()
    for a, b in ((u"Ø", u"T"), (u"Φ", u"T"), (u"φ", u"T"), (u"#", u"T"),
                 (u"Y", u"T"), (u"B", u"T")):
        t = t.replace(a, b)
    m = re.search(r"T?\s*(\d{1,2})\s*@\s*(\d{2,4})", t)
    if m:
        return {"count": None, "spacing_mm": float(m.group(2)),
                "dia_mm": float(m.group(1))}
    m = re.search(r"(\d{1,3})\s*T\s*(\d{1,2})", t)
    if m:
        return {"count": int(m.group(1)), "spacing_mm": None,
                "dia_mm": float(m.group(2))}
    m = re.search(r"T\s*(\d{1,2})", t)
    if m:
        return {"count": None, "spacing_mm": None, "dia_mm": float(m.group(1))}
    return None


def get_param(el, names):
    for nm in names:
        try:
            p = el.LookupParameter(nm)
            if p is None:
                sym = getattr(el, "Symbol", None)
                if sym is not None:
                    p = sym.LookupParameter(nm)
            if p is not None and p.HasValue:
                try:
                    v = p.AsString()
                except Exception:
                    v = None
                if v is None:
                    try:
                        v = _s(p.AsValueString())
                    except Exception:
                        v = None
                if v is not None and _s(v).strip() != u"":
                    return _s(v).strip(), nm
        except Exception:
            continue
    return None, None


def all_param_names(el):
    names = []
    try:
        for p in el.Parameters:
            try:
                d = p.Definition
                if d is not None and d.Name:
                    names.append(d.Name)
            except Exception:
                pass
    except Exception:
        pass
    return names


def detect_fcu(el):
    if CONFIG["fcu_n_mm2"] is not None:
        return float(CONFIG["fcu_n_mm2"]), u"CONFIG"
    val, nm = get_param(el, [u"fcu", u"Fcu", u"f'c", u"Concrete Grade",
                             u"رتبة الخرسانة", u"مقاومة الخرسانة"])
    if val:
        m = re.search(r"(\d{2,3})", normalize_digits(val))
        if m:
            return float(m.group(1)), u"بارامتر " + nm
    try:
        for mid in el.GetMaterialIds(False):
            mat = doc.GetElement(mid)
            if mat is None:
                continue
            m = re.search(r"[Cc]\s*(\d{2,3})", _s(mat.Name))
            if m:
                return float(m.group(1)), u"اسم المادة " + _s(mat.Name)
    except Exception:
        pass
    return None, None


def cover_for(fcu, max_dia):
    if CONFIG["cover_override_mm"] is not None:
        cover = float(CONFIG["cover_override_mm"])
        src = u"CONFIG.cover_override_mm"
    else:
        if fcu is None:
            return None, u"محتاج fcu (CONFIG.fcu_n_mm2 أو بارامتر/مادة)"
        cls = _s(CONFIG["exposure_class"]).strip().upper()
        key = (cls, fcu > 25.0)
        if key not in COVER_TABLE:
            return None, u"قسم تعرض غير معروف: " + cls
        cover = COVER_TABLE[key]
        src = u"جدول 4-13 (تعرض {}، fcu={})".format(cls, fmt(fcu, 0))
    if max_dia is not None and max_dia > cover:
        cover = max_dia
        src += u" + رفع لقطر أكبر سيخ {}".format(fmt(max_dia, 0))
    return cover, src


# ============================================================================
#  3) هندسة
# ============================================================================
def local_extents(el):
    try:
        T = el.GetTransform()
    except Exception:
        T = None
    if T is None:
        try:
            T = Transform.Identity
        except Exception:
            T = None
    try:
        inv = T.Inverse
    except Exception:
        inv = None
    xs, ys, zs = [], [], []
    volume = 0.0
    opt = Options()
    try:
        opt.ComputeReferences = False
        opt.DetailLevel = ViewDetailLevel.Fine
    except Exception:
        pass
    try:
        geo = el.get_Geometry(opt)
    except Exception:
        return None
    if geo is None:
        return None

    def collect(g):
        vol = 0.0
        for item in g:
            try:
                if isinstance(item, GeometryInstance):
                    vol += collect(item.GetInstanceGeometry())
                elif isinstance(item, Solid):
                    if item.Faces.Size == 0:
                        continue
                    try:
                        vol += item.Volume
                    except Exception:
                        pass
                    for e in item.Edges:
                        for p in e.Tessellate():
                            q = inv.OfPoint(p) if inv is not None else p
                            xs.append(q.X)
                            ys.append(q.Y)
                            zs.append(q.Z)
            except Exception:
                continue
        return vol

    volume = collect(geo)
    if not xs:
        return None
    return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs), T, volume)


# ============================================================================
#  4) رسم الحديد
# ============================================================================
_BAR_TYPES = {}

def find_bar_type(dia_mm):
    if dia_mm in _BAR_TYPES:
        return _BAR_TYPES[dia_mm]
    found = None
    try:
        for bt in FilteredElementCollector(doc).OfClass(RebarBarType):
            try:
                if abs(to_mm(bt.BarNominalDiameter) - dia_mm) < 0.6:
                    found = bt
                    break
            except Exception:
                continue
    except Exception:
        found = None
    _BAR_TYPES[dia_mm] = found
    return found


def bend_factor(dia_mm):
    steel = _s(CONFIG["steel_type"]).lower()
    if steel == "mild":
        return float(CONFIG["bend_factor_mild"])
    if dia_mm <= 25.0:
        return float(CONFIG["bend_factor_hss_le25"])
    return float(CONFIG["bend_factor_hss_gt25"])


def make_bar_set(host, points, normal, dia_mm, count, array_length_ft,
                 style=None, create_new_shape=False):
    bt = find_bar_type(dia_mm)
    if bt is None:
        raise Exception(u"مفيش RebarBarType بقطر {} مم في المشروع".format(fmt(dia_mm, 0)))
    try:
        bt.StandardBendDiameter = mm(bend_factor(dia_mm) * dia_mm)   # بند 3-3
    except Exception:
        pass
    if style is None:
        style = RebarStyle.Standard
    curves = List[Curve]()
    for i in range(len(points) - 1):
        curves.Add(Line.CreateBound(points[i], points[i + 1]))
    rebar = Rebar.CreateFromCurves(
        doc, style, bt, None, None, host, normal, curves,
        RebarHookOrientation.Right, RebarHookOrientation.Right,
        True, bool(create_new_shape))
    # علامة STRUCTRA على السيخ (Comments) عشان إعادة التشغيل متكررش الحديد
    try:
        cm = rebar.LookupParameter(u"Comments")
        if cm is not None:
            cm.Set(structra_mark(host))
    except Exception:
        pass

    acc = rebar.GetShapeDrivenAccessor()
    if count <= 1:
        acc.SetLayoutAsSingle()
    else:
        acc.SetLayoutAsFixedNumber(count, array_length_ft, True, True, True)
    return rebar


def slab_columns(xmin, xmax, ymin, ymax):
    """الأعمدة اللي مقطعها بيتقاطع مع حدود البلاطة (في المسقط)."""
    found = []
    bic = getattr(BuiltInCategory, "OST_StructuralColumns", None)
    if bic is None:
        return found
    try:
        col = FilteredElementCollector(doc).OfCategory(bic).WhereElementIsNotElementType()
    except Exception:
        return found
    for c in col:
        try:
            bb = c.get_BoundingBox(None)
            if bb is None:
                continue
            cx0, cx1 = min(bb.Min.X, bb.Max.X), max(bb.Min.X, bb.Max.X)
            cy0, cy1 = min(bb.Min.Y, bb.Max.Y), max(bb.Min.Y, bb.Max.Y)
            if cx1 < xmin or cx0 > xmax or cy1 < ymin or cy0 > ymax:
                continue
            found.append(((cx0 + cx1) / 2.0, (cy0 + cy1) / 2.0,
                          cx1 - cx0, cy1 - cy0))
        except Exception:
            continue
    return found


# ============================================================================
#  5) تسليح بلاطة
# ============================================================================
def reinforce_slab(el):
    if skip_if_done(el):
        return False
    mark, _ = get_param(el, CONFIG["params"]["mark"])
    if not mark:
        mark = u"(بدون علامة)"

    ext = local_extents(el)
    if ext is None:
        err(u"{}: مش لاقي هندسة صلبة - اتخطت".format(mark))
        return False
    xmin, xmax, ymin, ymax, zmin, zmax, T, volume = ext
    Lx = to_mm(xmax - xmin)
    Ly = to_mm(ymax - ymin)
    thk = to_mm(zmax - zmin)
    if Lx < 500 or Ly < 500 or thk < 60:
        err(u"{}: أبعاد غير منطقية {}×{}×{} مم - اتخطت".format(
            mark, fmt(Lx, 0), fmt(Ly, 0), fmt(thk, 0)))
        return False

    # مستطيلة؟ نقارن مساحة الصندوق بحجم المادة الصلب / السماكة
    try:
        if volume and thk > 1:
            # حجم الصلب بالقدم³ -> مم³، على السماكة بالمم = مساحة البلاطة بالمم²
            real_area = (volume * 304.8 * 304.8 * 304.8) / thk
            bbox_area = Lx * Ly
            if bbox_area > 0 and abs(real_area - bbox_area) / bbox_area > 0.05:
                warn(u"{}: البلاطة مش مستطيلة (مساحة الهندسة {} م² مقابل {} م² للحدود) - "
                     u"الحديد هيتوزع على الحدود المستطيلة".format(
                         mark, fmt(real_area / 1e6, 2), fmt(bbox_area / 1e6, 2)))
    except Exception:
        pass

    specs = {}
    for key in ("bottom_x", "bottom_y", "top_x", "top_y"):
        raw, pname = get_param(el, CONFIG["params"][key])
        if not raw:
            specs[key] = None
            continue
        p = parse_bars(raw)
        if p is None:
            err(u"{}: مش فاهم نص '{}' في {} - اتخطى".format(mark, raw, pname))
            specs[key] = None
        else:
            p["raw"] = raw
            p["param"] = pname
            specs[key] = p

    if not any(specs.get(k) for k in specs):
        err(u"{}: مفيش تسليح مقروء - اتخطت".format(mark))
        names = all_param_names(el)
        if names:
            info(u"بارامترات {}: {}".format(mark, u" | ".join(names[:40])))
        return False

    dias = [specs[k]["dia_mm"] for k in specs if specs.get(k)]
    max_dia = max(dias) if dias else None
    fcu, fcu_src = detect_fcu(el)
    cover, cover_src = cover_for(fcu, max_dia)
    if cover is None:
        err(u"{}: الغطاء مش معروف - {} (حدد CONFIG.fcu_n_mm2)".format(mark, cover_src))
        return False

    info(u"{}: {}×{}×{} مم | غطاء {} مم ({})".format(
        mark, fmt(Lx, 0), fmt(Ly, 0), fmt(thk, 0), fmt(cover, 0), cover_src))

    def pt(x, y, z):
        p = XYZ(x, y, z)
        try:
            return T.OfPoint(p)
        except Exception:
            return p

    try:
        normal = T.OfVector(XYZ(0, 0, 1))
    except Exception:
        normal = XYZ(0, 0, 1)

    c = cover
    mats = [("bottom_x", u"سفلي X", True, True), ("bottom_y", u"سفلي Y", True, False),
            ("top_x", u"علوي X", False, True), ("top_y", u"علوي Y", False, False)]

    def layer_offset(is_bottom, is_x, dia):
        outer = CONFIG["bottom_outer_layer"] if is_bottom else CONFIG["top_outer_layer"]
        this_dir = "X" if is_x else "Y"
        other = "bottom_" if is_bottom else "top_"
        other_dia = None
        pref = other + ("y" if is_x else "x")
        if specs.get(pref):
            other_dia = specs[pref]["dia_mm"]
        if _s(outer).upper() == this_dir or other_dia is None:
            return c + dia / 2.0
        return c + other_dia + dia / 2.0

    made = []
    for key, label, is_bottom, is_x in mats:
        spec = specs.get(key)
        if not spec:
            continue
        dia = float(spec["dia_mm"])
        off = layer_offset(is_bottom, is_x, dia)
        along = Lx if is_x else Ly
        across = Ly if is_x else Lx
        bar_len = along - 2.0 * c
        array_mm = across - 2.0 * c - dia
        if bar_len <= 0 or array_mm <= 0:
            err(u"{}: {} أبعاد سالبة - اتخطى".format(mark, label))
            continue

        if spec.get("count"):
            n = int(spec["count"])
            spacing = array_mm / (n - 1) if n > 1 else 0.0
        elif spec.get("spacing_mm"):
            s = float(spec["spacing_mm"])
            n = int(array_mm // s) + 1
            n = max(n, 2)
            spacing = array_mm / (n - 1) if n > 1 else 0.0
        else:
            err(u"{}: {} مفيش عدد ولا تباعد - اتخطى".format(mark, label))
            continue
        if n < 2:
            err(u"{}: {} عدد {} أقل من 2 - اتخطى".format(mark, label, n))
            continue
        if CONFIG["max_bar_spacing_mm"] is not None and spacing > float(CONFIG["max_bar_spacing_mm"]) + 1.0:
            warn(u"{}: {} التباعد {} مم أكبر من {}".format(
                mark, label, fmt(spacing, 0), fmt(float(CONFIG["max_bar_spacing_mm"]), 0)))

        z = (zmin + mm(off)) if is_bottom else (zmax - mm(off))
        start = (ymin + mm(c + dia / 2.0)) if is_x else (xmin + mm(c + dia / 2.0))
        if is_x:
            p1 = pt(xmin + mm(c), start, z)
            p2 = pt(xmax - mm(c), start, z)
        else:
            p1 = pt(start, ymin + mm(c), z)
            p2 = pt(start, ymax - mm(c), z)

        try:
            make_bar_set(el, [p1, p2], normal, dia, n, mm(array_mm))
            made.append(u"{} {}T{}".format(label, n, fmt(dia, 0)))
            rnd = float(CONFIG["report_rounding_mm"] or 0.0)
            cut = bar_len
            if rnd > 0:
                cut = round(bar_len / rnd) * rnd
            weight = (n * (cut / 1000.0) * (math.pi / 4.0) * (dia ** 2) / 1e6 *
                      STEEL_DENSITY)
            LOG.append(u"      - {}: {}T{} - عدد {} - طول قص {} مم - تباعد {} مم - وزن ~{} كجم".format(
                label, n, fmt(dia, 0), n, fmt(cut, 0), fmt(spacing, 0), fmt(weight, 1)))
        except Exception as ex:
            err(u"{}: فشل رسم {}: {}".format(mark, label, _s(ex)))

    # ---- الأعمدة وتسليح الثقب
    cols = []
    if CONFIG["detect_columns"]:
        try:
            cols = slab_columns(xmin, xmax, ymin, ymax)
        except Exception:
            cols = []
        if cols:
            info(u"{}: {} عمود بيتقاطع مع البلاطة - تسليح الثقب (punching) عندهم "
                 u"محتاج فحص الكود (مش في الدليل)، السكريبت مش بيحسبه".format(
                     mark, len(cols)))
        else:
            info(u"{}: مفيش أعمدة بتتقاطع مع البلاطة".format(mark))

    # ---- شرايط علوية فوق الأعمدة
    strip_w = CONFIG["column_strip_width_mm"]
    if strip_w is not None and cols:
        for key, label, is_x in (("strip_x", u"شرايط علوي X", True),
                                 ("strip_y", u"شرايط علوي Y", False)):
            raw, pname = get_param(el, CONFIG["params"][key])
            spec = parse_bars(raw) if raw else None
            if not spec or not spec.get("dia_mm"):
                continue
            dia = float(spec["dia_mm"])
            if spec.get("count"):
                n = int(spec["count"])
            elif spec.get("spacing_mm"):
                n = int(float(strip_w) // float(spec["spacing_mm"])) + 1
            else:
                err(u"{}: {} من غير عدد ولا تباعد - اتخطى".format(mark, label))
                continue
            if n < 1:
                continue
            off = layer_offset(False, is_x, dia)
            z = zmax - mm(off)
            spacing = mm(float(strip_w)) / (n - 1) if n > 1 else 0.0
            made_strips = 0
            for (cxc, cyc, cw, cd) in cols:
                half = mm(float(strip_w) / 2.0)
                if is_x:
                    y0s = cyc - half
                    if y0s < ymin + mm(c) or y0s + mm(float(strip_w)) > ymax - mm(c):
                        continue
                    p1 = pt(xmin + mm(c), y0s, z)
                    p2 = pt(xmax - mm(c), y0s, z)
                else:
                    x0s = cxc - half
                    if x0s < xmin + mm(c) or x0s + mm(float(strip_w)) > xmax - mm(c):
                        continue
                    p1 = pt(x0s, ymin + mm(c), z)
                    p2 = pt(x0s, ymax - mm(c), z)
                try:
                    make_bar_set(el, [p1, p2], normal, dia, n, mm(float(strip_w)))
                    made_strips += 1
                except Exception as ex:
                    err(u"{}: فشل رسم {} فوق عمود: {}".format(mark, label, _s(ex)))
                    break
            if made_strips:
                made.append(u"{} {}T{} ×{} عمود".format(label, n, fmt(dia, 0), made_strips))
    elif cols:
        info(u"{}: CONFIG.column_strip_width_mm = None -> الشرايط العلوية فوق "
             u"الأعمدة مااتعملتش (عرض الشريط مش في الدليل)".format(mark))

    if CONFIG["ld_mm"] is None:
        info(u"{}: امتداد التسليح بطول التماسك (البلاطات اللاكمرية) متوقف - "
             u"Ld مش في الدليل. الأسياخ بطول البحر ناقص غطاءين".format(mark))

    if made:
        ok(u"{}: {}".format(mark, u"، ".join(made)))
        return True
    return False


# ============================================================================
#  6) التنفيذ
# ============================================================================
def main():
    apply_inputs()
    if doc is None:
        return u"مفيش مشروع مفتوح في ريفيت."
    try:
        ids = uidoc.Selection.GetElementIds()
    except Exception:
        ids = None
    if ids is None or ids.Count == 0:
        return u"اختار اللبشة الأول: Select في ريفيت ثم شغّل السكريبت تاني."

    elements = []
    for eid in ids:
        el = doc.GetElement(eid)
        if el is not None:
            elements.append(el)
    info(u"عناصر محددة: {}".format(len(elements)))

    done = 0
    _tr = Transaction(doc, u"STRUCTRA")
    _tr.Start()
    try:
        for el in elements:
            try:
                if reinforce_slab(el):
                    done += 1
            except Exception as ex:
                err(u"خطأ غير متوقع: {}".format(_s(ex)))
    finally:
        _tr.Commit()

    LOG.append(u"")
    ok(u"خلص: {} بلاطة من {}".format(done, len(elements)))
    if done == 0:
        LOG.append(u"راجع رسائل الخطأ فوق.")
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
