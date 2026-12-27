# -*- coding: utf-8 -*-
"""STRUCTRA — الدوال المشتركة لكل المحركات (قراءة الموديل، وحدات، تقرير، شيتات).

ده نفس "الجزء المشترك" اللي كان متكرر في سكريبتات دينامو، مجموع في مكان واحد.
أي محرك بيستورده: from structra.elements import _common
ومحركات الشوب دروينج بتستورد الأسماء منه مباشرة.

LOG: كل محرك بيعيّن الليسته بتاعته بـ _common.set_log(LOG) في أول run()،
فالتقرير بيرجع من نفس المحرك.
"""
from structra.revit_compat import element_id_int

import math

import Autodesk.Revit.DB
import Autodesk.Revit.DB.Architecture
from Autodesk.Revit.DB import *
try:
    from Autodesk.Revit.DB import BuiltInParameter
except Exception:
    BuiltInParameter = None
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List

doc = None
uidoc = None
LOG = []


def set_log(lst, document=None, uidocument=None):
    """يربط LOG/doc/uidoc المشتركين بالمحرك الحالي (كل محرك له LOG بتاعه)."""
    global LOG, doc, uidoc
    LOG = lst
    if document is not None:
        doc = document
    if uidocument is not None:
        uidoc = uidocument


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


def apply_inputs(cfg=None):
    """يطبّق مدخلات دينامو على CONFIG المحرك (بيقراه من الموديول اللي نادى)."""
    if cfg is None:
        import sys as _sys
        try:
            cfg = _sys._getframe(1).f_globals.get("CONFIG") or {}
        except Exception:
            cfg = {}
    for key, idx in (cfg.get("dynamo_inputs") or {}).items():
        v = inp(idx, None)
        if v is not None:
            cfg[key] = v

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
                if s.Category is not None and element_id_int(s.Category.Id) == int(bic.value__):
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
    ncol = max([len(headers)] + [len(r) for r in all_rows])
    all_rows = [[_s(c) for c in (list(r) + [u""] * (ncol - len(r)))] for r in all_rows]
    headers = list(headers) + [u""] * (ncol - len(headers))
    w = []
    for i in range(ncol):
        w.append(max([len(r[i]) for r in all_rows] + [len(_s(headers[i]))]))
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




def get_txt(el, names):
    p = get_param(el, names)
    if p is None:
        return u""
    try:
        return p.AsString() or u""
    except Exception:
        try:
            return _s(p.AsValueString())
        except Exception:
            return u""


# ---------------------------------------------------------------------------
#  حقول التايتل بلوك (من معيار المشروع المنفذ - shop-standard.md بند 2)
#  كل حقل ليه أسماء محتملة بالعربي الأول وبعدين الإنجليزي.
# ---------------------------------------------------------------------------
TB_FIELDS = {
    "owner": [u"المالك", u"Owner", u"Client"],
    "project": [u"المشروع", u"Project Name", u"اسم المشروع", u"Project"],
    "entity": [u"الجهة", u"Entity", u"Authority"],
    "project_no": [u"رقم المشروع", u"Project Number", u"Project No"],
    "floor": [u"الدور", u"Floor", u"Level"],
    "section": [u"القسم", u"Section", u"Department"],
    "building_type": [u"نوع المبنى", u"Building Type"],
    "project_date": [u"تاريخ المشروع", u"Project Date"],
    "sheet_date": [u"تاريخ اللوحة", u"Sheet Date", u"Date"],
    "scale": [u"مقياس الرسم", u"Scale"],
    "sheet_size": [u"مقياس اللوحة", u"Sheet Size"],
    "sheet_no": [u"رقم اللوحة", u"Sheet Number", u"Sheet No"],
    "serial": [u"المسلسل", u"Serial"],
    "type": [u"النوع", u"Type"],
    "work_desc": [u"بيان الأعمال", u"Work Description", u"Description"],
    "reviewed": [u"مراجعة", u"Reviewed", u"Review"],
    "approved": [u"اعتماد", u"Approved", u"Approval"],
    "consultant": [u"الاستشاري", u"Consultant"],
    "structural_class": [u"التصنيف الإنشائي", u"Structural Classification"],
    "revision": [u"المراجعة", u"Revision", u"Rev"],
}


# ---------------------------------------------------------------------------
#  الشيتات
# ---------------------------------------------------------------------------
def all_sheets():
    out = []
    try:
        for s in FilteredElementCollector(doc).OfClass(ViewSheet).ToElements():
            try:
                if s.IsPlaceholder:
                    continue
            except Exception:
                pass
            out.append(s)
    except Exception as ex:
        err(u"مش قادر أقرا الشيتات: " + _s(ex))
    return out


def sheet_by_number(num):
    want = (num or u"").strip().lower()
    for s in all_sheets():
        if (s.SheetNumber or u"").strip().lower() == want:
            return s
    return None


def natural_key(txt):
    """ترتيب طبيعي: SD-2 قبل SD-10."""
    import re
    parts = re.split(r'(\d+)', txt or u"")
    out = []
    for p in parts:
        if p.isdigit():
            out.append((1, int(p)))
        else:
            out.append((0, p.lower()))
    return out


def sorted_sheets():
    return sorted(all_sheets(), key=lambda s: natural_key(s.SheetNumber or u""))


def titleblock_symbols():
    out = []
    try:
        for s in FilteredElementCollector(doc).OfClass(FamilySymbol).ToElements():
            try:
                if s.Category is not None and \
                        element_id_int(s.Category.Id) == int(BuiltInCategory.OST_TitleBlocks.value__):
                    out.append(s)
            except Exception:
                pass
    except Exception:
        pass
    return out


def titleblock_symbol(pref):
    syms = titleblock_symbols()
    if not syms:
        return None
    for want in (pref or []):
        w = (want or u"").strip().lower()
        for s in syms:
            try:
                if (s.Name or u"").strip().lower() == w or \
                        (s.Family.Name or u"").strip().lower() == w:
                    return s
            except Exception:
                pass
    # لو الاسم فيه مقاس الورقة (A1/A2) بندور عليه
    for want in (pref or []):
        w = (want or u"").strip().lower()
        for s in syms:
            try:
                if w and w in (s.Name or u"").lower():
                    return s
            except Exception:
                pass
    return syms[0]


def titleblock_instances(sheet):
    out = []
    try:
        col = FilteredElementCollector(doc, sheet.Id)
        for e in col.OfCategory(BuiltInCategory.OST_TitleBlocks).ToElements():
            out.append(e)
    except Exception:
        pass
    return out


def sheet_size_mm(sheet):
    """مقاس الشيت بالمليمتر من Outline (بابير فوت).

    ريفيت بيرجع Outline فيه MinimumPoint/MaximumPoint (XYZ)، فبنقرا منها،
    وبنجرب Max/Min و U/V كمان لو النسخة مختلفة.
    """
    try:
        o = sheet.Outline
        try:
            mn, mx = o.MinimumPoint, o.MaximumPoint
            w = MM(mx.X - mn.X)
            h = MM(mx.Y - mn.Y)
        except Exception:
            try:
                w = MM(o.Max.U - o.Min.U)
                h = MM(o.Max.V - o.Min.V)
            except Exception:
                w = MM(o.Max.X - o.Min.X)
                h = MM(o.Max.Y - o.Min.Y)
        if w > 100 and h > 100:
            return (w, h)
    except Exception:
        pass
    return (841.0, 594.0)


# ---------------------------------------------------------------------------
#  العروض
# ---------------------------------------------------------------------------
def all_views():
    out = []
    try:
        for v in FilteredElementCollector(doc).OfClass(View).ToElements():
            try:
                if v.IsTemplate:
                    continue
                if v.ViewType is None:
                    continue
                if v.ViewType.ToString() in (u"DrawingSheet", u"ProjectBrowser", u"SystemBrowser",
                                             u"Internal", u"Legend"[:0]):
                    continue
                out.append(v)
            except Exception:
                pass
    except Exception:
        pass
    return out


def view_by_name(name):
    want = (name or u"").strip().lower()
    for v in all_views():
        try:
            if (v.Name or u"").strip().lower() == want:
                return v
        except Exception:
            pass
    return None


def views_on_sheet(sheet):
    out = []
    try:
        for vid in sheet.GetAllPlacedViews():
            v = doc.GetElement(vid)
            if v is not None:
                out.append(v)
    except Exception:
        pass
    return out


def viewport_ids(sheet):
    out = []
    try:
        for vid in sheet.GetAllViewports():
            out.append(vid)
    except Exception:
        pass
    return out


# ---------------------------------------------------------------------------
#  رسم على الشيت (خطوط تفاصيل + نصوص)
# ---------------------------------------------------------------------------
def doc_key(d=None):
    """مفتاح المستند للكاش: المشروع الحالي — عشان كاش مشروع مايتسرّبش لمشروع تاني."""
    d = d if d is not None else globals().get("doc")
    parts = []
    for attr in ("Title", "PathName"):
        try:
            parts.append(u"%s" % (getattr(d, attr, u"") or u"",))
        except Exception:
            parts.append(u"")
    try:
        parts.append(u"%s" % (element_id_int(d.Id),))
    except Exception:
        try:
            parts.append(u"%s" % (d.Id,))
        except Exception:
            parts.append(u"")
    return u"|".join(parts)


_TEXT_TYPE_CACHE = {}
_TEXT_TYPE_DOC = [None]


def text_type(pref_name):
    k = doc_key()
    if _TEXT_TYPE_DOC[0] != k:
        _TEXT_TYPE_CACHE.clear()
        _TEXT_TYPE_DOC[0] = k
    key = (pref_name or u"").strip()
    if key in _TEXT_TYPE_CACHE:
        return _TEXT_TYPE_CACHE[key]
    types = []
    try:
        for t in FilteredElementCollector(doc).OfClass(TextNoteType).ToElements():
            types.append(t)
    except Exception:
        pass
    chosen = None
    if key:
        for t in types:
            try:
                if key.lower() in (t.Name or u"").lower():
                    chosen = t
                    break
            except Exception:
                pass
    if chosen is None and types:
        chosen = types[0]
    _TEXT_TYPE_CACHE[key] = chosen
    return chosen


TEXT_SIZES = {}          #  اسم النوع -> الحجم بالمليمتر


def ensure_text_type(size_mm):
    """نوع نص بحجم محدد بالمليمتر (٢.٥ ملاحظات، ٥ عناوين). موجود؟ يرجعه."""
    key = u"STRUCTRA %s" % (u"%s" % (size_mm,)).replace(u".", u"_")
    if key in _TEXT_TYPE_CACHE and _TEXT_TYPE_CACHE[key] is not None:
        return _TEXT_TYPE_CACHE[key]
    try:
        for t in FilteredElementCollector(doc).OfClass(TextNoteType).ToElements():
            if (t.Name or u"").strip() == key:
                _TEXT_TYPE_CACHE[key] = t
                return t
    except Exception:
        pass
    try:
        base = text_type(None)
        if base is None:
            return None
        new = base.Duplicate(key)
        try:
            pr = new.get_Parameter(BuiltInParameter.TEXT_SIZE)
            if pr is not None:
                pr.Set(F(size_mm))
        except Exception:
            pass
        _TEXT_TYPE_CACHE[key] = new
        TEXT_SIZES[key] = size_mm
        return new
    except Exception:
        return text_type(None)


def note(view, x_mm, y_mm, txt, pref_type=None, align=None):
    """نص على الشيت. الإحداثيات بالمليمتر من ركن الشيت (أسفل يسار)."""
    tt = text_type(pref_type)
    if tt is None:
        warn(u"مفيش Text Note Type في المشروع - النص مش هيتكتب.")
        return None
    try:
        tn = TextNote.Create(doc, view.Id, XYZ(F(x_mm), F(y_mm), 0.0), _s(txt), tt.Id)
        try:
            if align is not None:
                tn.HorizontalAlignment = align
        except Exception:
            pass
        return tn
    except Exception as ex:
        err(u"مش قادر أكتب نص على الشيت: " + _s(ex))
        return None


def line(view, x1_mm, y1_mm, x2_mm, y2_mm):
    """خط تفاصيل على الشيت (مليمتر)."""
    try:
        p1 = XYZ(F(x1_mm), F(y1_mm), 0.0)
        p2 = XYZ(F(x2_mm), F(y2_mm), 0.0)
        if abs(x1_mm - x2_mm) < 0.01 and abs(y1_mm - y2_mm) < 0.01:
            return None
        return doc.Create.NewDetailCurve(view, Line.CreateBound(p1, p2))
    except Exception as ex:
        err(u"مش قادر أرسم خط على الشيت: " + _s(ex))
        return None


def rect(view, x0, y0, x1, y1):
    line(view, x0, y0, x1, y0)
    line(view, x1, y0, x1, y1)
    line(view, x1, y1, x0, y1)
    line(view, x0, y1, x0, y0)


def draw_table(view, x0, y_top, col_w, row_h, rows, header_rows=1, txt_type=None):
    """جدول مرسوم بخطوط + نصوص.

    rows = [[cell, cell, ...], ...] — أول صفوف header_rows بتتكتب بخط أعرض.
    الإحداثيات بالمليمتر، والجدول بينزل لتحت من y_top.
    """
    n_rows = len(rows)
    total_w = sum(col_w)
    y_bottom = y_top - row_h * n_rows
    # الإطار
    rect(view, x0, y_bottom, x0 + total_w, y_top)
    # الخطوط الأفقية
    for i in range(1, n_rows):
        y = y_top - row_h * i
        line(view, x0, y, x0 + total_w, y)
    # الخطوط الرأسية
    acc = 0.0
    for w in col_w[:-1]:
        acc += w
        line(view, x0 + acc, y_bottom, x0 + acc, y_top)
    # النصوص
    for i, row in enumerate(rows):
        y = y_top - row_h * i - row_h * 0.5
        acc = 0.0
        for j, cell in enumerate(row):
            if j >= len(col_w):
                break
            cx = x0 + acc + 1.0
            note(view, cx, y - 1.0, _s(cell), txt_type)
            acc += col_w[j]
    return (x0, y_bottom, x0 + total_w, y_top)


# ---------------------------------------------------------------------------
#  المشروع
# ---------------------------------------------------------------------------
def project_info():
    try:
        return doc.ProjectInformation
    except Exception:
        return None


def set_project_fields(values):
    """يكتب بيانات المشروع في Project Information."""
    pi = project_info()
    if pi is None:
        warn(u"مش قادر أوصل لبيانات المشروع (Project Information).")
        return
    pairs = [
        ("project", "Name"), ("project_no", "Number"), ("owner", "ClientName"),
        ("entity", "BuildingName"), ("project_date", "IssueDate"),
        ("consultant", "OrganizationName"), ("sheet_date", "Status"),
    ]
    for key, attr in pairs:
        v = values.get(key)
        if not v:
            continue
        try:
            setattr(pi, attr, v)
            ok(u"بيانات المشروع: {} = {}".format(attr, v))
        except Exception as ex:
            warn(u"مش قادر أكتب {} في بيانات المشروع: {}".format(attr, _s(ex)))


# ---------------------------------------------------------------------------
#  إنشاء عروض (سكشن / تفصيلة) وتقسيم الشيت
# ---------------------------------------------------------------------------
def view_family_type(name):
    """نوع العرض بالمسمى الإنجليزي: Section / Detail / FloorPlan / ThreeD."""
    try:
        for v in FilteredElementCollector(doc).OfClass(ViewFamilyType).ToElements():
            try:
                if v.ViewFamily.ToString().lower() == (name or u"").strip().lower():
                    return v
            except Exception:
                pass
    except Exception as ex:
        err(u"مش قادر أقرا أنواع العروض: " + _s(ex))
    return None


def section_box(cx, cy, cz, view_dir, width_mm, height_mm, depth_mm):
    """صندوق سكشن: بيبص في اتجاه view_dir، عرضه width وارتفاعه height وعمقه depth.

    الإحداثيات بالقدم الداخلية. نقطة (cx,cy,cz) هي مركز العنصر.
    """
    d = XYZ(float(view_dir[0]), float(view_dir[1]), float(view_dir[2]))
    try:
        d = d.Normalize()
    except Exception:
        pass
    bz = XYZ(-d.X, -d.Y, -d.Z)
    up = XYZ(0.0, 0.0, 1.0)
    bx = up.CrossProduct(bz)
    try:
        if bx.GetLength() < 1e-6:
            up = XYZ(0.0, 1.0, 0.0)
            bx = up.CrossProduct(bz)
        bx = bx.Normalize()
    except Exception:
        pass
    t = Transform.Identity
    t.BasisX = bx
    t.BasisY = up
    t.BasisZ = bz
    # نبدأ الصندوق من قدام العنصر بمقدار نص العمق عشان العنصر يقع في النص
    t.Origin = XYZ(float(cx) - d.X * F(depth_mm) / 2.0,
                   float(cy) - d.Y * F(depth_mm) / 2.0,
                   float(cz) - d.Z * F(depth_mm) / 2.0)
    bb = BoundingBoxXYZ()
    bb.Transform = t
    bb.Min = XYZ(F(-width_mm / 2.0), F(-height_mm / 2.0), 0.0)
    bb.Max = XYZ(F(width_mm / 2.0), F(height_mm / 2.0), F(depth_mm))
    return bb


def layout_slots(area, count, gap_mm, cols=0):
    """تقسيم مساحة الشيت لخانات متساوية من غير تراكب.

    area = (x0, y0, x1, y1) بالمليمتر. بيرجع ليست من (x0,y0,x1,y1).
    """
    if count <= 0:
        return []
    x0, y0, x1, y1 = area
    W = x1 - x0
    H = y1 - y0
    if W <= 0 or H <= 0:
        return []
    if cols and cols > 0:
        ncols = int(cols)
    else:
        ncols = 1
        best = 0.0
        for c in range(1, count + 1):
            r = int(math.ceil(float(count) / c))
            w = (W - gap_mm * (c - 1)) / c
            h = (H - gap_mm * (r - 1)) / r
            if w <= 0 or h <= 0:
                continue
            # أفضل نسبة: أكبر خانة ممكنة مع نسبة قريبة من الشيت
            score = min(w, h)
            if score > best:
                best = score
                ncols = c
    nrows = int(math.ceil(float(count) / ncols))
    w = (W - gap_mm * (ncols - 1)) / ncols
    h = (H - gap_mm * (nrows - 1)) / nrows
    slots = []
    idx = 0
    for r in range(nrows):
        for c in range(ncols):
            if idx >= count:
                break
            sx0 = x0 + c * (w + gap_mm)
            sy1 = y1 - r * (h + gap_mm)
            slots.append((sx0, sy1 - h, sx0 + w, sy1))
            idx += 1
    return slots


def next_scale(current, std):
    for s in std:
        if s > current:
            return s
    return None


def place_on_sheet(sheet, view, slot, std_scales=None, fit=True, gap_mm=0.0):
    """يحط العرض على الشيت في الخانة المطلوبة، ويصغّر المقياس لو مش داخل."""
    if std_scales is None:
        std_scales = [50, 100, 150, 200, 250, 500]
    sx0, sy0, sx1, sy1 = slot
    sw = sx1 - sx0 - 2 * gap_mm
    sh = sy1 - sy0 - 2 * gap_mm
    cx = (sx0 + sx1) / 2.0
    cy = (sy0 + sy1) / 2.0
    res = {"view": _s(getattr(view, "Name", u"?")), "scale": 0, "w": 0.0, "h": 0.0,
           "fits": False, "changed_scale": False}
    vp = None
    try:
        vp = Viewport.Create(doc, sheet.Id, view.Id, XYZ(F(cx), F(cy), 0.0))
    except Exception as ex:
        err(u"مش قادر أحط العرض {} على الشيت: {}".format(res["view"], _s(ex)))
        return None
    tries = 0
    while True:
        try:
            box = vp.GetBoxOutline()
            w = MM(box.Max.X - box.Min.X)
            h = MM(box.Max.Y - box.Min.Y)
        except Exception:
            break
        res["w"], res["h"] = w, h
        try:
            res["scale"] = view.Scale
        except Exception:
            res["scale"] = 0
        if (not fit) or (w <= sw and h <= sh):
            res["fits"] = True
            break
        if tries >= 6:
            break
        nxt = next_scale(res["scale"], std_scales)
        if nxt is None:
            break
        try:
            view.Scale = nxt
            doc.Regenerate()
            res["changed_scale"] = True
        except Exception:
            break
        tries += 1
    try:
        vp.SetBoxCenter(XYZ(F(cx), F(cy), 0.0))
    except Exception as ex:
        warn(u"مش قادر أوسّط العرض {} في خانته: {}".format(res["view"], _s(ex)))
    return res


# ============================================================================
#  1) الإعدادات
# ============================================================================
