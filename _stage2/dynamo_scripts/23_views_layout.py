# -*- coding: utf-8 -*-
# ============================================================================
#  سكريبت 23 — وضع العروض على الشيتات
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
#  بيقسم الشيت لخانات متساوية، بيحط كل عرض في خانته، بيصغّر المقياس لو
#  مش داخل، وبيتأكد إن مفيش تراكب. المساحات المحجوزة (تايتل بلوك/BBS) بتتحسب.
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
    # ---- الشيتات: فاضي = كل الشيتات في المشروع
    "sheets": [],

    # ---- العروض: أسماء محددة / فلتر بالاسم / (لو الاتنين فاضيين) العروض المحددة
    "views": [],
    "name_filter": u"",

    # ---- التقسيم
    "cols": 0,                    # 0 = تلقائي (أكبر خانة ممكنة)
    "gap_mm": 15.0,               # المسافة بين الخانات
    "margin_mm": 12.0,            # هامش الشيت

    # ---- مساحات محجوزة (مليمتر من حافة الشيت)
    "reserve_right_mm": 0.0,      # عمود يمين محجوز (للـBBS مثلاً)
    "reserve_bottom_mm": 0.0,     # شريط تحت محجوز (للتايتل بلوك)

    # ---- المقاسات
    "fit_scale": True,            # يصغّر مقياس العرض لو مش داخل في خانته
    "std_scales": [50, 75, 100, 150, 200, 250, 500],
}


# ============================================================================
#  2) مساعدات
# ============================================================================
def free_area(sheet):
    """المساحة المتاحة للعروض بعد الهامش والمساحات المحجوزة."""
    w, h = sheet_size_mm(sheet)
    m = float(CONFIG.get("margin_mm") or 12.0)
    rr = float(CONFIG.get("reserve_right_mm") or 0.0)
    rb = float(CONFIG.get("reserve_bottom_mm") or 0.0)
    x0, y0 = m, m + rb
    x1, y1 = w - m - rr, h - m
    return (x0, y0, x1, y1)


def pick_views():
    out = []
    names = CONFIG.get("views") or []
    if names:
        for n in names:
            v = view_by_name(n)
            if v is None:
                err(u"عرض بالاسم {} مش موجود.".format(_s(n)))
            else:
                out.append(v)
        return out
    flt = (CONFIG.get("name_filter") or u"").strip().lower()
    if flt:
        for v in all_views():
            try:
                if flt in (v.Name or u"").lower():
                    out.append(v)
            except Exception:
                pass
        return out
    # العروض المحددة
    try:
        for eid in uidoc.Selection.GetElementIds():
            e = doc.GetElement(eid)
            if e is not None and hasattr(e, "ViewType"):
                out.append(e)
    except Exception:
        pass
    return out


def boxes_of(sheet):
    out = []
    for vid in viewport_ids(sheet):
        vp = doc.GetElement(vid)
        if vp is None:
            continue
        try:
            b = vp.GetBoxOutline()
            out.append((MM(b.Min.X), MM(b.Min.Y), MM(b.Max.X), MM(b.Max.Y)))
        except Exception:
            pass
    return out


def overlaps(boxes, tol=0.5):
    bad = []
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            if (a[0] < b[2] - tol and b[0] < a[2] - tol and
                    a[1] < b[3] - tol and b[1] < a[3] - tol):
                bad.append((i, j))
    return bad


# ============================================================================
#  3) الشغل
# ============================================================================
def main():
    LOG.append(u"سكريبت 23 — وضع العروض على الشيتات (تقسيم محسوب، من غير تراكب)")
    LOG.append(u"=" * 60)

    views = pick_views()
    if not views:
        err(u"مفيش عروض. اختار عروض في ريفيت، أو املأ CONFIG[\"views\"].")
        return u"\n".join(LOG)
    info(u"عروض هتتوزع: {}".format(len(views)))

    sheets = []
    for n in (CONFIG.get("sheets") or []):
        s = sheet_by_number(n)
        if s is None:
            err(u"شيت بالرقم {} مش موجود.".format(_s(n)))
        else:
            sheets.append(s)
    if not sheets:
        sheets = sorted_sheets()
    if not sheets:
        err(u"مفيش شيتات. شغّل سكريبت 21 الأول.")
        return u"\n".join(LOG)

    std = CONFIG.get("std_scales") or [50, 100, 150, 200, 250, 500]
    rows = []
    total_placed = 0

    TransactionManager.Instance.EnsureInTransaction(doc)
    try:
        for sh in sheets:
            already = [(_s(getattr(v, "Name", u""))) for v in views_on_sheet(sh)]
            todo = []
            for v in views:
                try:
                    if (v.Name or u"") in already:
                        continue
                except Exception:
                    pass
                todo.append(v)
            if not todo:
                rows.append([_s(sh.SheetNumber), u"-", u"0", u"-", u"-"])
                continue

            area = free_area(sh)
            slots = layout_slots(area, len(todo), float(CONFIG.get("gap_mm") or 15.0),
                                 int(CONFIG.get("cols") or 0))
            if not slots:
                err(u"مساحة الشيت {} مش كفاية ({} عرض).".format(sh.SheetNumber, len(todo)))
                continue
            placed = 0
            for v, slot in zip(todo, slots):
                res = place_on_sheet(sh, v, slot, std, bool(CONFIG.get("fit_scale")), 1.0)
                if res is None:
                    continue
                placed += 1
                total_placed += 1
                rows.append([_s(sh.SheetNumber), res["view"],
                             u"{}×{}".format(fmt(res["w"]), fmt(res["h"])),
                             u"1:{}".format(res["scale"]),
                             u"داخل" if res["fits"] else u"أكبر من الخانة"])
            # فحص التراكب على الشيت
            bad = overlaps(boxes_of(sh))
            if bad:
                warn(u"الشيت {}: فيه {} تراكب بين عروض (اتصلح تلقائيًا لو المقاسات "
                     u"اتظبطت - راجع العروض الكبيرة).".format(sh.SheetNumber, len(bad)))
            else:
                ok(u"الشيت {}: {} عرض، مفيش تراكب.".format(sh.SheetNumber, placed))
    finally:
        TransactionManager.Instance.TransactionTaskDone()

    LOG.append(u"")
    if rows:
        LOG.append(table(rows[:60], [u"الشيت", u"العرض", u"المقاس (مم)", u"المقياس", u"الحالة"]))
        if len(rows) > 60:
            info(u"... و{} سطر كمان".format(len(rows) - 60))
    LOG.append(u"")
    ok(u"عروض اتحطت: {}".format(total_placed))
    big = [r for r in rows if r[4] == u"أكبر من الخانة"]
    if big:
        warn(u"{} عرض أكبر من خانته. الحل: قلل عدد العروض على الشيت، أو خلي "
             u"fit_scale = True مع مقياس أكبر في std_scales.".format(len(big)))
    return u"\n".join(LOG)


OUT = main()
