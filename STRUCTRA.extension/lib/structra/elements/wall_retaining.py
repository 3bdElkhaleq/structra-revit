from structra.revit_compat import element_id_int
# -*- coding: utf-8 -*-
# ============================================================================
#  تسليح الحوائط الساندة
#  محرك STRUCTRA — اتولد من 11_retaining_wall_rebar.py (نفس المنطق، من غير هيدر دينامو).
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
    #      ⚠ حائط ملامس للتربة غالباً قسم III أو IV (غطاء 30/40مم لو fcu>25)
    "exposure_class": "II",       # I/II/III/IV  (⚠ "II" اختياري مني - راجعه)
    "fcu_n_mm2": None,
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
    "ld_mm": None,                 # Ld مش في الدليل

    # ---- تقريب أطوال القص في التقرير
    "report_rounding_mm": 5.0,

    # ---- أسماء البارامترات
    "params": {
        "mark": [u"Mark", u"علامة", u"العلامة", u"Type Mark", u"رقم الحائط"],
        "vert_front": [u"STRUCTRA_BarsX", u"Vertical Bars Front", u"رأسي وش أمامي", u"رأسي أمامي",
                       u"Vertical Bars", u"الرأسي", u"تسليح رأسي"],
        "vert_back": [u"Vertical Bars Back", u"رأسي وش خلفي", u"رأسي خلفي"],
        "horiz_front": [u"STRUCTRA_BarsY", u"Horizontal Bars Front", u"أفقي وش أمامي", u"أفقي أمامي",
                        u"Horizontal Bars", u"الأفقي", u"تسليح أفقي"],
        "horiz_back": [u"Horizontal Bars Back", u"أفقي وش خلفي", u"أفقي خلفي"],
        "ties": [u"STRUCTRA_Ties", u"Ties", u"الروابط", u"روابط", u"Stirrups", u"كانات"],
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
                 u"٥": u"5", u"٦": u"6", u"٧": u"7", u"٨": u"8", u"٩": u"9"}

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
    try:
        inv = T.Inverse if T is not None else None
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
        bt.StandardBendDiameter = mm(bend_factor(dia_mm) * dia_mm)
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
#  5) تسليح حائط
# ============================================================================
def reinforce_wall(el):
    if skip_if_done(el):
        return False
    mark, _ = get_param(el, CONFIG["params"]["mark"])
    if not mark:
        mark = u"(بدون علامة)"

    ext = local_extents(el)
    if ext is None:
        err(u"{}: مش لاقي هندسة صلبة - اتخطى".format(mark))
        return False
    xmin, xmax, ymin, ymax, zmin, zmax, T = ext
    lx = to_mm(xmax - xmin)
    ly = to_mm(ymax - ymin)
    h = to_mm(zmax - zmin)
    # الطول = الاتجاه الأفقي الأطول، السماكة = الأقصر
    if lx >= ly:
        L, thk, length_is_x = lx, ly, True
    else:
        L, thk, length_is_x = ly, lx, False
    if L < 500 or thk < 100 or h < 500:
        err(u"{}: أبعاد غير منطقية طول {} سماكة {} ارتفاع {} - اتخطى".format(
            mark, fmt(L, 0), fmt(thk, 0), fmt(h, 0)))
        return False

    specs = {}
    for key in ("vert_front", "vert_back", "horiz_front", "horiz_back", "ties"):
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

    if not any(specs.get(k) for k in ("vert_front", "vert_back",
                                      "horiz_front", "horiz_back")):
        err(u"{}: مفيش تسليح مقروء على العنصر — املا حقول التسليح في الفورم "
            u"(أو اكتبه في STRUCTRA_Bars*)".format(mark))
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

    info(u"{}: طول {} × سماكة {} × ارتفاع {} مم | غطاء {} مم ({})".format(
        mark, fmt(L, 0), fmt(thk, 0), fmt(h, 0), fmt(cover, 0), cover_src))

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
    made = []

    # الوش الأمامي = ymin، الخلفي = ymax (لو الطول في X)
    faces = []
    if length_is_x:
        faces = [(u"أمامي", ymin + mm(c), +1), (u"خلفي", ymax - mm(c), -1)]
    else:
        faces = [(u"أمامي", xmin + mm(c), +1), (u"خلفي", xmax - mm(c), -1)]

    for face_name, face_off, sign in faces:
        # ---- رأسي
        key = "vert_front" if sign > 0 else "vert_back"
        spec = specs.get(key)
        if spec is None and sign < 0:
            spec = specs.get("vert_front")   # لو مفيش خلفي، نستخدم نفس التسليح
        if spec:
            dia = float(spec["dia_mm"])
            array_mm = L - 2.0 * c - dia
            if array_mm > 0:
                if spec.get("count"):
                    n = int(spec["count"])
                elif spec.get("spacing_mm"):
                    n = max(int(array_mm // float(spec["spacing_mm"])) + 1, 2)
                else:
                    n = 0
                if n >= 2:
                    spacing = array_mm / (n - 1)
                    bar_len = h - 2.0 * c
                    fo = face_off + sign * mm(dia / 2.0)   # مركز السيخ جوه الوش
                    if length_is_x:
                        p1 = pt(xmin + mm(c + dia / 2.0), fo, zmin + mm(c))
                        p2 = pt(xmin + mm(c + dia / 2.0), fo, zmax - mm(c))
                    else:
                        p1 = pt(fo, ymin + mm(c + dia / 2.0), zmin + mm(c))
                        p2 = pt(fo, ymin + mm(c + dia / 2.0), zmax - mm(c))
                    try:
                        make_bar_set(el, [p1, p2], normal, dia, n, mm(array_mm))
                        made.append(u"رأسي {} {}T{}".format(face_name, n, fmt(dia, 0)))
                        weight = (n * (bar_len / 1000.0) * (math.pi / 4.0) *
                                  (dia ** 2) / 1e6 * STEEL_DENSITY)
                        LOG.append(u"      - رأسي {}: {}T{} - عدد {} - طول {} مم - تباعد {} مم - وزن ~{} كجم".format(
                            face_name, n, fmt(dia, 0), n, fmt(bar_len, 0),
                            fmt(spacing, 0), fmt(weight, 1)))
                    except Exception as ex:
                        err(u"{}: فشل رسم الرأسي {}: {}".format(mark, face_name, _s(ex)))

        # ---- أفقي
        key = "horiz_front" if sign > 0 else "horiz_back"
        spec = specs.get(key)
        if spec is None and sign < 0:
            spec = specs.get("horiz_front")
        if spec:
            dia = float(spec["dia_mm"])
            array_mm = h - 2.0 * c - dia
            if array_mm > 0:
                if spec.get("count"):
                    n = int(spec["count"])
                elif spec.get("spacing_mm"):
                    n = max(int(array_mm // float(spec["spacing_mm"])) + 1, 2)
                else:
                    n = 0
                if n >= 2:
                    spacing = array_mm / (n - 1)
                    bar_len = L - 2.0 * c
                    fo = face_off + sign * mm(dia / 2.0)
                    if length_is_x:
                        p1 = pt(xmin + mm(c), fo, zmin + mm(c + dia / 2.0))
                        p2 = pt(xmax - mm(c), fo, zmin + mm(c + dia / 2.0))
                    else:
                        p1 = pt(fo, ymin + mm(c), zmin + mm(c + dia / 2.0))
                        p2 = pt(fo, ymax - mm(c), zmin + mm(c + dia / 2.0))
                    try:
                        make_bar_set(el, [p1, p2], normal, dia, n, mm(array_mm))
                        made.append(u"أفقي {} {}T{}".format(face_name, n, fmt(dia, 0)))
                        weight = (n * (bar_len / 1000.0) * (math.pi / 4.0) *
                                  (dia ** 2) / 1e6 * STEEL_DENSITY)
                        LOG.append(u"      - أفقي {}: {}T{} - عدد {} - طول {} مم - تباعد {} مم - وزن ~{} كجم".format(
                            face_name, n, fmt(dia, 0), n, fmt(bar_len, 0),
                            fmt(spacing, 0), fmt(weight, 1)))
                    except Exception as ex:
                        err(u"{}: فشل رسم الأفقي {}: {}".format(mark, face_name, _s(ex)))

    # ---- روابط بين الوشين
    tie = specs.get("ties")
    if tie and tie.get("dia_mm") and tie.get("spacing_mm"):
        try:
            tdia = float(tie["dia_mm"])
            tsp = float(tie["spacing_mm"])
            span = thk - 2.0 * c
            if span > 0:
                arr_mm = L - 2.0 * c - tdia
                n = max(int(arr_mm // tsp) + 1, 2)
                if length_is_x:
                    p1 = pt(xmin + mm(c + tdia / 2.0), ymin + mm(c), zmin + mm(c + tdia / 2.0))
                    p2 = pt(xmin + mm(c + tdia / 2.0), ymax - mm(c), zmin + mm(c + tdia / 2.0))
                else:
                    p1 = pt(xmin + mm(c), ymin + mm(c + tdia / 2.0), zmin + mm(c + tdia / 2.0))
                    p2 = pt(xmax - mm(c), ymin + mm(c + tdia / 2.0), zmin + mm(c + tdia / 2.0))
                make_bar_set(el, [p1, p2], normal, tdia, n, mm(arr_mm))
                made.append(u"روابط {}T{} ×{}".format(n, fmt(tdia, 0), n))
        except Exception as ex:
            err(u"{}: فشل رسم الروابط: {}".format(mark, _s(ex)))
    elif tie:
        info(u"{}: الروابط محتاجة قطر وتباعد في الشيت (زي T10@600)".format(mark))

    if CONFIG["ld_mm"] is None:
        info(u"{}: امتداد التسليح بطول التماسك متوقف - Ld مش في الدليل".format(mark))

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
        return u"اختار الحوائط الأول: Select في ريفيت ثم شغّل السكريبت تاني."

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
                if reinforce_wall(el):
                    done += 1
            except Exception as ex:
                err(u"خطأ غير متوقع: {}".format(_s(ex)))
        _tr.Commit()
    except Exception:
        if _tr.HasStarted():
            _tr.RollBack()
        raise

    LOG.append(u"")
    ok(u"خلص: {} حائط من {}".format(done, len(elements)))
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
