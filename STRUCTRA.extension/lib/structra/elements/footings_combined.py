from structra.revit_compat import element_id_int
# -*- coding: utf-8 -*-
# ============================================================================
#  تسليح القواعد المشتركة
#  محرك STRUCTRA — اتولد من 07_combined_footing_rebar.py (نفس المنطق، من غير هيدر دينامو).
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
    # ---- الغطاء الخرساني الاسمي (جدول 4-13 الكود المصري، PDF 75 / مطبوعة 74)
    #      قسم تعرض سطح الشد: I / II / III / IV
    #      ⚠ "II" اختيار افتراضي مني (معتدل) مش من الدليل - راجعه لمشروعك.
    "exposure_class": "II",
    #      مقاومة الخرسانة N/mm². الجدول بيفرق بين ≤25 و>25.
    #      None = يقراها من العنصر (بارامتر fcu / رتبة الخرسانة / اسم المادة C30).
    "fcu_n_mm2": None,
    #      لو حابب تغطي على الجدول بغطاء ثابت (مم) - None = يستخدم الجدول.
    "cover_override_mm": None,

    # ---- الانحناءات (بند 3-3، PDF 13 / مطبوعة 12): قطر الانحناء الداخلي D
    #      صلب طري = 4φ | عالي المقاومة حتى 25مم = 6φ | أكبر من 25مم = 8φ
    "steel_type": "hss",          # "mild" أو "hss"
    "bend_factor_mild": 4.0,      # بند 3-3
    "bend_factor_hss_le25": 6.0,  # بند 3-3
    "bend_factor_hss_gt25": 8.0,  # بند 3-3
    #      الطول المضاف للجنش S (جدول 3-2) - الدليل معطاه صورة بدون أرقام.
    "hook_extension_s_mm": None,

    # ---- التراكب والتماسك (بند 4-3، PDF 15 / مطبوعة 14)
    "lap_factor_ribbed": 1.70,    # بند 4-3 (أسياخ ذات نتوءات)
    "lap_min_ribbed_mm": 200.0,   # بند 4-3
    "lap_factor_plain": 1.50,     # بند 4-3 (أسياخ ملساء)
    "lap_min_plain_mm": 150.0,    # بند 4-3
    #      طول التماسك Ld نفسه: الدليل مش معطيه ويحيل للكود المصري بند 1-5-2-4.
    #      None = السكريبت مش بيعمل أي فحص تماسك ويعرّفك إن الفحص متوقف.
    "ld_mm": None,
    "bar_surface": "ribbed",      # "ribbed" (نتوءات) أو "plain" (ملساء)

    # ---- هندسة الشبكات
    #      الشبكة الأقرب لسطح الخرسانة (الطبقة الخارجية) في الاتجاه: "X" أو "Y"
    "bottom_outer_layer": "X",
    "top_outer_layer": "Y",
    #      أقصى تباعد مسموح لأسياخ الشبكة (مم) - مش في الدليل، تصميمي.
    "max_bar_spacing_mm": None,
    #      تقريب أطوال القص في التقرير (BBS) - 5مم عرف مكتب فني. الرسم نفسه
    #      بيتم بالأبعاد الحقيقية، التقريب للتقفيل في الجدول بس.
    "report_rounding_mm": 5.0,

    # ---- الروابط (أسياخ رأسية بتربط الشبكة السفلية بالعلوية)
    #      مسافة الروابط وطول الرجل مش في الدليل -> None يعني متعطلة.
    "tie_spacing_mm": None,       # مش في الدليل
    "tie_leg_mm": None,           # مش في الدليل
    #      لو قطر الرابطة مش متحدد: قاعدة الأعمدة في الدليل (بند 13-4، PDF 76):
    #      ربع قطر أكبر سيخ طولي على ألا يقل عن 8مم.
    "tie_dia_mm": None,
    "tie_dia_min_mm": 8.0,        # بند 13-4 (أدنى قطر كانة)

    # ---- الشريط الرابط في القاعدة المشتركة: عرضه مش في الدليل -> None
    "strap_width_mm": None,

    # ---- أسماء البارامترات على العنصر (بالعربي والإنجليزي - بيجربهم بالترتيب)
    "params": {
        "mark": [u"Mark", u"علامة", u"العلامة", u"Type Mark", u"رقم القاعدة"],
        "bottom_x": [u"STRUCTRA_BarsX", u"Bottom Bars X", u"تسليح سفلي X", u"السفلي X", u"Bottom X",
                     u"سفلي في اتجاه X"],
        "bottom_y": [u"STRUCTRA_BarsY", u"Bottom Bars Y", u"تسليح سفلي Y", u"السفلي Y", u"Bottom Y",
                     u"سفلي في اتجاه Y"],
        "top_x": [u"STRUCTRA_BarsTopX", u"Top Bars X", u"تسليح علوي X", u"العلوي X", u"Top X"],
        "top_y": [u"STRUCTRA_BarsTopY", u"Top Bars Y", u"تسليح علوي Y", u"العلوي Y", u"Top Y"],
        "ties": [u"STRUCTRA_Ties", u"Ties", u"الروابط", u"روابط", u"Stirrups", u"كانات"],
        # الشريط الرابط (قاعدة مشتركة)
        "strap_bottom": [u"Strap Bottom Bars", u"شريط سفلي", u"حديد الشريط السفلي",
                         u"Strap Bars", u"تسليح الشريط"],
        "strap_top": [u"Strap Top Bars", u"شريط علوي", u"حديد الشريط العلوي"],
        "strap_stirrups": [u"Strap Stirrups", u"كانات الشريط", u"روابط الشريط"],
    },
}

# جدول (4-13) الكود المصري - PDF 75 / مطبوعة 74 - القيم بالمليمتر
#   المفتاح: (قسم التعرض, هل fcu > 25 ؟)
COVER_TABLE = {   # جدول 4-13
    ("I",   False): 25.0, ("I",   True): 20.0,
    ("II",  False): 30.0, ("II",  True): 25.0,
    ("III", False): 35.0, ("III", True): 30.0,
    ("IV",  False): 45.0, ("IV", True): 40.0,
}

# كثافة الصلب (كجم/م³) - مش من الدليل، ده ثابت فيزيائي للحديد
STEEL_DENSITY = 7850.0


# ============================================================================
#  2) أدوات عامة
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
    """مليمتر -> وحدة ريفيت الداخلية عبر UnitUtils (مع fallback لو النسخة مختلفة)."""
    try:
        return UnitUtils.ConvertToInternalUnits(float(v), UnitTypeId.Millimeters)
    except Exception:
        return float(v) / MM_PER_FT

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


# ============================================================================
#  3) قراءة بيانات العنصر
# ============================================================================
def get_param(el, names):
    """بيدور على بارامتر بالاسم في العنصر أو نوعه. بيرجع (value, name) أو (None, None)."""
    for nm in names:
        try:
            p = el.LookupParameter(nm)
            if p is None:
                sym = getattr(el, "Symbol", None)
                if sym is not None:
                    p = sym.LookupParameter(nm)
            if p is not None and p.HasValue:
                v = None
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
    """أسماء البارامترات المتاحة - بتتطبع لو ملقاش تسليح، عشان يعرف يظبط الأسماء."""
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


ARABIC_DIGITS = {u"٠": u"0", u"١": u"1", u"٢": u"2", u"٣": u"3", u"٤": u"4",
                 u"٥": u"5", u"٦": u"6", u"٧": u"7", u"٨": u"8", u"٩": u"9",
                 u"۰": u"0", u"۱": u"1", u"۲": u"2", u"۳": u"3", u"۴": u"4",
                 u"۵": u"5", u"۶": u"6", u"۷": u"7", u"۸": u"8", u"۹": u"9"}

def normalize_digits(text):
    out = []
    for ch in text:
        out.append(ARABIC_DIGITS.get(ch, ch))
    return u"".join(out)


def parse_bars(text):
    """يقرا نص التسليح ويرجع dict(count, spacing_mm, dia_mm) أو None.
       بيتقبل: 5T16 / 5Ø16 / 5Y16 / 5#16 / ٥T١٦ / T16@200 / 16@200 / 6T12
       (لو فيه @ يبقى تباعد، ولو مفيش يبقى عدد)."""
    if not text:
        return None
    t = normalize_digits(_s(text)).upper()
    t = t.replace(u"Ø", u"T").replace(u"Φ", u"T").replace(u"φ", u"T")
    t = t.replace(u"#", u"T").replace(u"Y", u"T").replace(u"B", u"T")
    t = t.replace(u"٪", u"%")

    # نمط التباعد: T16@200 أو 16@200
    m = re.search(r"T?\s*(\d{1,2})\s*@\s*(\d{2,4})", t)
    if m:
        return {"count": None, "spacing_mm": float(m.group(2)),
                "dia_mm": float(m.group(1))}
    # نمط العدد: 5T16 (وأحياناً 2x5T16 أو 5T16+3T12 -> بياخد أول مجموعة)
    m = re.search(r"(\d{1,3})\s*T\s*(\d{1,2})", t)
    if m:
        return {"count": int(m.group(1)), "spacing_mm": None,
                "dia_mm": float(m.group(2))}
    # نمط قطر بس: T16
    m = re.search(r"T\s*(\d{1,2})", t)
    if m:
        return {"count": None, "spacing_mm": None, "dia_mm": float(m.group(1))}
    return None


def detect_fcu(el):
    """يحاول يقرا fcu من العنصر: بارامتر أو اسم المادة (C30). بيرجع (value, source)."""
    if CONFIG["fcu_n_mm2"] is not None:
        return float(CONFIG["fcu_n_mm2"]), u"CONFIG"
    val, nm = get_param(el, [u"fcu", u"Fcu", u"f'c", u"Concrete Grade",
                             u"رتبة الخرسانة", u"مقاومة الخرسانة", u"اجهاد الخرسانة"])
    if val:
        m = re.search(r"(\d{2,3})", normalize_digits(val))
        if m:
            return float(m.group(1)), u"بارامتر " + nm
    # من اسم المادة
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
    """الغطاء من جدول 4-13 + شرط (الغطاء لا يقل عن قطر أكبر سيخ) - نفس صفحة الجدول."""
    if CONFIG["cover_override_mm"] is not None:
        base = float(CONFIG["cover_override_mm"])
        src = u"CONFIG.cover_override_mm"
    else:
        cls = _s(CONFIG["exposure_class"]).strip().upper()
        if fcu is None:
            return None, None, u"محتاج fcu (CONFIG.fcu_n_mm2 أو بارامتر على العنصر)"
        key = (cls, fcu > 25.0)
        if key not in COVER_TABLE:
            return None, None, u"قسم تعرض غير معروف: " + cls
        base = COVER_TABLE[key]
        src = u"جدول 4-13 (تعرض {}، fcu={})".format(cls, fmt(fcu, 0))
    cover = base
    if max_dia is not None and max_dia > cover:
        cover = max_dia          # شرط نفس صفحة جدول 4-13
        src += u" + رفع لقطر أكبر سيخ {}".format(fmt(max_dia, 0))
    return cover, src, None


# ============================================================================
#  4) هندسة العنصر (أبعاد محلية، مع مراعاة دوران القاعدة)
# ============================================================================
def local_extents(el):
    """يرجع (xmin, xmax, ymin, ymax, zmin, zmax, transform) في الإحداثيات المحلية."""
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
                            if inv is not None:
                                q = inv.OfPoint(p)
                            else:
                                q = p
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
#  5) إنشاء الحديد
# ============================================================================
_BAR_TYPES = {}
_BAR_TYPES_DOC = [None]

def find_bar_type(dia_mm):
    from structra.elements import _common as _cm
    k = _cm.doc_key()
    if _BAR_TYPES_DOC[0] != k:
        _BAR_TYPES.clear()
        _BAR_TYPES_DOC[0] = k
    """يدور على RebarBarType قطره = القطر المطلوب."""
    if dia_mm in _BAR_TYPES:
        return _BAR_TYPES[dia_mm]
    found = None
    try:
        for bt in FilteredElementCollector(doc).OfClass(RebarBarType):
            try:
                d = to_mm(bt.BarNominalDiameter)
            except Exception:
                continue
            if abs(d - dia_mm) < 0.6:
                found = bt
                break
    except Exception:
        found = None
    _BAR_TYPES[dia_mm] = found
    return found


def apply_bend_diameter(bar_type, dia_mm):
    """قطر الانحناء الداخلي حسب بند (3-3): طري 4φ / عالي ≤25 6φ / >25 8φ."""
    steel = _s(CONFIG["steel_type"]).lower()
    if steel == "mild":
        factor = float(CONFIG["bend_factor_mild"])
    elif dia_mm <= 25.0:
        factor = float(CONFIG["bend_factor_hss_le25"])
    else:
        factor = float(CONFIG["bend_factor_hss_gt25"])
    # الضبط الجماعي: النوع بيتظبط مرة واحدة بس (بارامتر نوع مش عنصر)
    key = None
    try:
        key = element_id_int(bar_type.Id)
    except Exception:
        key = None
    if key is not None and key in _BEND_DONE:
        return
    try:
        bar_type.StandardBendDiameter = mm(factor * dia_mm)
        if key is not None:
            _BEND_DONE[key] = True
    except Exception:
        pass


def make_bar_set(host, points, normal, dia_mm, count, array_length_ft,
                 style=None, create_new_shape=False):
    """يرسم Rebar حقيقي بأشكال ريفيت.
       points = قائمة نقاط (خط واحد للشبكات، أو سلسلة نقاط للروابط).
       بيرجع الـ Rebar."""
    bt = find_bar_type(dia_mm)
    if bt is None:
        raise Exception(u"مفيش RebarBarType بقطر {} مم في المشروع".format(fmt(dia_mm, 0)))
    apply_bend_diameter(bt, dia_mm)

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
#  6) تسليح قاعدة واحدة
# ============================================================================
def reinforce_footing(el):
    """يعالج قاعدة واحدة. بيرجع True لو حصل شغل."""
    if skip_if_done(el):
        return False
    mark, mark_name = get_param(el, CONFIG["params"]["mark"])
    if not mark:
        mark = u"(بدون علامة)"

    # ---- فحص الفئة (تحذير بس - بيكمل)
    try:
        cat = getattr(el, "Category", None)
        if cat is not None:
            bic = element_id_int(cat.Id)
            if bic != int(getattr(BuiltInCategory, "OST_StructuralFoundation", -1)):
                info(u"{}: العنصر مش في فئة Structural Foundations - هجرب أسلّحه زي ما هو"
                     .format(mark))
    except Exception:
        pass

    # ---- الأبعاد
    ext = local_extents(el)
    if ext is None:
        err(u"{}: مش لاقي هندسة صلبة (solid) - اتخطت".format(mark))
        return False
    xmin, xmax, ymin, ymax, zmin, zmax, T = ext
    Lx = to_mm(xmax - xmin)
    Ly = to_mm(ymax - ymin)
    H = to_mm(zmax - zmin)
    if Lx < 100 or Ly < 100 or H < 50:
        err(u"{}: أبعاد غير منطقية {}×{}×{} مم - اتخطت".format(
            mark, fmt(Lx, 0), fmt(Ly, 0), fmt(H, 0)))
        return False

    # ---- التسليح من البارامترات
    specs = {}
    for key in ("bottom_x", "bottom_y", "top_x", "top_y", "ties"):
        raw, pname = get_param(el, CONFIG["params"][key])
        if raw is None:
            specs[key] = None
            continue
        parsed = parse_bars(raw)
        if parsed is None:
            err(u"{}: مش فاهم نص التسليح '{}' في {} - اتخطى".format(mark, raw, pname))
            specs[key] = None
        else:
            parsed["raw"] = raw
            parsed["param"] = pname
            specs[key] = parsed

    if not any(specs.get(k) for k in ("bottom_x", "bottom_y", "top_x", "top_y")):
        err(u"{}: مفيش تسليح مقروء على العنصر — املا حقول التسليح في الفورم "
            u"(أو اكتبه في STRUCTRA_Bars*)".format(mark))
        names = all_param_names(el)
        if names:
            info(u"بارامترات {}: {}".format(mark, u" | ".join(names[:40])))
        return False

    # ---- الغطاء
    dias = [specs[k]["dia_mm"] for k in ("bottom_x", "bottom_y", "top_x", "top_y")
            if specs.get(k)]
    max_dia = max(dias) if dias else None
    fcu, fcu_src = detect_fcu(el)
    cover, cover_src, cover_err = cover_for(fcu, max_dia)
    if cover is None:
        err(u"{}: الغطاء مش معروف - {} (حدد CONFIG.fcu_n_mm2 أو cover_override_mm)".format(
            mark, cover_err))
        return False

    info(u"{}: {}×{}×{} مم | غطاء {} مم ({}) | fcu={}".format(
        mark, fmt(Lx, 0), fmt(Ly, 0), fmt(H, 0), fmt(cover, 0), cover_src,
        (fmt(fcu, 0) + u" من " + fcu_src) if fcu is not None else u"?"))

    # ---- الغطاء الفعلي للحديد (من سطح الخرسانة لسطح السيخ = الغطاء الاسمي)
    c = cover

    def pt(x, y, z):
        """نقطة محلية -> عالمية."""
        p = XYZ(x, y, z)
        try:
            return T.OfPoint(p)
        except Exception:
            return p

    def local_dir(v):
        try:
            return T.OfVector(v)
        except Exception:
            return v

    normal = local_dir(XYZ(0, 0, 1))
    created = []
    bbs = []

    # ---- توزيع الشبكات
    #   كل شبكة: اتجاه السيخ + الاتجاه العمودي اللي بتتوزع عليه
    mats = [
        ("bottom_x", u"سفلي X", 1, 0, Lx, Ly),
        ("bottom_y", u"سفلي Y", 0, 1, Ly, Lx),
        ("top_x",    u"علوي X", 1, 0, Lx, Ly),
        ("top_y",    u"علوي Y", 0, 1, Ly, Lx),
    ]

    #   ترتيب الطبقات: الشبكة الخارجية أقرب للسطح
    def layer_offset(is_bottom, key, dia):
        """مسافة مركز السيخ من سطح الخرسانة."""
        outer = CONFIG["bottom_outer_layer"] if is_bottom else CONFIG["top_outer_layer"]
        this_dir = "X" if key.endswith("_x") else "Y"
        other = "Y" if this_dir == "X" else "X"
        other_dia = None
        pref = ("bottom_" if is_bottom else "top_") + other.lower()
        if specs.get(pref):
            other_dia = specs[pref]["dia_mm"]
        if _s(outer).upper() == this_dir or other_dia is None:
            return c + dia / 2.0
        return c + other_dia + dia / 2.0

    for key, label, dx, dy, along, across in mats:
        spec = specs.get(key)
        if not spec:
            continue
        dia = spec["dia_mm"]
        off = layer_offset(key.startswith("bottom"), key, dia)

        # طول السيخ = البحر - غطاءين
        bar_len_mm = along - 2.0 * c
        if bar_len_mm <= 0:
            err(u"{}: {} طول سالب - اتخطى".format(mark, label))
            continue

        # المنطقة اللي بتتوزع عليها الأسياخ
        array_mm = across - 2.0 * c - dia
        if array_mm <= 0:
            err(u"{}: {} مساحة توزيع سالبة - اتخطى".format(mark, label))
            continue

        # العدد أو التباعد
        if spec["count"]:
            n = int(spec["count"])
            spacing = array_mm / (n - 1) if n > 1 else 0.0
        elif spec["spacing_mm"]:
            s = float(spec["spacing_mm"])
            n = int(array_mm // s) + 1
            n = max(n, 2)
            spacing = array_mm / (n - 1) if n > 1 else 0.0
        else:
            err(u"{}: {} مفيش عدد ولا تباعد في '{}' - اتخطى".format(
                mark, label, spec.get("raw")))
            continue

        if n < 2:
            err(u"{}: {} عدد الأسياخ {} أقل من 2 - اتخطى".format(mark, label, n))
            continue

        if CONFIG["max_bar_spacing_mm"] is not None and spacing > float(CONFIG["max_bar_spacing_mm"]) + 1.0:
            warn(u"{}: {} التباعد {} مم أكبر من الحد {}".format(
                mark, label, fmt(spacing, 0), fmt(float(CONFIG["max_bar_spacing_mm"]), 0)))

        # نقطة البداية (أول سيخ) في الإحداثيات المحلية
        z = (zmin + mm(off)) if key.startswith("bottom") else (zmax - mm(off))
        start_across = (ymin + mm(c + dia / 2.0)) if dy == 0 else (xmin + mm(c + dia / 2.0))
        if dx == 1:      # سيخ على اتجاه X
            p1 = pt(xmin + mm(c), start_across, z)
            p2 = pt(xmax - mm(c), start_across, z)
        else:            # سيخ على اتجاه Y
            p1 = pt(start_across, ymin + mm(c), z)
            p2 = pt(start_across, ymax - mm(c), z)

        try:
            make_bar_set(el, [p1, p2], normal, dia, n, mm(array_mm))
            created.append(u"{} {}T{}×{}".format(label, n, fmt(dia, 0), fmt(bar_len_mm, 0)))
        except Exception as ex:
            err(u"{}: فشل رسم {}: {}".format(mark, label, _s(ex)))
            continue

        # سطر BBS
        rnd = float(CONFIG["report_rounding_mm"] or 0.0)
        cut = bar_len_mm
        if rnd > 0:
            cut = round(bar_len_mm / rnd) * rnd
        weight = (n * (cut / 1000.0) * (3.141592653589793 / 4.0) *
                  (dia ** 2) / 1e6 * STEEL_DENSITY)
        bbs.append(u"{}: {}T{} - عدد {} - طول قص {} مم - تباعد {} مم - وزن ~{} كجم".format(
            label, n, fmt(dia, 0), n, fmt(cut, 0), fmt(spacing, 0), fmt(weight, 1)))

    # ---- الشريط الرابط بين العمودين (خاص بالقاعدة المشتركة)
    strap_specs = {}
    for key in ("strap_bottom", "strap_top", "strap_stirrups"):
        raw, pname = get_param(el, CONFIG["params"][key])
        if not raw:
            continue
        p = parse_bars(raw)
        if p is None:
            err(u"{}: مش فاهم نص '{}' في {} - اتخطى".format(mark, raw, pname))
            continue
        p["raw"] = raw
        p["param"] = pname
        strap_specs[key] = p

    if strap_specs:
        sw = CONFIG["strap_width_mm"]
        if sw is None:
            info(u"{}: فيه بارامترات شريط بس CONFIG.strap_width_mm = None -> "
                 u"حديد الشريط مااترسمش (عرض الشريط مش في الدليل)".format(mark))
        else:
            long_is_x = Lx >= Ly
            strap_len = Lx if long_is_x else Ly
            mid = (ymin + ymax) / 2.0 if long_is_x else (xmin + xmax) / 2.0
            half = mm(float(sw) / 2.0)
            made_strap = 0
            for key, label, z_side in (("strap_bottom", u"شريط سفلي", "bot"),
                                       ("strap_top", u"شريط علوي", "top")):
                spec = strap_specs.get(key)
                if not spec or not spec.get("count"):
                    continue
                sdia = float(spec["dia_mm"])
                sn = int(spec["count"])
                off = c + sdia / 2.0
                z = (zmin + mm(off)) if z_side == "bot" else (zmax - mm(off))
                w0 = mid - half + mm(c + sdia / 2.0)
                w1 = mid + half - mm(c + sdia / 2.0)
                if w1 <= w0:
                    err(u"{}: {} عرض الشريط أصغر من الغطاء - اتخطى".format(mark, label))
                    continue
                arr = to_mm(w1 - w0)
                if long_is_x:
                    q1 = pt(xmin + mm(c), w0, z)
                    q2 = pt(xmax - mm(c), w0, z)
                else:
                    q1 = pt(w0, ymin + mm(c), z)
                    q2 = pt(w0, ymax - mm(c), z)
                try:
                    make_bar_set(el, [q1, q2], normal, sdia, sn, mm(arr))
                    made_strap += 1
                    created.append(u"{} {}T{}".format(label, sn, fmt(sdia, 0)))
                    cut = strap_len - 2.0 * c
                    weight = (sn * (cut / 1000.0) * (math.pi / 4.0) * (sdia ** 2) /
                              1e6 * STEEL_DENSITY)
                    bbs.append(u"{}: {}T{} - عدد {} - طول {} مم - وزن ~{} كجم".format(
                        label, sn, fmt(sdia, 0), sn, fmt(cut, 0), fmt(weight, 1)))
                except Exception as ex:
                    err(u"{}: فشل رسم {}: {}".format(mark, label, _s(ex)))
            st = strap_specs.get("strap_stirrups")
            if st and st.get("dia_mm") and st.get("spacing_mm"):
                try:
                    sdia = float(st["dia_mm"])
                    ssp = float(st["spacing_mm"])
                    z0 = zmin + mm(c + sdia / 2.0)
                    z1 = zmax - mm(c + sdia / 2.0)
                    a0 = mid - mm(float(sw) / 2.0 - c - sdia / 2.0)
                    a1 = mid + mm(float(sw) / 2.0 - c - sdia / 2.0)
                    n_st = int((strap_len - 2.0 * c) // ssp) + 1
                    if n_st < 2:
                        n_st = 2
                    if long_is_x:
                        loop = [pt(xmin + mm(c), a0, z0), pt(xmin + mm(c), a1, z0),
                                pt(xmin + mm(c), a1, z1), pt(xmin + mm(c), a0, z1),
                                pt(xmin + mm(c), a0, z0)]
                        nrm = T.OfVector(XYZ(1, 0, 0))
                    else:
                        loop = [pt(a0, ymin + mm(c), z0), pt(a1, ymin + mm(c), z0),
                                pt(a1, ymin + mm(c), z1), pt(a0, ymin + mm(c), z1),
                                pt(a0, ymin + mm(c), z0)]
                        nrm = T.OfVector(XYZ(0, 1, 0))
                    make_bar_set(el, loop, nrm, sdia, n_st, mm(strap_len - 2.0 * c),
                                 style=RebarStyle.StirrupTie, create_new_shape=True)
                    created.append(u"كانات شريط T{}@{} ×{}".format(
                        fmt(sdia, 0), fmt(ssp, 0), n_st))
                except Exception as ex:
                    err(u"{}: فشل رسم كانات الشريط: {}".format(mark, _s(ex)))

    # ---- الروابط (أسياخ رأسية بتربط الشبكة السفلية بالعلوية)
    tie = specs.get("ties")
    if tie:
        # التباعد: CONFIG، وإلا التباعد المكتوب في البارامتر نفسه (T10@400)
        tie_spacing = CONFIG["tie_spacing_mm"]
        if tie_spacing is None:
            tie_spacing = tie.get("spacing_mm")
        missing = []
        if tie_spacing is None:
            missing.append(u"tie_spacing_mm")
        if CONFIG["tie_leg_mm"] is None:
            missing.append(u"tie_leg_mm")
        if missing:
            warn(u"{}: فيه بارامتر روابط ({}) بس {} فاضية في CONFIG - "
                 u"الروابط مااترسمتش (القيم مش في الدليل)".format(
                     mark, tie.get("param"), u" و".join(missing)))
        else:
            try:
                tie_dia = CONFIG["tie_dia_mm"]
                if tie_dia is None:
                    tie_dia = tie.get("dia_mm")      # من البارامتر نفسه
                if tie_dia is None:
                    # قاعدة الأعمدة بند 13-4: ربع أكبر سيخ طولي وبحد أدنى 8مم
                    tie_dia = max(float(CONFIG["tie_dia_min_mm"]),
                                  math.ceil((max_dia or 8.0) / 4.0))
                tie_dia = float(tie_dia)
                sp = float(tie_spacing)
                leg = float(CONFIG["tie_leg_mm"])

                bot_key = "bottom_" + _s(CONFIG["bottom_outer_layer"]).lower()
                top_key = "top_" + _s(CONFIG["top_outer_layer"]).lower()
                bot_dia = specs[bot_key]["dia_mm"] if specs.get(bot_key) else tie_dia
                top_dia = specs[top_key]["dia_mm"] if specs.get(top_key) else tie_dia

                z_bot = zmin + mm(c + bot_dia / 2.0)
                z_top = zmax - mm(c + top_dia / 2.0)
                y0 = ymin + mm(c + tie_dia / 2.0)
                x0 = xmin + mm(c + tie_dia / 2.0)
                span_x = Lx - 2.0 * c - tie_dia
                span_y = Ly - 2.0 * c - tie_dia
                nx = int(span_x // sp) + 1
                ny = int(span_y // sp) + 1
                tie_normal = local_dir(XYZ(0, 1, 0))

                made = 0
                for i in range(nx):
                    x = x0 + mm(i * sp)
                    pts = [pt(x - mm(leg), y0, z_bot), pt(x, y0, z_bot),
                           pt(x, y0, z_top), pt(x + mm(leg), y0, z_top)]
                    try:
                        make_bar_set(el, pts, tie_normal, tie_dia, ny, mm(span_y),
                                     style=RebarStyle.StirrupTie,
                                     create_new_shape=True)
                        made += 1
                    except Exception as ex:
                        err(u"{}: فشل رسم صف روابط: {}".format(mark, _s(ex)))
                        break
                if made:
                    total = made * ny
                    tie_len = (z_top - z_bot) * MM_PER_FT + 2.0 * leg
                    created.append(u"روابط {}T{}×{}".format(
                        total, fmt(tie_dia, 0), fmt(tie_len, 0)))
                    bbs.append(u"روابط: {} سيخ T{} - طول {} مم - تباعد {} مم".format(
                        total, fmt(tie_dia, 0), fmt(tie_len, 0), fmt(sp, 0)))
            except Exception as ex:
                err(u"{}: خطأ في الروابط: {}".format(mark, _s(ex)))

    if bbs:
        for line in bbs:
            LOG.append(u"      - " + line)

    if created:
        ok(u"{}: اترسم {}".format(mark, u"، ".join(created)))
        return True
    return False


# ============================================================================
#  7) التنفيذ
# ============================================================================
def main():
    apply_inputs()
    if doc is None:
        return u"مفيش مشروع مفتوح في ريفيت."

    ids = None
    try:
        ids = uidoc.Selection.GetElementIds()
    except Exception:
        ids = None
    if ids is None or ids.Count == 0:
        return (u"اختار القواعد الأول: Select القواعد في ريفيت ثم شغّل السكريبت تاني.\n"
                u"السكريبت مش بياخد أي مدخلات غير العناصر المحددة.")

    elements = []
    for eid in ids:
        el = doc.GetElement(eid)
        if el is not None:
            elements.append(el)

    info(u"عناصر محددة: {}".format(len(elements)))

    # فحص القيم الكودية الناقصة (مرة واحدة قبل الشغل)
    if CONFIG["ld_mm"] is None:
        info(u"CONFIG.ld_mm = None: فحص طول التماسك متوقف (الدليل بيحيل للكود 1-5-2-4)")
    if CONFIG["hook_extension_s_mm"] is None:
        info(u"CONFIG.hook_extension_s_mm = None: مفيش جنشات في الشبكات (الدليل معطاه صورة)")

    done = 0
    _tr = Transaction(doc, u"STRUCTRA")
    _tr.Start()
    try:
        for el in elements:
            try:
                if reinforce_footing(el):
                    done += 1
            except Exception as ex:
                err(u"خطأ غير متوقع في عنصر {}: {}".format(
                    _s(getattr(el, "Id", "?")), _s(ex)))
        _tr.Commit()
    except Exception:
        if _tr.HasStarted():
            _tr.RollBack()
        raise

    LOG.append(u"")
    ok(u"خلص: {} قاعدة من {}".format(done, len(elements)))
    if done == 0:
        LOG.append(u"راجع رسائل الخطأ فوق - غالباً البارامترات بأسماء تانية أو fcu مش محدد.")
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
