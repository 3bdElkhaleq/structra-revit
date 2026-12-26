# -*- coding: utf-8 -*-
# ============================================================================
#  سكريبت 24 — جدول تسليح (BBS) كـ Schedule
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
#  بيعمل Schedule حقيقي على فئة Structural Rebar بحقول Bar Type / Diameter /
#  Quantity / Length / Total Length / Host، بترتيب وتجميع، وبيحطه على الشيت.
#  لو الجدول موجود بنفس الاسم بيتحدّث مش بيتكرر.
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
    # ---- اسم الجدول (لو موجود بنفس الاسم بيتم تحديثه، مش بيتعمل جدول تاني)
    "schedule_name": u"STRUCTRA BBS",

    # ---- الشيت اللي الجدول هيتحط عليه (فاضي = الشيت المفتوح)
    "sheet": u"",
    "x_mm": 470.0,
    "y_top_mm": 470.0,

    # ---- حقول الجدول: (اسم الحقل في ريفيت، العرض بالمليمتر)
    #      اللي مش موجود في ريفيت بيتخطى ويتكتب في التقرير.
    "fields": [
        (u"Mark", 20.0),
        (u"Bar Type", 26.0),
        (u"Bar Diameter", 18.0),
        (u"Quantity", 16.0),
        (u"Bar Length", 22.0),
        (u"Total Length", 24.0),
        (u"Host Mark", 24.0),
    ],

    # ---- التجميع والترتيب: الحقل الأول بيتجمع عليه، والباقي ترتيب
    "group_by": u"Mark",
    "sort_by": [u"Bar Type"],

    # ---- تصدير TXT/CSV جانب الجدول (ريفيت بيصدّر جدول كنص مفصول بتاب)
    "export_text": False,
    "export_folder": u"",

    # ---- فلتر: حديد STRUCTRA بس (اللي إحنا رسمينه)
    "only_structra": True,
    "structra_prefix": u"STRUCTRA-",
}


# ============================================================================
#  2) مساعدات
# ============================================================================
def rebar_category_id():
    try:
        c = Category.GetCategory(doc, BuiltInCategory.OST_Rebar)
        if c is not None:
            return c.Id
    except Exception:
        pass
    return None


def find_schedule(name):
    """بيدور على جدول بنفس الاسم (تكرار آمن - مفيش BBS 2 و 3)."""
    want = (name or u"").strip().lower()
    try:
        for v in FilteredElementCollector(doc).OfClass(ViewSchedule).ToElements():
            try:
                if v.IsTitle:
                    continue
                if (v.Name or u"").strip().lower() == want:
                    return v
            except Exception:
                pass
    except Exception:
        pass
    return None


def field_by_name(sched, name):
    """يرجع ScheduleField بالاسم من الحقول المضافة."""
    want = (name or u"").strip().lower()
    try:
        d = sched.Definition
        for i in range(d.GetFieldCount()):
            f = d.GetField(i)
            try:
                nm = f.GetName()
            except Exception:
                nm = u""
            if (nm or u"").strip().lower() == want:
                return f
    except Exception:
        pass
    return None


def schedulable_by_name(sched, name):
    want = (name or u"").strip().lower()
    try:
        for sf in sched.Definition.GetSchedulableFields():
            nm = u""
            try:
                nm = sf.GetName(doc)
            except Exception:
                try:
                    nm = _s(sf.ParameterId)
                except Exception:
                    nm = u""
            if (nm or u"").strip().lower() == want:
                return sf
    except Exception:
        pass
    return None


def build_fields(sched, fields):
    """يضيف الحقول الناقصة. بيرجع (اتضاف, مش موجود في ريفيت)."""
    added, missing = [], []
    d = sched.Definition
    for name, width in fields:
        if field_by_name(sched, name) is not None:
            added.append(name)
            continue
        sf = schedulable_by_name(sched, name)
        if sf is None:
            missing.append(name)
            continue
        try:
            f = d.AddField(sf)
            try:
                f.SheetColumnWidth = F(width)
            except Exception:
                pass
            added.append(name)
        except Exception as ex:
            missing.append(u"{} ({})".format(name, _s(ex)))
    return added, missing


def apply_sorting(sched, group_by, sort_by):
    done = []
    d = sched.Definition
    for name in ([group_by] if group_by else []) + list(sort_by or []):
        f = field_by_name(sched, name)
        if f is None:
            continue
        try:
            sgf = ScheduleSortGroupField(f.FieldId)
            try:
                if name == group_by:
                    sgf.ShowHeader = True
            except Exception:
                pass
            d.AddSortGroupField(sgf)
            done.append(name)
        except Exception as ex:
            warn(u"مش قادر أضيف ترتيب على {}: {}".format(name, _s(ex)))
    return done


def apply_structra_filter(sched, prefix):
    """فلتر Comments يبدأ بـ STRUCTRA- (حديد الإضافة بس)."""
    f = field_by_name(sched, u"Comments")
    if f is None:
        sf = schedulable_by_name(sched, u"Comments")
        if sf is None:
            return False
        try:
            f = sched.Definition.AddField(sf)
        except Exception:
            return False
    try:
        flt = ScheduleFilter(f.FieldId, ScheduleFilterType.BeginsWith, prefix)
        sched.Definition.AddFilter(flt)
        return True
    except Exception as ex:
        warn(u"مش قادر أضيف فلتر على Comments: " + _s(ex))
        return False


# ============================================================================
#  3) الشغل
# ============================================================================
def main():
    LOG.append(u"سكريبت 24 — جدول تسليح (BBS) كـ Schedule حقيقي في ريفيت")
    LOG.append(u"=" * 60)

    cat_id = rebar_category_id()
    if cat_id is None:
        err(u"مفيش فئة Rebar في المشروع.")
        return u"\n".join(LOG)

    name = CONFIG.get("schedule_name") or u"STRUCTRA BBS"
    sched = find_schedule(name)
    created = False
    TransactionManager.Instance.EnsureInTransaction(doc)
    try:
        if sched is None:
            try:
                sched = ViewSchedule.CreateSchedule(doc, cat_id)
                sched.Name = name
                created = True
            except Exception as ex:
                err(u"فشل إنشاء الجدول: " + _s(ex))
                return u"\n".join(LOG)
        else:
            info(u"الجدول {} موجود بالفعل - هيتحدّث (مفيش تكرار).".format(name))

        added, missing = build_fields(sched, CONFIG.get("fields") or [])
        ok(u"حقول الجدول: {}".format(u", ".join(added) if added else u"مفيش"))
        if missing:
            warn(u"حقول مش موجودة في ريفيت واتخطت: {}".format(u", ".join(missing)))

        if CONFIG.get("only_structra", True):
            if apply_structra_filter(sched, CONFIG.get("structra_prefix") or u"STRUCTRA-"):
                ok(u"فلتر: حديد STRUCTRA بس (Comments يبدأ بـ {})".format(
                    CONFIG.get("structra_prefix")))
            else:
                info(u"مفيش حقل Comments للفلتر - الجدول هيعرض كل الحديد.")

        srt = apply_sorting(sched, CONFIG.get("group_by"), CONFIG.get("sort_by"))
        if srt:
            ok(u"ترتيب/تجميع على: {}".format(u", ".join(srt)))

        # الوضع على الشيت
        sheet = sheet_by_number(CONFIG.get("sheet"))
        if sheet is None:
            try:
                if uidoc.ActiveView is not None and \
                        uidoc.ActiveView.ViewType.ToString() == u"DrawingSheet":
                    sheet = uidoc.ActiveView
            except Exception:
                pass
        if sheet is not None:
            placed = False
            try:
                for sid in sheet.GetAllViewports():
                    pass
            except Exception:
                pass
            try:
                existing = None
                for e in FilteredElementCollector(doc, sheet.Id).OfClass(ScheduleSheetInstance).ToElements():
                    try:
                        if e.ScheduleId.IntegerValue == sched.Id.IntegerValue:
                            existing = e
                    except Exception:
                        pass
                if existing is None:
                    ScheduleSheetInstance.Create(doc, sheet.Id, sched.Id,
                                                 XYZ(F(CONFIG["x_mm"]), F(CONFIG["y_top_mm"]), 0.0))
                    placed = True
                else:
                    info(u"الجدول محطوط على الشيت {} بالفعل.".format(sheet.SheetNumber))
            except Exception as ex:
                warn(u"مش قادر أحط الجدول على الشيت: " + _s(ex))
            if placed:
                ok(u"الجدول اتحط على الشيت {}.".format(sheet.SheetNumber))
        else:
            info(u"مفيش شيت مفتوح - الجدول اتعمل في المشروع بس.")

        # تصدير نصي (اختياري)
        if CONFIG.get("export_text"):
            folder = CONFIG.get("export_folder") or u""
            if folder:
                try:
                    opts = ViewScheduleExportOptions()
                    sched.Export(folder, name, opts)
                    ok(u"الجدول اتصدّر كنص في: {}".format(folder))
                except Exception as ex:
                    warn(u"التصدير النصي فشل: " + _s(ex))
            else:
                info(u"export_text = True لكن export_folder فاضي.")
    finally:
        TransactionManager.Instance.TransactionTaskDone()

    LOG.append(u"")
    ok(u"الجدول: {}   |   {}".format(name, u"اتعمل جديد" if created else u"اتحدّث"))
    info(u"الجدول ده Schedule حقيقي جوه ريفيت: بيتحدث لوحده مع أي حديد جديد، "
         u"وبيتصدّر لإكسل من File > Export > Reports > Schedule.")
    info(u"أعمدة A1/A2/D/C1/C2/S1/S2 اللي في معيار اللوحة مش حقول جاهزة في ريفيت - "
         u"الجدول ده بيعرض Mark / Bar Type / Diameter / Quantity / Length / Total / Host، "
         u"والتقسيم لشكل A1/A2 بيتعمل بالتجميع على Mark أو ببارامتر مخصص لو عايزه.")
    return u"\n".join(LOG)


OUT = main()
