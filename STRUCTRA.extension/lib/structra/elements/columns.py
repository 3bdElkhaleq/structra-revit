from structra.revit_compat import element_id_int
# -*- coding: utf-8 -*-
# ============================================================================
#  تسليح الأعمدة
#  محرك STRUCTRA — اتولد من 02_columns_rebar.py (نفس المنطق، من غير هيدر دينامو).
#  بينادي عليه من زرار الإضافة: run(doc, uidoc, overrides)
# ============================================================================

from structra.units import MM_PER_FT
import math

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
    "exposure_class": "II",       # I/II/III/IV  (⚠ "II" اختيار افتراضي مني)
    "fcu_n_mm2": None,            # None = يقراها من العنصر / اسم المادة
    "cover_override_mm": None,
    #      مقاومة الحريق: 0.5 / 1.0 / 1.5 / 2.0 / 3.0 / 4.0 ساعة
    #      None = مفيش فحص حريق (ويستخدم جدول 4-13 بس)
    "fire_rating_h": None,

    # ---- الانحناءات: بند (3-3) - PDF 13 / مطبوعة 12
    "steel_type": "hss",
    "bend_factor_mild": 4.0,
    "bend_factor_hss_le25": 6.0,
    "bend_factor_hss_gt25": 8.0,
    #      الطول المضاف للجنش S: جدول (3-2) - صورة بدون أرقام في الدليل.
    #      None = الكانة بتتعمل مقفولة بدون جنش، والسكريبت بيقولك كده.
    "hook_extension_s_mm": None,

    # ---- التراكب: بند (4-3) - PDF 15 / مطبوعة 14
    "lap_factor_ribbed": 1.70,
    "lap_min_ribbed_mm": 200.0,
    "lap_factor_plain": 1.50,
    "lap_min_plain_mm": 150.0,
    "bar_surface": "ribbed",
    #      طول التماسك Ld: مش في الدليل (الكود بند 1-5-2-4).
    #      None = الأسياخ بتترسم متصلة، ومفيش تقسيم تراكب.
    "ld_mm": None,

    # ---- قواعد الأعمدة من الدليل
    "min_long_dia_mm": 12.0,        # بند 13-2: أدنى قطر للأسياخ الطولية
    "max_long_spacing_mm": 300.0,   # بند 13-2: أقصى مسافة بين الأسياخ الطولية
    "tie_dia_min_mm": 8.0,          # بند 13-4: أدنى قطر كانة
    "tie_dia_factor": 0.25,         # بند 13-4: ربع أكبر سيخ طولي
    "tie_spacing_factor": 15.0,     # بند 13-4: 15× أصغر سيخ طولي
    "tie_spacing_max_mm": 300.0,    # بند 13-4
    "tie_spacing_mm": None,         # override يدوي (None = قاعدة البند)
    "tie_dia_mm": None,             # override يدوي (None = قاعدة البند)

    # ---- أسماء البارامترات
    "params": {
        "mark": [u"Mark", u"علامة", u"العلامة", u"Type Mark", u"رقم العمود"],
        "vertical": [u"STRUCTRA_BarsX", u"Vertical Bars", u"تسليح رأسي", u"الرأسي", u"الاسياخ الراسية",
                     u"Longitudinal Bars", u"التسليح الطولي", u"رأسي"],
        "vertical_y": [u"STRUCTRA_BarsY", u"Vertical Bars Y", u"تسليح رأسي Y",
                       u"الرأسي Y", u"Longitudinal Bars Y"],
        "ties": [u"STRUCTRA_Ties", u"Ties", u"الكانات", u"كانات", u"Stirrups", u"روابط"],
        "shape": [u"Section Shape", u"شكل المقطع", u"نوع المقطع"],
    },
}

# جدول (4-13) - PDF 75 / مطبوعة 74  (قسم التعرض, fcu>25) -> الغطاء مم
COVER_TABLE = {
    ("I",   False): 25.0, ("I",   True): 20.0,
    ("II",  False): 30.0, ("II",  True): 25.0,
    ("III", False): 35.0, ("III", True): 30.0,
    ("IV",  False): 45.0, ("IV", True): 40.0,
}

# جدول (13-2) مقاومة الحريق - PDF 76 / مطبوعة 75
#   (مقيم الحريق بالساعات, أقل بعد للعمود مم, غطاء تسليح العمود مم)
FIRE_TABLE = [
    (0.5, 200.0, 20.0),
    (1.0, 200.0, 20.0),
    (1.5, 250.0, 20.0),
    (2.0, 300.0, 25.0),
    (3.0, 400.0, 25.0),
    (4.0, 450.0, 25.0),
]
#  ملاحظة الجدول: يمكن تقليل الغطاء إلى 15مم لو أكبر مقاس ركام ≤ 15مم.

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

import re

def parse_bars(text):
    """5T16 / 8Ø16 / ٨T١٦ / T10@150 -> dict(count, spacing_mm, dia_mm)."""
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


def cover_for(fcu, max_dia, least_dim):
    """الغطاء = الأكبر من: جدول 4-13، غطاء مقاومة الحريق (13-2)، قطر أكبر سيخ."""
    notes = []
    if CONFIG["cover_override_mm"] is not None:
        cover = float(CONFIG["cover_override_mm"])
        notes.append(u"CONFIG.cover_override_mm")
    else:
        if fcu is None:
            return None, u"محتاج fcu (CONFIG.fcu_n_mm2 أو بارامتر/مادة على العنصر)"
        cls = _s(CONFIG["exposure_class"]).strip().upper()
        key = (cls, fcu > 25.0)
        if key not in COVER_TABLE:
            return None, u"قسم تعرض غير معروف: " + cls
        cover = COVER_TABLE[key]
        notes.append(u"جدول 4-13 (تعرض {}، fcu={})".format(cls, fmt(fcu, 0)))

    # مقاومة الحريق - جدول 13-2
    fr = CONFIG["fire_rating_h"]
    if fr is not None:
        row = None
        for r in FIRE_TABLE:
            if abs(r[0] - float(fr)) < 1e-6:
                row = r
                break
        if row is None:
            warn(u"مقيم حريق {} ساعة مش في جدول 13-2".format(fmt(float(fr), 1)))
        else:
            if least_dim is not None and least_dim < row[1]:
                warn(u"أصغر بعد في المقطع {} مم أقل من {} مم المطلوبة لمقاومة حريق {} ساعة"
                     .format(fmt(least_dim, 0), fmt(row[1], 0), fmt(row[0], 1)))
            if row[2] > cover:
                cover = row[2]
            notes.append(u"جدول 13-2 (حريق {} ساعة)".format(fmt(row[0], 1)))

    if max_dia is not None and max_dia > cover:
        cover = max_dia
        notes.append(u"رفع لقطر أكبر سيخ {}".format(fmt(max_dia, 0)))
    return cover, u" + ".join(notes)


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
#  5) توزيع الأسياخ الرأسية على المقطع
# ============================================================================
def vertical_positions(n, x0, x1, y0, y1):
    """4 أركان + الباقي موزع على الوشين الطوليين (بيتكرر صح للأعداد الفردية).
       بيرجع قائمة (x, y) ونص وصف للتوزيع."""
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    rem = int(n) - 4
    if rem <= 0:
        return pts, u"أركان فقط"
    lx = x1 - x0
    ly = y1 - y0
    # الوش الطولي = الأطول
    long_is_x = lx >= ly
    per_side = rem // 2
    extra = rem % 2
    if long_is_x:
        for i in range(per_side):
            t = float(i + 1) / (per_side + 1)
            x = x0 + t * lx
            pts.append((x, y0))
            pts.append((x, y1))
        if extra:
            pts.append(((x0 + x1) / 2.0, y0))
    else:
        for i in range(per_side):
            t = float(i + 1) / (per_side + 1)
            y = y0 + t * ly
            pts.append((x0, y))
            pts.append((x1, y))
        if extra:
            pts.append((x0, (y0 + y1) / 2.0))
    return pts, u"4 أركان + {} موزعة على الوش الطولي".format(rem)


def positions_per_face(nx, ny, x0, x1, y0, y1):
    """توزيع اتجاهين: nx على الوشين الموازيين لاتجاه X، ny على الوشين التانيين.

    الأركان بتتحسب مرة واحدة، فالإجمالي = 2×nx + 2×ny − 4.
    """
    lx = x1 - x0
    ly = y1 - y0
    pts = {}

    def put(x, y):
        pts[(round(x, 6), round(y, 6))] = (x, y)

    for k in range(int(nx)):
        t = 0.0 if int(nx) == 1 else float(k) / (int(nx) - 1)
        x = x0 + t * lx
        put(x, y0)
        put(x, y1)
    for k in range(1, int(ny) - 1):
        t = float(k) / (int(ny) - 1)
        y = y0 + t * ly
        put(x0, y)
        put(x1, y)
    out = [pts[k] for k in sorted(pts.keys())]
    note = (u"اتجاه X: {} سيخ على الوشين + اتجاه Y: {} سيخ على الوشين "
            u"(الأركان مرة واحدة)").format(int(nx), int(ny))
    return out, note


# ============================================================================
#  6) تسليح عمود واحد
# ============================================================================
def reinforce_column(el):
    if skip_if_done(el):
        return False
    mark, _ = get_param(el, CONFIG["params"]["mark"])
    if not mark:
        mark = u"(بدون علامة)"

    # مقطع دائري؟ (لو فيه بارامتر بشكل المقطع)
    shape_val, shape_pname = get_param(el, CONFIG["params"]["shape"])
    if shape_val and (u"round" in shape_val.lower() or u"دائر" in shape_val):
        warn(u"{}: مقطع دائري ({}) - السكريبت ده بيعمل المقاطع المستطيلة بس"
             .format(mark, shape_pname))
        return False

    ext = local_extents(el)
    if ext is None:
        err(u"{}: مش لاقي هندسة صلبة - اتخطى".format(mark))
        return False
    xmin, xmax, ymin, ymax, zmin, zmax, T = ext
    Lx = to_mm(xmax - xmin)
    Ly = to_mm(ymax - ymin)
    H = to_mm(zmax - zmin)
    if Lx < 150 or Ly < 150 or H < 200:
        err(u"{}: أبعاد غير منطقية {}×{}×{} مم - اتخطى".format(
            mark, fmt(Lx, 0), fmt(Ly, 0), fmt(H, 0)))
        return False
    least = min(Lx, Ly)

    # ---- التسليح
    vraw, vname = get_param(el, CONFIG["params"]["vertical"])
    if not vraw:
        err(u"{}: مفيش تسليح رأسي مكتوب على العنصر — دورت على: {}".format(
            mark, u"، ".join(CONFIG["params"]["vertical"])))
        names = all_param_names(el)
        if names:
            info(u"بارامترات {}: {}".format(mark, u" | ".join(names[:40])))
        return False
    vspec = parse_bars(vraw)
    if vspec is None or not vspec.get("dia_mm"):
        err(u"{}: مش فاهم نص التسليح الرأسي '{}' ({}) - اتخطى".format(mark, vraw, vname))
        return False
    if not vspec.get("count"):
        err(u"{}: التسليح الرأسي '{}' مكتوب من غير عدد - محتاج عدد زي 8T16".format(mark, vraw))
        return False
    n = int(vspec["count"])
    db = float(vspec["dia_mm"])

    # اتجاه Y (اختياري): لو مكتوب، بنوزع الاتجاهين على الوشين
    yraw, yname = get_param(el, CONFIG["params"].get("vertical_y") or [])
    yspec = parse_bars(yraw) if yraw else None
    if yspec is not None and yspec.get("count") and yspec.get("dia_mm"):
        ny = int(yspec["count"])
        dby = float(yspec["dia_mm"])
    else:
        ny, dby = n, db

    traw, tname = get_param(el, CONFIG["params"]["ties"])
    tspec = parse_bars(traw) if traw else None
    if traw and tspec is None:
        warn(u"{}: مش فاهم نص الكانات '{}' - هستخدم قواعد الدليل".format(mark, traw))

    # ---- فحوص الدليل
    if db < float(CONFIG["min_long_dia_mm"]):
        warn(u"{}: قطر التسليح {} مم أقل من الحد الأدنى {} مم (بند 13-2)".format(
            mark, fmt(db, 0), fmt(float(CONFIG["min_long_dia_mm"]), 0)))
    if n < 4:
        err(u"{}: عدد الأسياخ {} أقل من 4 - اتخطى".format(mark, n))
        return False

    # ---- الغطاء
    fcu, fcu_src = detect_fcu(el)
    cover, cover_src = cover_for(fcu, db, least)
    if cover is None:
        err(u"{}: الغطاء مش معروف - {} (حدد CONFIG.fcu_n_mm2)".format(mark, cover_src))
        return False

    # ---- قطر ومسافة الكانة (بند 13-4)
    tie_dia = CONFIG["tie_dia_mm"]
    tie_src = u"CONFIG"
    if tie_dia is None:
        tie_dia = max(float(CONFIG["tie_dia_min_mm"]),
                      float(CONFIG["tie_dia_factor"]) * db)
        tie_dia = math.ceil(tie_dia)
        tie_src = u"بند 13-4 (ربع أكبر سيخ بحد أدنى 8مم)"
    if tspec and tspec.get("dia_mm"):
        if tspec["dia_mm"] < tie_dia - 0.01:
            warn(u"{}: قطر الكانة في الشيت {} مم أقل من الحد الأدنى {} مم (بند 13-4)"
                 .format(mark, fmt(tspec["dia_mm"], 0), fmt(tie_dia, 0)))
        tie_dia = float(tspec["dia_mm"])
        tie_src = u"من الشيت ({})".format(tname)

    tie_sp = CONFIG["tie_spacing_mm"]
    tie_sp_src = u"CONFIG"
    if tie_sp is None:
        tie_sp = min(float(CONFIG["tie_spacing_factor"]) * db, least,
                     float(CONFIG["tie_spacing_max_mm"]))
        tie_sp_src = u"بند 13-4 (15×أصغر سيخ / أصغر بعد / 300مم)"
    if tspec and tspec.get("spacing_mm"):
        if tspec["spacing_mm"] > tie_sp + 0.01:
            warn(u"{}: مسافة الكانات في الشيت {} مم أكبر من المسموح {} مم (بند 13-4)"
                 .format(mark, fmt(tspec["spacing_mm"], 0), fmt(tie_sp, 0)))
        tie_sp = float(tspec["spacing_mm"])
        tie_sp_src = u"من الشيت ({})".format(tname)

    info(u"{}: {}×{}×{} مم | غطاء {} مم ({}) | رأسي {}T{} | كانات T{}@{} ({})".format(
        mark, fmt(Lx, 0), fmt(Ly, 0), fmt(H, 0), fmt(cover, 0), cover_src,
        n, fmt(db, 0), fmt(tie_dia, 0), fmt(tie_sp, 0), tie_sp_src))

    def pt(x, y, z):
        p = XYZ(x, y, z)
        try:
            return T.OfPoint(p)
        except Exception:
            return p

    normal_z = XYZ(0, 0, 1)
    try:
        normal_z = T.OfVector(XYZ(0, 0, 1))
    except Exception:
        pass

    # ---- توزيع الأسياخ الرأسية (جوه الكانة)
    inset = mm(cover + tie_dia + max(db, dby) / 2.0)
    bx0, bx1 = xmin + inset, xmax - inset
    by0, by1 = ymin + inset, ymax - inset
    if bx1 <= bx0 or by1 <= by0:
        err(u"{}: المقطع صغير على التسليح والغطاء - اتخطى".format(mark))
        return False

    two_way = (ny != n) or (abs(dby - db) > 0.01)
    if two_way:
        positions, dist_note = positions_per_face(n, ny, bx0, bx1, by0, by1)
    else:
        positions, dist_note = vertical_positions(n, bx0, bx1, by0, by1)
    want = (2 * n + 2 * ny - 4) if two_way else n
    if len(positions) != want:
        warn(u"{}: عدد المواضع {} مش مطابق للعدد المطلوب {}".format(
            mark, len(positions), want))

    # فحص أقصى مسافة على الوشوش (بند 13-2: أقصى مسافة بين الأسياخ 300مم)
    try:
        worst = 0.0
        groups_x = {}
        groups_y = {}
        for (px, py) in positions:
            groups_x.setdefault(round(px * MM_PER_FT, 1), []).append(py * MM_PER_FT)
            groups_y.setdefault(round(py * MM_PER_FT, 1), []).append(px * MM_PER_FT)
        for grp in list(groups_x.values()) + list(groups_y.values()):
            grp = sorted(grp)
            for i in range(len(grp) - 1):
                worst = max(worst, grp[i + 1] - grp[i])
        if worst > float(CONFIG["max_long_spacing_mm"]) + 1.0:
            warn(u"{}: أقصى مسافة بين الأسياخ {} مم أكبر من {} مم (بند 13-2) - "
                 u"زود العدد".format(mark, fmt(worst, 0),
                                     fmt(float(CONFIG["max_long_spacing_mm"]), 0)))
    except Exception:
        pass

    # ---- التراكب (بند 4-3)
    ld = CONFIG["ld_mm"]
    lap = None
    if ld is not None:
        if _s(CONFIG["bar_surface"]).lower() == "plain":
            lap = max(float(CONFIG["lap_factor_plain"]) * float(ld),
                      float(CONFIG["lap_min_plain_mm"]))
        else:
            lap = max(float(CONFIG["lap_factor_ribbed"]) * float(ld),
                      float(CONFIG["lap_min_ribbed_mm"]))
    else:
        info(u"{}: CONFIG.ld_mm = None -> الأسياخ هتترسم متصلة (طول التراكب "
             u"مش معروف: بند 4-3 بيحيل للكود 1-5-2-4)".format(mark))

    made = 0
    bars = []
    for (px, py) in positions:
        # الأسياخ اللي على وشي X بتاخد قطر اتجاه X، والباقي قطر اتجاه Y
        on_x = (abs(py - by0) < 1e-6) or (abs(py - by1) < 1e-6)
        bars.append((px, py, db if (on_x or not two_way) else dby))
    for (px, py, d_i) in bars:
        if lap is None:
            runs = [(zmin, zmax)]
        else:
            mid = (zmin + zmax) / 2.0
            half = mm(lap) / 2.0
            runs = [(zmin, mid + half), (mid - half, zmax)]
        for (z1, z2) in runs:
            if z2 - z1 < mm(50):
                continue
            try:
                make_bar_set(el, [pt(px, py, z1), pt(px, py, z2)], normal_z, d_i, 1, 0.0)
                made += 1
            except Exception as ex:
                err(u"{}: فشل رسم سيخ رأسي: {}".format(mark, _s(ex)))
                break

    # ---- الكانات (شكل مقفول)
    tie_made = 0
    hook_s = CONFIG["hook_extension_s_mm"]
    try:
        cx0, cx1 = xmin + mm(cover + tie_dia / 2.0), xmax - mm(cover + tie_dia / 2.0)
        cy0, cy1 = ymin + mm(cover + tie_dia / 2.0), ymax - mm(cover + tie_dia / 2.0)
        nties = int(H // tie_sp) + 1
        if nties < 2:
            nties = 2
        loop = [pt(cx0, cy0, zmin), pt(cx1, cy0, zmin),
                pt(cx1, cy1, zmin), pt(cx0, cy1, zmin), pt(cx0, cy0, zmin)]
        if hook_s is not None:
            # جنش 135° بسيط في آخر ضلع بطول S
            leg = mm(float(hook_s))
            loop.append(pt(cx0 + leg, cy0 + leg * 0.4, zmin))
        make_bar_set(el, loop, normal_z, tie_dia, nties, mm(H),
                     style=RebarStyle.StirrupTie, create_new_shape=True)
        tie_made = nties
        if hook_s is None:
            info(u"{}: الكانة مقفولة بدون جنش - طول الجنش S مش في الدليل "
                 u"(جدول 3-2 صورة). املا CONFIG.hook_extension_s_mm لو عندك الرقم"
                 .format(mark))
    except Exception as ex:
        err(u"{}: فشل رسم الكانات: {}".format(mark, _s(ex)))

    # ---- التقرير
    if made:
        bar_len = (H if lap is None else H + lap)
        weight = 0.0
        for (_px, _py, _d) in bars:
            weight += ((bar_len / 1000.0) * (math.pi / 4.0) * (_d ** 2) / 1e6 *
                       STEEL_DENSITY)
        ok(u"{}: {} سيخ رأسي (T{} / T{}) ({}، طول {} مم{}) | {} كانة T{}@{} | وزن رأسي ~{} كجم".format(
            mark, made, fmt(db, 0), fmt(dby, 0), dist_note, fmt(bar_len, 0),
            (u" + تراكب " + fmt(lap, 0) if lap else u" متصل"), tie_made,
            fmt(tie_dia, 0), fmt(tie_sp, 0), fmt(weight, 1)))
        return True
    return False


# ============================================================================
#  7) التنفيذ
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
        return (u"اختار الأعمدة الأول: Select في ريفيت ثم شغّل السكريبت تاني.")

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
                if reinforce_column(el):
                    done += 1
            except Exception as ex:
                err(u"خطأ غير متوقع: {}".format(_s(ex)))
        _tr.Commit()
    except Exception:
        if _tr.HasStarted():
            _tr.RollBack()
        raise

    LOG.append(u"")
    ok(u"خلص: {} عمود من {}".format(done, len(elements)))
    if done == 0:
        LOG.append(u"راجع رسائل الخطأ فوق - غالباً أسماء البارامترات أو fcu.")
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
