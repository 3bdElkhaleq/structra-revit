from structra.revit_compat import element_id_int
# -*- coding: utf-8 -*-
# ============================================================================
#  تسليح الكوابيل
#  محرك STRUCTRA — اتولد من 13_cantilever_rebar.py (نفس المنطق، من غير هيدر دينامو).
#  بينادي عليه من زرار الإضافة: run(doc, uidoc, overrides)
# ============================================================================

from structra.units import MM_PER_FT
import math
import re

import Autodesk.Revit.DB
import Autodesk.Revit.DB.Architecture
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
    #      طول الجنش S (جدول 3-2) مش في الدليل كأرقام -> None
    "hook_extension_s_mm": None,

    # ---- التراكب: بند (4-3) - PDF 15 / مطبوعة 14
    "lap_factor_ribbed": 1.70,
    "lap_min_ribbed_mm": 200.0,
    "lap_factor_plain": 1.50,
    "lap_min_plain_mm": 150.0,
    "bar_surface": "ribbed",
    "ld_mm": None,                # Ld مش في الدليل (الكود 1-5-2-4)

    # ---- مدخلات الكمرة
    #      لو الكمرات مرسومة من محور لمحور ومحتاج البحر الصافي: اكتب مجموع
    #      عرض الأعمدة عند الطرفين (مم) وهيتخصم من طول الأسياخ.
    "span_reduction_mm": None,
    #      مسافة الكانات لو مش مكتوبة في الشيت (مم) - مفيش قيمة كودية للكمرات
    #      في الدليل، فلو None ومفيش شيت السكريبت بيقولك.
    "stirrup_spacing_mm": None,
    #      قطر الكانة لو مش مكتوب في الشيت (مم)
    "stirrup_dia_mm": None,
    #      أقصى مسافة مسموحة بين الأسياخ الطولية (مم) - تصميمي، None = بلا فحص
    "max_bar_spacing_mm": None,
    #      تقريب أطوال القص في التقرير (مم)
    "report_rounding_mm": 5.0,

    # ---- أسماء البارامترات
    "params": {
        "mark": [u"Mark", u"علامة", u"العلامة", u"Type Mark", u"رقم الكابولي"],
        "bottom": [u"STRUCTRA_BarsBottom", u"Cantilever Bottom Bars", u"Bottom Bars", u"تسليح سفلي",
                   u"السفلي", u"Bottom"],
        "top": [u"STRUCTRA_BarsTop", u"Cantilever Top Bars", u"Top Bars", u"تسليح علوي", u"العلوي",
                u"Top"],
        "stirrups": [u"STRUCTRA_Ties", u"Stirrups", u"الكانات", u"كانات", u"Ties", u"روابط"],
        "dist": [u"STRUCTRA_BarsDist", u"Top Distribution Bars", u"حديد توزيع علوي", u"التوزيع",
                 u"Distribution Bars"],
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
        return u"{}{}".format(STRUCTRA_PREFIX, element_id_int(host.Id))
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
    return v / MM_PER_FT

def to_mm(feet):
    """وحدة ريفيت الداخلية -> مليمتر عبر UnitUtils."""
    try:
        return UnitUtils.ConvertFromInternalUnits(float(feet), UnitTypeId.Millimeters)
    except Exception:
        return float(feet) * MM_PER_FT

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
        for item in g:
            try:
                if isinstance(item, GeometryInstance):
                    collect(item.GetInstanceGeometry())
                elif isinstance(item, Solid):
                    if item.Faces.Size == 0:
                        continue
                    for e in item.Edges:
                        for p in e.Tessellate():
                            q = inv.OfPoint(p) if inv is not None else p
                            xs.append(q.X)
                            ys.append(q.Y)
                            zs.append(q.Z)
            except Exception:
                continue

    collect(geo)
    if not xs:
        return None
    return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs), T)


# ============================================================================
#  4) رسم الحديد
# ============================================================================
_BAR_TYPES = {}
_BAR_TYPES_DOC = [None]

def find_bar_type(dia_mm):
    from structra.elements import _common as _cm
    k = _cm.doc_key()
    if _BAR_TYPES_DOC[0] != k:
        _BAR_TYPES.clear()
        _BAR_TYPES_DOC[0] = k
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


# ============================================================================
#  5) تسليح كمرة
# ============================================================================
def reinforce_beam(el):
    if skip_if_done(el):
        return False
    mark, _ = get_param(el, CONFIG["params"]["mark"])
    if not mark:
        mark = u"(بدون علامة)"

    ext = local_extents(el)
    if ext is None:
        err(u"{}: مش لاقي هندسة صلبة - اتخطت".format(mark))
        return False
    xmin, xmax, ymin, ymax, zmin, zmax, T = ext
    lx = to_mm(xmax - xmin)
    ly = to_mm(ymax - ymin)
    lz = to_mm(zmax - zmin)

    # اتجاه الكمرة = المحور الأفقي الأطول
    span_x = lx >= ly
    L = lx if span_x else ly
    B = ly if span_x else lx
    D = lz
    if L < 300 or B < 100 or D < 100:
        err(u"{}: أبعاد غير منطقية {}×{}×{} مم - اتخطت".format(
            mark, fmt(B, 0), fmt(D, 0), fmt(L, 0)))
        return False

    # ---- التسليح
    specs = {}
    for key in ("bottom", "top", "stirrups", "dist"):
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

    if not specs.get("bottom") and not specs.get("top"):
        err(u"{}: مفيش تسليح طولي مقروء - اتخطت".format(mark))
        names = all_param_names(el)
        if names:
            info(u"بارامترات {}: {}".format(mark, u" | ".join(names[:40])))
        return False

    dias = [specs[k]["dia_mm"] for k in ("bottom", "top") if specs.get(k)]
    max_dia = max(dias) if dias else None
    fcu, fcu_src = detect_fcu(el)
    cover, cover_src = cover_for(fcu, max_dia)
    if cover is None:
        err(u"{}: الغطاء مش معروف - {} (حدد CONFIG.fcu_n_mm2)".format(mark, cover_src))
        return False

    info(u"{}: {}×{}×{} مم (الطول من الموديل) | غطاء {} مم ({})".format(
        mark, fmt(B, 0), fmt(D, 0), fmt(L, 0), fmt(cover, 0), cover_src))

    # طول الأسياخ: الطول - غطاءين - خصم البحر (لو متحدد)
    reduction = CONFIG["span_reduction_mm"]
    red = float(reduction) if reduction is not None else 0.0
    if red:
        info(u"{}: خصم بحر {} مم من طول الأسياخ".format(mark, fmt(red, 0)))
    bar_len = L - 2.0 * cover - red
    if bar_len <= 0:
        err(u"{}: طول الأسياخ سالب - اتخطت".format(mark))
        return False

    def pt(x, y, z):
        p = XYZ(x, y, z)
        try:
            return T.OfPoint(p)
        except Exception:
            return p

    try:
        normal_bars = T.OfVector(XYZ(0, 0, 1))
    except Exception:
        normal_bars = XYZ(0, 0, 1)

    made = []
    bbs = []

    # ---- سفلي وعلوي
    for key, label, z_side in (("bottom", u"سفلي", "bot"), ("top", u"علوي", "top")):
        spec = specs.get(key)
        if not spec:
            continue
        db = float(spec["dia_mm"])

        # التوزيع على عرض الكمرة
        across0 = (ymin + mm(cover + db / 2.0)) if span_x else (xmin + mm(cover + db / 2.0))
        across1 = (ymax - mm(cover + db / 2.0)) if span_x else (xmax - mm(cover + db / 2.0))
        array_mm = to_mm(across1 - across0)
        if array_mm <= 0:
            err(u"{}: {} عرض الكمرة أصغر من الغطاء - اتخطى".format(mark, label))
            continue

        # العدد: من الشيت، أو من التباعد (مهم للبلاطات/البروزات)
        n = spec.get("count")
        if not n and spec.get("spacing_mm"):
            n = max(int(array_mm // float(spec["spacing_mm"])) + 1, 2)
        if not n:
            err(u"{}: {} مكتوب من غير عدد ولا تباعد ('{}') - محتاج 4T16 أو T16@200".format(
                mark, label, spec.get("raw")))
            continue
        n = int(n)
        if n > 1:
            spacing = array_mm / (n - 1)
        else:
            spacing = 0.0
        if CONFIG["max_bar_spacing_mm"] is not None and spacing > float(CONFIG["max_bar_spacing_mm"]) + 1.0:
            warn(u"{}: {} التباعد {} مم أكبر من {}".format(
                mark, label, fmt(spacing, 0), fmt(float(CONFIG["max_bar_spacing_mm"]), 0)))

        z = (zmin + mm(cover + db / 2.0)) if z_side == "bot" else (zmax - mm(cover + db / 2.0))
        # الأسياخ بتترسم بطول القص نفسه (غطاء + خصم البحر نص ونص من الطرفين)
        end_off = mm(cover + red / 2.0)
        if span_x:
            p1 = pt(xmin + end_off, across0, z)
            p2 = pt(xmax - end_off, across0, z)
        else:
            p1 = pt(across0, ymin + end_off, z)
            p2 = pt(across0, ymax - end_off, z)

        try:
            make_bar_set(el, [p1, p2], normal_bars, db, n, mm(array_mm))
            made.append(u"{} {}T{}".format(label, n, fmt(db, 0)))
            rnd = float(CONFIG["report_rounding_mm"] or 0.0)
            cut = bar_len
            if rnd > 0:
                cut = round(bar_len / rnd) * rnd
            weight = (n * (cut / 1000.0) * (math.pi / 4.0) * (db ** 2) / 1e6 *
                      STEEL_DENSITY)
            bbs.append(u"{}: {}T{} - طول قص {} مم - تباعد {} مم - وزن ~{} كجم".format(
                label, n, fmt(db, 0), fmt(cut, 0), fmt(spacing, 0), fmt(weight, 1)))
        except Exception as ex:
            err(u"{}: فشل رسم {}: {}".format(mark, label, _s(ex)))

    # ---- توزيع علوي في الاتجاه التاني (للبلاطات/البروزات)
    dist = specs.get("dist")
    try:
        is_floor = False
        if el.Category is not None:
            is_floor = (element_id_int(el.Category.Id) ==
                        int(getattr(BuiltInCategory, "OST_Floors", -1)))
    except Exception:
        is_floor = False
    if dist and is_floor:
        db_d = float(dist["dia_mm"])
        arr = L - 2.0 * cover - db_d
        nd = dist.get("count")
        if not nd and dist.get("spacing_mm"):
            nd = max(int(arr // float(dist["spacing_mm"])) + 1, 2)
        if nd and int(nd) >= 2:
            nd = int(nd)
            z = zmax - mm(cover + db_d / 2.0)
            if span_x:
                p1 = pt(xmin + mm(cover + db_d / 2.0), ymin + mm(cover), z)
                p2 = pt(xmin + mm(cover + db_d / 2.0), ymax - mm(cover), z)
            else:
                p1 = pt(xmin + mm(cover), ymin + mm(cover + db_d / 2.0), z)
                p2 = pt(xmax - mm(cover), ymin + mm(cover + db_d / 2.0), z)
            try:
                make_bar_set(el, [p1, p2], normal_bars, db_d, nd, mm(arr))
                made.append(u"توزيع علوي {}T{}".format(nd, fmt(db_d, 0)))
                cut = B - 2.0 * cover
                weight = (nd * (cut / 1000.0) * (math.pi / 4.0) * (db_d ** 2) / 1e6 *
                          STEEL_DENSITY)
                bbs.append(u"توزيع علوي: {}T{} - عدد {} - طول {} مم - وزن ~{} كجم".format(
                    nd, fmt(db_d, 0), nd, fmt(cut, 0), fmt(weight, 1)))
            except Exception as ex:
                err(u"{}: فشل رسم التوزيع العلوي: {}".format(mark, _s(ex)))

    # ---- الكانات
    st = specs.get("stirrups")
    st_dia = CONFIG["stirrup_dia_mm"]
    st_sp = CONFIG["stirrup_spacing_mm"]
    if st:
        if st.get("dia_mm"):
            st_dia = float(st["dia_mm"])
        if st.get("spacing_mm"):
            st_sp = float(st["spacing_mm"])
    if st_dia is None or st_sp is None:
        missing = []
        if st_dia is None:
            missing.append(u"stirrup_dia_mm")
        if st_sp is None:
            missing.append(u"stirrup_spacing_mm")
        warn(u"{}: الكانات مااترسمتش - {}".format(mark, u" و".join(missing)))
    else:
        try:
            st_dia = float(st_dia)
            st_sp = float(st_sp)
            cx0 = (xmin + mm(cover + st_dia / 2.0))
            cx1 = (xmax - mm(cover + st_dia / 2.0))
            cy0 = (ymin + mm(cover + st_dia / 2.0))
            cy1 = (ymax - mm(cover + st_dia / 2.0))
            cz0 = (zmin + mm(cover + st_dia / 2.0))
            cz1 = (zmax - mm(cover + st_dia / 2.0))
            if span_x:
                # المقطع في المستوى YZ، النورمال في اتجاه المحور X
                loop = [pt(cx0, cy0, cz0), pt(cx0, cy1, cz0),
                        pt(cx0, cy1, cz1), pt(cx0, cy0, cz1), pt(cx0, cy0, cz0)]
                n_st = int(L // st_sp) + 1
                if n_st < 2:
                    n_st = 2
                normal_st = T.OfVector(XYZ(1, 0, 0))
                arr = mm(L - 2.0 * cover)
            else:
                loop = [pt(cx0, cy0, cz0), pt(cx1, cy0, cz0),
                        pt(cx1, cy0, cz1), pt(cx0, cy0, cz1), pt(cx0, cy0, cz0)]
                n_st = int(L // st_sp) + 1
                if n_st < 2:
                    n_st = 2
                normal_st = T.OfVector(XYZ(0, 1, 0))
                arr = mm(L - 2.0 * cover)
            make_bar_set(el, loop, normal_st, st_dia, n_st, arr,
                         style=RebarStyle.StirrupTie, create_new_shape=True)
            made.append(u"كانات T{}@{} ×{}".format(fmt(st_dia, 0), fmt(st_sp, 0), n_st))
            loop_len = 2.0 * (to_mm(cy1 - cy0) + to_mm(cz1 - cz0))
            weight = (n_st * (loop_len / 1000.0) * (math.pi / 4.0) *
                      (st_dia ** 2) / 1e6 * STEEL_DENSITY)
            bbs.append(u"كانات: T{}@{} - عدد {} - محيط {} مم - وزن ~{} كجم".format(
                fmt(st_dia, 0), fmt(st_sp, 0), n_st, fmt(loop_len, 0), fmt(weight, 1)))
            if CONFIG["hook_extension_s_mm"] is None:
                info(u"{}: الكانة مقفولة بدون جنش (طول الجنش S مش في الدليل)".format(mark))
        except Exception as ex:
            err(u"{}: فشل رسم الكانات: {}".format(mark, _s(ex)))

    if CONFIG["ld_mm"] is None:
        info(u"{}: فحص/طول التماسك Ld متوقف (مش في الدليل) - الأسياخ مستقيمة "
             u"بطول الكمرة ناقص غطاءين".format(mark))

    if bbs:
        for line in bbs:
            LOG.append(u"      - " + line)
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
        return u"اختار الكوابيل الأول: Select في ريفيت ثم شغّل السكريبت تاني."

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
                if reinforce_beam(el):
                    done += 1
            except Exception as ex:
                err(u"خطأ غير متوقع: {}".format(_s(ex)))
        _tr.Commit()
    except Exception:
        if _tr.HasStarted():
            _tr.RollBack()
        raise

    LOG.append(u"")
    ok(u"خلص: {} كمرة من {}".format(done, len(elements)))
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
