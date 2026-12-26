# -*- coding: utf-8 -*-
# ============================================================================
#  سكريبت 22 — سكشنات وتفاصيل من الموديل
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
#  بيعمل Section views عند السند ومنتصف البحر، وتفاصيل (Detail) بنفس المواضع
#  بصندوق أصغر ومقياس أكبر — زي معيار الشوب دروينج (1:50 و 1:20).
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
#  الجزء المشترك  -  شيتات / عروض / تايتل بلوك / جدول على الشيت
#  نفس الجزء موجود في كل سكريبتات الشوب دروينج.
# ============================================================================

MM_PER_FT = 304.8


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


def set_txt(el, names, value):
    p = get_param(el, names)
    if p is None:
        return False
    try:
        p.Set(value)
        return True
    except Exception:
        return False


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
                        s.Category.Id.IntegerValue == int(BuiltInCategory.OST_TitleBlocks.value__):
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
    """مقاس الشيت بالمليمتر من Outline (بابير فوت)."""
    try:
        o = sheet.Outline
        w = MM(o.Max.U - o.Min.U)
        h = MM(o.Max.V - o.Min.V)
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
_TEXT_TYPE_CACHE = {}


def text_type(pref_name):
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
CONFIG = {
    # ---- مصدر العناصر: selected (اللي مختاره) / beams / columns / walls / footings / all
    "source": u"selected",

    # ---- السكشن (مقطع عند السند / منتصف البحر) — معيار المشروع: 1:50 للتفاصيل
    "section_width_mm": 1600.0,     # عرض صندوق السكشن
    "section_height_mm": 1200.0,
    "section_depth_mm": 2500.0,
    "section_scale": 50,

    # ---- التفصيلة (نفس الموضع بصندوق أصغر ومقياس أكبر)
    "create_details": True,
    "detail_width_mm": 700.0,
    "detail_height_mm": 600.0,
    "detail_depth_mm": 900.0,
    "detail_scale": 20,

    # ---- المواضع
    "at_midspan": True,
    "at_support": True,
    "support_ratio": 0.12,          # نسبة البحر من كل ناحية عند السند

    # ---- التسمية (اسم العرض = اسم العنصر + الموضع)
    "name_section": u"{mark} - SEC {pos}",
    "name_detail": u"{mark} - DET {pos}",

    # ---- بارامترات العلامة على العنصر
    "mark_params": [u"Mark", u"علامة", u"العلامة", u"Type Mark", u"رقم"],
}


# ============================================================================
#  2) مساعدات
# ============================================================================
def get_mark(el, idx):
    v = get_txt(el, CONFIG.get("mark_params"))
    v = (v or u"").strip()
    if not v:
        try:
            v = _s(el.Name)
        except Exception:
            v = u"E{}".format(idx)
    return v.replace(u"\n", u" ").replace(u"\r", u"")


def axis_of(el):
    """اتجاه العنصر في المسقط + مركزه + طوله."""
    try:
        loc = el.Location
        c = loc.Curve
        p0 = c.GetEndPoint(0)
        p1 = c.GetEndPoint(1)
        dx = p1.X - p0.X
        dy = p1.Y - p0.Y
        L = math.sqrt(dx * dx + dy * dy)
        if L < 1e-6:
            return None
        return {"p0": p0, "p1": p1, "dir": (dx / L, dy / L, 0.0), "len": L,
                "z": (p0.Z + p1.Z) / 2.0}
    except Exception:
        pass
    # عناصر بنقطة (قواعد/أعمدة): اتجاه افتراضي X
    p = None
    try:
        p = el.Location.Point
    except Exception:
        pass
    if p is None:
        return None
    return {"p0": p, "p1": p, "dir": (1.0, 0.0, 0.0), "len": 0.0, "z": p.Z}


def positions_for(ax):
    """نقاط المواضع: (اسم الموضع, نسبة على طول العنصر)."""
    out = []
    if CONFIG.get("at_midspan"):
        out.append((u"MID", 0.5))
    if CONFIG.get("at_support") and ax["len"] > 1e-6:
        r = float(CONFIG.get("support_ratio") or 0.12)
        out.append((u"SUP-L", max(0.0, r)))
        out.append((u"SUP-R", min(1.0, 1.0 - r)))
    if not out:
        out.append((u"MID", 0.5))
    return out


def point_at(ax, ratio):
    p0, p1 = ax["p0"], ax["p1"]
    return (p0.X + (p1.X - p0.X) * ratio,
            p0.Y + (p1.Y - p0.Y) * ratio,
            ax["z"])


def source_elements():
    src = (CONFIG.get("source") or u"selected").strip().lower()
    out = []
    if src == u"selected":
        try:
            for eid in uidoc.Selection.GetElementIds():
                e = doc.GetElement(eid)
                if e is not None:
                    out.append(e)
        except Exception:
            pass
        return out
    cats = {
        u"beams": BuiltInCategory.OST_StructuralFraming,
        u"columns": BuiltInCategory.OST_StructuralColumns,
        u"walls": BuiltInCategory.OST_Walls,
        u"footings": BuiltInCategory.OST_StructuralFoundation,
    }
    if src == u"all":
        for bic in cats.values():
            out.extend(instances_of(bic))
        return out
    bic = cats.get(src)
    if bic is None:
        err(u"مصدر غير معروف: {}".format(src))
        return out
    return instances_of(bic)


# ============================================================================
#  3) الشغل
# ============================================================================
def main():
    LOG.append(u"سكريبت 22 — سكشنات وتفاصيل من الموديل (عند السند ومنتصف البحر)")
    LOG.append(u"=" * 60)

    vft_sec = view_family_type(u"Section")
    vft_det = view_family_type(u"Detail")
    if vft_sec is None:
        err(u"مفيش View Family Type من نوع Section في المشروع.")
        return u"\n".join(LOG)
    if CONFIG.get("create_details") and vft_det is None:
        warn(u"مفيش View Family Type من نوع Detail - التفاصيل هتتخطى.")

    els = source_elements()
    if not els:
        err(u"مفيش عناصر. اختار عناصر في ريفيت أو غيّر CONFIG[\"source\"].")
        return u"\n".join(LOG)
    info(u"عناصر المصدر: {}".format(len(els)))

    rows = []
    n_sec = n_det = n_fail = 0
    TransactionManager.Instance.EnsureInTransaction(doc)
    try:
        for idx, el in enumerate(els):
            ax = axis_of(el)
            if ax is None:
                warn(u"عنصر {} من غير هندسة (Location) - اتجاهل.".format(idx + 1))
                continue
            mark = get_mark(el, idx + 1)
            for pos_name, ratio in positions_for(ax):
                cx, cy, cz = point_at(ax, ratio)
                # --- سكشن
                try:
                    bb = section_box(cx, cy, cz, ax["dir"],
                                     CONFIG["section_width_mm"], CONFIG["section_height_mm"],
                                     CONFIG["section_depth_mm"])
                    vs = ViewSection.CreateSection(doc, vft_sec.Id, bb)
                    try:
                        vs.Name = CONFIG["name_section"].format(mark=mark, pos=pos_name)
                    except Exception:
                        pass
                    try:
                        vs.Scale = int(CONFIG.get("section_scale") or 50)
                    except Exception:
                        pass
                    n_sec += 1
                    rows.append([mark, pos_name, u"سكشن", u"1:{}".format(CONFIG.get("section_scale"))])
                except Exception as ex:
                    n_fail += 1
                    err(u"فشل سكشن {} {}: {}".format(mark, pos_name, _s(ex)))
                # --- تفصيلة
                if CONFIG.get("create_details") and vft_det is not None:
                    try:
                        bbd = section_box(cx, cy, cz, ax["dir"],
                                          CONFIG["detail_width_mm"], CONFIG["detail_height_mm"],
                                          CONFIG["detail_depth_mm"])
                        vd = ViewSection.CreateDetail(doc, vft_det.Id, bbd)
                        try:
                            vd.Name = CONFIG["name_detail"].format(mark=mark, pos=pos_name)
                        except Exception:
                            pass
                        try:
                            vd.Scale = int(CONFIG.get("detail_scale") or 20)
                        except Exception:
                            pass
                        n_det += 1
                        rows.append([mark, pos_name, u"تفصيلة", u"1:{}".format(CONFIG.get("detail_scale"))])
                    except Exception as ex:
                        n_fail += 1
                        err(u"فشل تفصيلة {} {}: {}".format(mark, pos_name, _s(ex)))
    finally:
        TransactionManager.Instance.TransactionTaskDone()

    LOG.append(u"")
    if rows:
        LOG.append(table(rows[:60], [u"العنصر", u"الموضع", u"النوع", u"المقياس"]))
        if len(rows) > 60:
            info(u"... و{} عرض كمان".format(len(rows) - 60))
    LOG.append(u"")
    ok(u"سكشنات: {}   |   تفاصيل: {}   |   فشل: {}".format(n_sec, n_det, n_fail))
    info(u"المواضع: عند السند (بمسافة {}% من البحر) ومنتصف البحر. "
         u"عدّل support_ratio لو عايز الموضع أقرب أو أبعد من السند.".format(
             fmt(float(CONFIG.get("support_ratio") or 0.12) * 100.0, 0)))
    info(u"العروض دي جاهزة لوضعها على اللوحات بسكريبت 23.")
    return u"\n".join(LOG)


OUT = main()
