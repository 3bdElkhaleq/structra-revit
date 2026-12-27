from structra.revit_compat import element_id_int
# -*- coding: utf-8 -*-
# ============================================================================
#  حساب الشدات
#  محرك STRUCTRA — اتولد من 10_formwork_areas.py (نفس المنطق، من غير هيدر دينامو).
#  بينادي عليه من زرار الإضافة: run(doc, uidoc, overrides)
# ============================================================================


from structra.units import MM_PER_FT, m2_to_internal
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
    # ---- مدخلات دينامو (Is Input): لو النود عليه مدخلات بتغلب القيم دي
    "dynamo_inputs": {"exposure_class": 0, "fcu_n_mm2": 1, "ld_mm": 2},
    # يكتب المساحة في بارامتر العنصر لو موجود (مش بيضيف بارامتر جديد)
    "write_to_parameter": True,
    "param_names": [u"Formwork Area", u"مساحة الشدة", u"الشدة", u"Formwork",
                    u"Formwork Area m2"],
    # خصم سماكة البلاطة من ارتفاع العمود؟ (لو True لازم تحدد السماكة)
    "deduct_slab_thickness_from_columns": False,
    "slab_thickness_mm": None,
    # خصم سماكة البلاطة من عمق الكمرة؟
    "deduct_slab_thickness_from_beams": False,
    # تقريب المساحات في التقرير (م²)
    "round_m2": 2,
}


# ============================================================================
#  2) أدوات
# ============================================================================

# ---------------------------------------------------------------------------
#  علامة STRUCTRA على الحديد  -  عشان إعادة التشغيل ميتكررش الحديد
# ---------------------------------------------------------------------------
STRUCTRA_PREFIX = u"STRUCTRA-"

_BEND_DONE = {}



def _is_area_param(prm):
    """True لو البارامتر وحدته مساحة (قدم² داخلياً). الافتراضي False: رقم عادي بالمتر المربع."""
    try:
        from Autodesk.Revit.DB import SpecTypeId
        return prm.Definition.GetDataType() == SpecTypeId.Area
    except Exception:
        pass
    try:
        from Autodesk.Revit.DB import UnitType
        return prm.Definition.UnitType == UnitType.UT_Area
    except Exception:
        return False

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

def to_mm(feet):
    """وحدة ريفيت الداخلية -> مليمتر عبر UnitUtils."""
    try:
        return UnitUtils.ConvertFromInternalUnits(float(feet), UnitTypeId.Millimeters)
    except Exception:
        return float(feet) * MM_PER_FT

def fmt(v, d=2):
    try:
        return u"{0:.{1}f}".format(v, d)
    except Exception:
        return _s(v)


def get_param(el, names):
    for nm in names:
        try:
            p = el.LookupParameter(nm)
            if p is None:
                sym = getattr(el, "Symbol", None)
                if sym is not None:
                    p = sym.LookupParameter(nm)
            if p is not None:
                return p, nm
        except Exception:
            continue
    return None, None


# ============================================================================
#  3) الهندسة
# ============================================================================
def geometry_info(el):
    """بيرجع (xmin,xmax,ymin,ymax,zmin,zmax,volume) في الإحداثيات المحلية."""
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
    return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs), volume)


def category_name(el):
    try:
        c = el.Category
        if c is None:
            return u"?"
        nm = _s(c.Name)
        return nm
    except Exception:
        return u"?"


def bic_of(el):
    try:
        return element_id_int(el.Category.Id)
    except Exception:
        return None


# ============================================================================
#  4) حساب مساحة الشدة
# ============================================================================
def formwork_area(el):
    """يرجع (area_m2, description, kind) أو (None, reason, None)."""
    g = geometry_info(el)
    if g is None:
        return None, u"مفيش هندسة صلبة", None
    xmin, xmax, ymin, ymax, zmin, zmax, volume = g
    Lx = to_mm(xmax - xmin)
    Ly = to_mm(ymax - ymin)
    H = to_mm(zmax - zmin)
    if Lx <= 0 or Ly <= 0 or H <= 0:
        return None, u"أبعاد صفرية", None

    bic = bic_of(el)
    m2 = 1e6   # مم² -> م²

    def code(name):
        return getattr(BuiltInCategory, name, None)

    if bic in (code("OST_StructuralColumns"), code("OST_Columns")):
        h = H
        if CONFIG["deduct_slab_thickness_from_columns"]:
            if CONFIG["slab_thickness_mm"] is None:
                return None, u"مطلوب slab_thickness_mm للخصم", None
            h = H - float(CONFIG["slab_thickness_mm"])
        area = 2.0 * (Lx + Ly) * h / m2
        return area, u"محيط {0}×{1} × ارتفاع {2}".format(
            fmt(Lx, 0), fmt(Ly, 0), fmt(h, 0)), u"عمود"

    if bic == code("OST_StructuralFraming"):
        b = min(Lx, Ly)
        d = H
        L = max(Lx, Ly)
        if CONFIG["deduct_slab_thickness_from_beams"]:
            if CONFIG["slab_thickness_mm"] is None:
                return None, u"مطلوب slab_thickness_mm للخصم", None
            d = d - float(CONFIG["slab_thickness_mm"])
            if d <= 0:
                return None, u"العمق بعد الخصم سالب", None
        area = (2.0 * d + b) * L / m2
        return area, u"(2×{0} + {1}) × {2}".format(
            fmt(d, 0), fmt(b, 0), fmt(L, 0)), u"كمرة"

    if bic == code("OST_StructuralFoundation"):
        area = 2.0 * (Lx + Ly) * H / m2
        return area, u"محيط {0}×{1} × ارتفاع {2}".format(
            fmt(Lx, 0), fmt(Ly, 0), fmt(H, 0)), u"قاعدة"

    if bic in (code("OST_Floors"), code("OST_StructuralFoundation_Slab")):
        # مساحة السقف من الحجم ÷ السماكة (بتخصم الفتحات)
        if volume and H > 1:
            soffit = (volume * MM_PER_FT * MM_PER_FT * MM_PER_FT) / H / m2
            src = u"من الحجم ÷ السماكة"
        else:
            soffit = Lx * Ly / m2
            src = u"من الحدود (مفيش حجم)"
        edge = 2.0 * (Lx + Ly) * H / m2
        return soffit + edge, u"سقف {0} ({1}) + حواف {2}".format(
            fmt(soffit, 2), src, fmt(edge, 2)), u"بلاطة"

    if bic in (code("OST_Walls"), code("OST_WallFoundation")):
        area = 2.0 * Lx * H / m2
        return area, u"وشين × {0} × {1}".format(fmt(Lx, 0), fmt(H, 0)), u"حائط"

    # أي حاجة تانية: محيط × ارتفاع كتقدير
    area = 2.0 * (Lx + Ly) * H / m2
    return area, u"تقدير: محيط × ارتفاع", u"غير مصنّف"


# ============================================================================
#  5) التنفيذ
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
        return u"اختار العناصر الأول: Select في ريفيت ثم شغّل السكريبت تاني."

    elements = []
    for eid in ids:
        el = doc.GetElement(eid)
        if el is not None:
            elements.append(el)

    info(u"عناصر محددة: {}".format(len(elements)))

    totals = {}
    rows = []
    wrote = 0

    _tr = Transaction(doc, u"STRUCTRA")

    _tr.Start()
    try:
        for el in elements:
            mark = u"?"
            try:
                p, _nm = get_param(el, [u"Mark", u"علامة", u"العلامة", u"Type Mark"])
                if p is not None:
                    v = None
                    try:
                        v = p.AsString()
                    except Exception:
                        v = None
                    if not v:
                        try:
                            v = _s(p.AsValueString())
                        except Exception:
                            v = None
                    if v:
                        mark = _s(v)
            except Exception:
                pass

            area, desc, kind = formwork_area(el)
            cat = category_name(el)
            if area is None:
                err(u"{} ({}): {}".format(mark, cat, desc))
                continue
            area = round(area, int(CONFIG["round_m2"]))
            rows.append(u"{} | {} | {} م² | {}".format(mark, cat, fmt(area, 2), desc))
            totals[cat] = totals.get(cat, 0.0) + area

            if CONFIG["write_to_parameter"]:
                prm, pname = get_param(el, CONFIG["param_names"])
                if prm is not None:
                    try:
                        if prm.StorageType == StorageType.Double:
                            #  المساحة بالمتر المربع. التحويل لقدم² بس لو البارامتر نوعه مساحة فعلاً
                            if _is_area_param(prm):
                                prm.Set(m2_to_internal(area))
                            else:
                                prm.Set(float(area))
                            wrote += 1
                        elif prm.StorageType == StorageType.String:
                            prm.Set(fmt(area, 2))
                            wrote += 1
                    except Exception as ex:
                        warn(u"{}: مش قادر أكتب المساحة في '{}': {}".format(
                            mark, pname, _s(ex)))
        _tr.Commit()
    except Exception:
        if _tr.HasStarted():
            _tr.RollBack()
        raise

    for r in rows:
        LOG.append(u"      - " + r)
    LOG.append(u"")
    if totals:
        LOG.append(u"الإجماليات:")
        grand = 0.0
        for cat in sorted(totals.keys()):
            LOG.append(u"      - {}: {} م²".format(cat, fmt(totals[cat], 2)))
            grand += totals[cat]
        ok(u"إجمالي الشدة: {} م² في {} عنصر".format(fmt(grand, 2), len(rows)))
    if wrote:
        info(u"اتكتبت المساحة في بارامتر {} عنصر".format(wrote))
    else:
        info(u"مفيش بارامتر 'Formwork Area' على العناصر - المساحات في التقرير بس")
    LOG.append(u"")
    LOG.append(u"مش بيتخصم أوتوماتيك: سماكة البلاطة عند الأعمدة، تقاطعات الكمرات، "
               u"فتحات الحوائط. الشدات حساب هندسي مش بند كودي.")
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
