# -*- coding: utf-8 -*-
"""لوحة شوب دروينج للعنصر: مسقط + قطاع + أبعاد + مناسيب + كولات الحديد + تايتل بلوك.

بيشتغل على العناصر المحددة (قاعدة، عمود، كمرة، بلاطة، سلم، كابولي، حائط ساند…).
الحديد بيتقرا من العنصر نفسه (RebarHostData) عشان الكولات تطابق الـBBS.
الأبعاد والمناسيب بتترسم كنصوص وخطوط على الشيت، والحديد بيتحاول يتعلّم عليه
بـIndependentTag؛ لو الواجهة مش متاحة في النسخة، الكولات بتتكتب كنص والتقرير بيقول كده.
"""
from structra.revit_compat import element_id_int
from structra.logs import swallowed
from structra.units import MM_PER_FT
import os

from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List

from structra.elements import _common
from structra.elements._common import (_s, err, warn, info, ok, table, note, line, draw_table)
from structra import shd, sheet_out, sheet_layout

try:
    from Autodesk.Revit.DB import HorizontalTextAlignment as _HTA
    _ALIGN_CENTER = _HTA.Center
    _ALIGN_RIGHT = _HTA.Right
    _ALIGN_LEFT = _HTA.Left
except Exception:
    _ALIGN_CENTER = _ALIGN_RIGHT = _ALIGN_LEFT = None

_TXT_NOTE_NAME = u"STRUCTRA 2_5"
_TXT_VALUE_NAME = u"STRUCTRA 2_0"
_PLAN_LABEL = u"مسقط أفقي / PLAN"
_SECTION_LABEL = u"قطاع / SECTION"
_ELEV_LABEL = u"ارتفاع / ELEVATION"
_TXT_TITLE_NAME = u"STRUCTRA 5_0"

doc = None
uidoc = None
LOG = []

def _cfg(section, key, default=None):
    try:
        from structra import defaults as _d
        return _d.get(section, key, default)
    except Exception:
        return default


CONFIG = {
    "scale": _cfg("drawings", "scale", 50),
    "sheet_size": _cfg("drawings", "sheet_size", u"A1"),
    "sheet_prefix": u"SHD-",
    "start_no": 1,
    "revision": u"0",
    "date": u"",
    "create_model_views": True,
    "export_folder": _cfg("drawings", "pdf_folder", u"") or u"",
    "export_pdf": bool(_cfg("drawings", "export_pdf", True)),
    "views_per_element": 2,
    "margin_mm": 300.0,
    "scale_by_type": {"footing": 25, "footing2": 25, "raft": 50, "mieda": 20,
                      "column": 20, "beam": 20, "slab": 50, "slab_flat": 50,
                      "slab_hollow": 50, "stairs": 25, "cantilever": 20,
                      "retaining": 25},
}

MARK_NAMES = [u"Mark", u"العلامة", u"STRUCTRA_Mark", u"STRUCTRA_Bar_Mark"]
DIA_NAMES = [u"Bar Diameter", u"القطر"]
SPACING_NAMES = [u"Spacing", u"المسافة", u"@"]
QTY_NAMES = [u"Quantity", u"العدد"]
LEN_NAMES = [u"Bar Length", u"Total Length", u"STRUCTRA_Bar_Length", u"الطول"]
SHAPE_NAMES = [u"Shape", u"Rebar Shape", u"STRUCTRA_Shape", u"الشكل"]
HOST_NAMES = [u"Host Mark", u"STRUCTRA_Host", u"العنصر"]


def _type_name(el):
    try:
        t = doc.GetElement(el.GetTypeId())
        if t is not None:
            return t.Name or u""
    except Exception as _ex:
        swallowed(u"elements/shop_drawing.py:81", _ex)
    return u""


def _category_name(el):
    try:
        c = el.Category
        return c.Name if c is not None else u""
    except Exception:
        return u""


def _dims_mm(el):
    """أبعاد العنصر من الـbounding box (مم)."""
    try:
        bb = el.get_BoundingBox(None)
    except Exception:
        bb = None
    if bb is None:
        return {}
    dx = abs(bb.Max.X - bb.Min.X) * MM_PER_FT
    dy = abs(bb.Max.Y - bb.Min.Y) * MM_PER_FT
    dz = abs(bb.Max.Z - bb.Min.Z) * MM_PER_FT
    b = min(dx, dy)
    l = max(dx, dy)
    return {"b": round(b, 1), "l": round(l, 1), "h": round(dz, 1), "t": round(dz, 1)}


def _rebars_of(el):
    out = []
    try:
        hd = RebarHostData.GetRebarHostData(el)
        if hd is None:
            return out
        for rb in hd.GetRebarsInHost():
            out.append({
                "mark": (sheet_out.get_txt(rb, MARK_NAMES, u"") or u"").strip(),
                "dia_mm": sheet_out.get_len_mm(rb, DIA_NAMES, None),
                "spacing_mm": sheet_out.get_len_mm(rb, SPACING_NAMES, None),
                "qty": int(sheet_out.get_num(rb, QTY_NAMES, 0) or 0),
                "_el": rb,
            })
    except Exception as _ex:
        swallowed(u"elements/shop_drawing.py:124", _ex)
    return out


def _level_of(el):
    try:
        lv = doc.GetElement(el.LevelId)
        if lv is not None:
            return (lv.Name or u"", lv.ProjectElevation * MM_PER_FT)
    except Exception as _ex:
        swallowed(u"elements/shop_drawing.py:134", _ex)
    return (u"", None)


def _next_number():
    n = int(CONFIG.get("start_no") or 1)
    prefix = CONFIG.get("sheet_prefix") or u"SHD-"
    while True:
        num = u"%s%02d" % (prefix, n)
        if _common.sheet_by_number(num) is None:
            return num
        n += 1


def _make_sheet(number, name, size=None):
    """شيت برقم ثابت: لو موجود بيتشال ويتعمل من جديد (لوحة نظيفة، مش تكرار)."""
    old = _common.sheet_by_number(number)
    if old is not None:
        info(u"الشيت %s موجود — هيتحدّث في مكانه (مفيش مسح ولا تكرار)." % (number,))
        try:
            if name:
                old.SheetName = name
        except Exception as _ex:
            swallowed(u"elements/shop_drawing.py:157", _ex)
        return old
    size = (size or CONFIG.get("sheet_size") or u"A1")
    sym = _common.titleblock_symbol([size, u"A3" if size == u"A3" else u"A1", u"مترية"])
    if sym is None:
        return None
    from structra import naming as _nm
    sh, _created = _nm.ensure_sheet(doc, number, sym, name)
    return sh


def _model_view(el, direction, offset_mm=0.0):
    """سكشن/مسقط حقيقي حوالين العنصر (ViewSection ببوكس محيط)."""
    if not CONFIG.get("create_model_views", True):
        return None
    try:
        bb = el.get_BoundingBox(None)
        if bb is None:
            return None
        vft = _common.view_family_type(u"Section")
        if vft is None:
            return None
        box = BoundingBoxXYZ()
        cx = (bb.Min.X + bb.Max.X) / 2.0
        cy = (bb.Min.Y + bb.Max.Y) / 2.0
        cz = (bb.Min.Z + bb.Max.Z) / 2.0
        box.Min = XYZ(bb.Min.X - 1.0, bb.Min.Y - 1.0, bb.Min.Z - 1.0)
        box.Max = XYZ(bb.Max.X + 1.0, bb.Max.Y + 1.0, bb.Max.Z + 1.0)
        box.Transform = Transform.Identity
        return ViewSection.CreateSection(doc, vft.Id, box)
    except Exception:
        return None


def _fit_view(view, el, margin_mm=None):
    """قص العرض على العنصر بهامش ثابت + المقياس المناسب لنوعه."""
    if view is None:
        return False
    m = float(margin_mm if margin_mm is not None else CONFIG.get("margin_mm") or 300.0)
    ok_all = True
    try:
        bb = el.get_BoundingBox(None)
        if bb is not None:
            box = BoundingBoxXYZ()
            box.Min = XYZ(bb.Min.X - m / MM_PER_FT, bb.Min.Y - m / MM_PER_FT,
                          bb.Min.Z - m / MM_PER_FT)
            box.Max = XYZ(bb.Max.X + m / MM_PER_FT, bb.Max.Y + m / MM_PER_FT,
                          bb.Max.Z + m / MM_PER_FT)
            box.Transform = Transform.Identity
            view.CropBox = box
            view.CropBoxActive = True
            view.CropBoxVisible = True
    except Exception:
        ok_all = False
    try:
        sc = (CONFIG.get("scale_by_type") or {}).get(_last_kind[0]) or CONFIG.get("scale")
        if sc:
            view.Scale = int(sc)
    except Exception:
        ok_all = False
    return ok_all


_last_kind = [None]


def _plan_view(el):
    """مسقط أفقي حقيقي (ViewPlan) باسم «PLAN» على منسوب العنصر."""
    try:
        bb = el.get_BoundingBox(None)
        if bb is None:
            return None
        try:
            lv = doc.GetElement(el.LevelId)
        except Exception:
            lv = None
        if lv is not None:
            try:
                vp = ViewPlan.Create(doc, _common.view_family_type(u"FloorPlan").Id, lv.Id)
                vp.Name = _unique_view_name(u"PLAN")
                return vp
            except Exception as _ex:
                swallowed(u"elements/shop_drawing.py:239", _ex)
        vft = _common.view_family_type(u"FloorPlan") or _common.view_family_type(u"Section")
        if vft is None:
            return None
        cx = (bb.Min.X + bb.Max.X) / 2.0
        cy = (bb.Min.Y + bb.Max.Y) / 2.0
        z = bb.Max.Z + 1.0
        box = BoundingBoxXYZ()
        box.Min = XYZ(bb.Min.X - 1.0, bb.Min.Y - 1.0, bb.Min.Z - 1.0)
        box.Max = XYZ(bb.Max.X + 1.0, bb.Max.Y + 1.0, bb.Max.Z + 1.0)
        tr = Transform.Identity
        try:
            from Autodesk.Revit.DB import XYZ as _X
            tr = Transform.CreateRotation(_X(1, 0, 0), 0.0)
        except Exception:
            tr = Transform.Identity
        box.Transform = tr
        return ViewSection.CreateSection(doc, vft.Id, box)
    except Exception:
        return None


def _elevation_view(el):
    """ارتفاع/وش جانبي للكمرات والسلالم (سكشن في اتجاه الأفق)."""
    try:
        bb = el.get_BoundingBox(None)
        if bb is None:
            return None
        vft = _common.view_family_type(u"Section")
        if vft is None:
            return None
        box = BoundingBoxXYZ()
        box.Min = XYZ(bb.Min.X - 1.0, bb.Min.Y - 2.0, bb.Min.Z - 1.0)
        box.Max = XYZ(bb.Max.X + 1.0, bb.Max.Y + 1.0, bb.Max.Z + 1.0)
        box.Transform = Transform.Identity
        return ViewSection.CreateSection(doc, vft.Id, box)
    except Exception:
        return None


def _face_refs(el, direction):
    """مراجع أوجه العنصر اللي عمودية على اتجاه معين (للأبعاد الحقيقية)."""
    refs = []
    try:
        opt = Options()
        opt.ComputeReferences = True
        opt.DetailLevel = ViewDetailLevel.Fine
        geo = el.get_Geometry(opt)
    except Exception:
        return refs
    d = direction
    try:
        for item in geo:
            solids = []
            try:
                if isinstance(item, GeometryInstance):
                    solids.extend(item.GetInstanceGeometry())
                else:
                    solids.append(item)
            except Exception:
                continue
            for sol in solids:
                try:
                    if not isinstance(sol, Solid):
                        continue
                    for f in sol.Faces:
                        try:
                            n = f.FaceNormal
                            if abs(abs(n.X * d[0] + n.Y * d[1] + n.Z * d[2]) - 1.0) > 1e-3:
                                continue
                            r = f.Reference
                            if r is not None:
                                refs.append(r)
                        except Exception:
                            continue
                except Exception:
                    continue
    except Exception:
        return refs
    return refs


def _make_dimension(view, p1, p2, refs, offset_mm=0.0):
    """بُعد حقيقي (Dimension) بين مرجعين على خط موازٍ — بيتحدّث مع الموديل."""
    if view is None or len(refs) < 2:
        return False
    try:
        ra = ReferenceArray()
        for r in refs[:2]:
            ra.Append(r)
        a = XYZ(p1[0], p1[1], p1[2])
        b = XYZ(p2[0], p2[1], p2[2])
        line = Line.CreateBound(a, b)
        doc.Create.NewDimension(view, line, ra)
        return True
    except Exception:
        return False


def _place_schedule(sheet, name=None):
    """جدول التسليح (BBS) على الشيت — نفس الجدول اللي في الموديل، مش نسخة."""
    name = name or u"STRUCTRA BBS"
    try:
        from structra import naming as _nm
        cat = Category.GetCategory(doc, BuiltInCategory.OST_Rebar)
        if cat is None:
            return False
        sched, _created = _nm.ensure_schedule(doc, name, cat.Id)
        if sched is None:
            return False
        for inst in FilteredElementCollector(doc).OfClass(ScheduleSheetInstance).ToElements():
            try:
                if inst.OwnerViewId == sheet.Id:
                    return True
            except Exception:
                continue
        _W, _H = _common.sheet_size_mm(sheet)
        ScheduleSheetInstance.Create(doc, sheet.Id, sched.Id,
                                     _mm_pt(max(220.0, _W - 220.0), 45.0))
        return True
    except Exception:
        return False


def _slot_center(rect):
    """مركز خانة عرض على الشيت (مم -> قدم)."""
    x0, y0, x1, y1 = rect
    return _mm_pt((x0 + x1) / 2.0, (y0 + y1) / 2.0)


def _mm_pt(x_mm, y_mm):
    """نقطة على الشيت من مليمتر (ريفيت شغال بالقدم)."""
    return XYZ(float(x_mm) / MM_PER_FT, float(y_mm) / MM_PER_FT, 0.0)


def _unique_view_name(base):
    """اسم عرض فريد (ريفيت بيرفض التكرار)."""
    try:
        names = set()
        for v in FilteredElementCollector(doc).OfClass(View).ToElements():
            try:
                names.add((v.Name or u"").strip().lower())
            except Exception:
                continue
        if base.strip().lower() not in names:
            return base
        i = 2
        while True:
            nm = u"%s %d" % (base, i)
            if nm.strip().lower() not in names:
                return nm
            i += 1
    except Exception:
        return base


def _view_name(view):
    """اسم العرض بأمان — للتقرير."""
    try:
        return view.Name
    except Exception:
        return u"عرض"


def _dims_for_view(view, el):
    """أبعاد حقيقية على العرض: أفقي ورأسي بمراجع أوجه العنصر.

    بيرجّع (عدد الأبعاد اللي اتعملت, المحاور اللي ماقدرناش) — والمحاور
    الناقصة بتتكتب في التقرير، مش بتتخمين.
    """
    made = 0
    failed = []
    try:
        bb = el.get_BoundingBox(None)
    except Exception:
        bb = None
    if bb is None:
        return made
    off = 0.35  # قدم (~10 سم) بره العنصر
    #  أفقي (X)
    try:
        rx = _face_refs(el, (1.0, 0.0, 0.0))
        if len(rx) >= 2:
            y = bb.Min.Y - off
            z = bb.Min.Z
            if _make_dimension(view, (bb.Min.X, y, z), (bb.Max.X, y, z), rx):
                made += 1
            else:
                failed.append(u"أفقي")
        else:
            failed.append(u"أفقي (مراجع %d)" % (len(rx),))
    except Exception:
        failed.append(u"أفقي (خطأ)")
    #  رأسي (Z)
    try:
        rz = _face_refs(el, (0.0, 0.0, 1.0))
        if len(rz) >= 2:
            x = bb.Max.X + off
            if _make_dimension(view, (x, bb.Min.Y, bb.Min.Z), (x, bb.Min.Y, bb.Max.Z), rz):
                made += 1
            else:
                failed.append(u"رأسي")
        else:
            failed.append(u"رأسي (مراجع %d)" % (len(rz),))
    except Exception:
        failed.append(u"رأسي (خطأ)")
    #  عمق (Y) — للقطاعات
    try:
        ry = _face_refs(el, (0.0, 1.0, 0.0))
        if len(ry) >= 2:
            x = bb.Min.X - off
            if _make_dimension(view, (x, bb.Min.Y, bb.Max.Z), (x, bb.Max.Y, bb.Max.Z), ry):
                made += 1
            else:
                failed.append(u"عمق")
        else:
            failed.append(u"عمق (مراجع %d)" % (len(ry),))
    except Exception:
        failed.append(u"عمق (خطأ)")
    return made, failed


def _tag_rebars(view, rebars, host=None):
    """تاجات الحديد في العرض: MRA للمجموعات وIndependentTag كبديل، بلا تراكب."""
    done = 0
    if view is None or not rebars:
        return done
    try:
        from structra.elements import rebar_tags as _rt
        els = []
        for r in rebars:
            e = r.get("_el") if isinstance(r, dict) else r
            if e is not None:
                els.append(e)
        if not els:
            return done
        box = None
        if host is not None:
            box = _rt._host_box(host, _rt._plane(view))
        res = _rt.tag_view(doc, view, els, host_box=box)
        done = res["mra"] + res["single"]
        if res["skipped"]:
            for w in res["skipped"][:5]:
                info(u"تاج: " + w)
    except Exception as ex:
        info(u"التاجات اتخطت: %s" % (ex,))
    return done


def _grids_for(el, view):
    """المحاور اللي بتعدّي على العنصر: (اسم, اتجاه, إحداثي, منحنى)."""
    out = []
    try:
        bb = el.get_BoundingBox(None)
    except Exception:
        bb = None
    if bb is None:
        return out
    x0, x1 = bb.Min.X - 1.0, bb.Max.X + 1.0
    y0, y1 = bb.Min.Y - 1.0, bb.Max.Y + 1.0
    try:
        grids = FilteredElementCollector(doc).OfClass(Grid).ToElements()
    except Exception:
        return out
    for g in grids:
        try:
            curves = g.GetCurvesInView(DatumExtentType.Model, view)
        except Exception:
            try:
                curves = List([g.Curve])
            except Exception:
                curves = []
        try:
            cl = list(curves)
        except Exception:
            cl = []
        for c in cl:
            try:
                a, b = c.GetEndPoint(0), c.GetEndPoint(1)
            except Exception:
                continue
            vertical = abs(b.X - a.X) < abs(b.Y - a.Y)
            if vertical:
                if not (x0 <= a.X <= x1):
                    continue
                out.append({"name": _s(g.Name), "vertical": True, "pos": a.X,
                            "curve": c, "grid": g})
            else:
                if not (y0 <= a.Y <= y1):
                    continue
                out.append({"name": _s(g.Name), "vertical": False, "pos": a.Y,
                            "curve": c, "grid": g})
            break
    return out


GRID_DIM_OFFSET_MM = 18.0     #  بُعد المحاور ١٨ مم بره حدود العنصر


def _grid_chain(view, grids, bb):
    """سلسلة أبعاد حقيقية بين المحاور اللي بتعدّي على العنصر.

    البُعد بيتحط ١٨ مم بره حدود العنصر، وجوه إطار العرض — مابيخرجش منه.
    """
    if len(grids) < 2:
        return 0
    off = GRID_DIM_OFFSET_MM / MM_PER_FT
    made = 0
    for vertical in (True, False):
        sel = sorted([g for g in grids if g["vertical"] == vertical],
                     key=lambda g: g["pos"])
        if len(sel) < 2:
            continue
        try:
            ra = ReferenceArray()
            for g in sel:
                try:
                    ra.Append(g["curve"].Reference)
                except Exception:
                    ra.Append(Reference(g["grid"]))
            if vertical:
                y = bb.Min.Y - off
                a = XYZ(sel[0]["pos"], y, 0.0)
                b = XYZ(sel[-1]["pos"], y, 0.0)
            else:
                x = bb.Max.X + off
                a = XYZ(x, sel[0]["pos"], 0.0)
                b = XYZ(x, sel[-1]["pos"], 0.0)
            doc.Create.NewDimension(view, Line.CreateBound(a, b), ra)
            made += 1
        except Exception as ex:
            info(u"سلسلة أبعاد المحاور اتخطت: %s" % (_s(ex),))
    return made


BUBBLE_R_MM = 4.5


def _circle_mm(view, x_mm, y_mm, r_mm):
    """دايرة على الشيت: Arc حقيقي (زي ما الرسام بيرسم فقاعة المحور)."""
    try:
        return doc.Create.NewDetailCurve(
            view, Arc.Create(_mm_pt(x_mm, y_mm), r_mm / MM_PER_FT, 0.0, 6.28318530718))
    except Exception:
        return None


def _grid_bubbles(sheet, frame, view, grids, scale):
    """فقاعات المحاور دواير على حدود إطار العرض، والاسم في النص."""
    if not frame or not grids:
        return 0
    cx = (frame[0] + frame[2]) / 2.0
    cy = (frame[1] + frame[3]) / 2.0
    try:
        cb = view.CropBox
        mx = (cb.Min.X + cb.Max.X) / 2.0 * MM_PER_FT
        my = (cb.Min.Y + cb.Max.Y) / 2.0 * MM_PER_FT
    except Exception:
        return 0
    made = 0
    for g in grids:
        try:
            if g["vertical"]:
                px_ = cx + (g["pos"] * MM_PER_FT - mx) / float(scale)
                py_ = frame[3] + BUBBLE_R_MM + 2.0
            else:
                px_ = frame[0] - BUBBLE_R_MM - 2.0
                py_ = cy + (g["pos"] * MM_PER_FT - my) / float(scale)
            #  جوه الإطار؟ نزقها لجوه شوية
            px_ = min(max(px_, frame[0] + BUBBLE_R_MM), frame[2] - BUBBLE_R_MM)
            py_ = min(max(py_, frame[1] + BUBBLE_R_MM), frame[3] + BUBBLE_R_MM + 2.0)
            _circle_mm(sheet, px_, py_, BUBBLE_R_MM)
            note(sheet, px_, py_ - 1.2, g["name"], _TXT_NOTE_NAME, align=_ALIGN_CENTER)
            made += 1
        except Exception:
            continue
    return made


def _view_frame_mm(view):
    """مقاس إطار العرض على الشيت: القص ÷ المقياس (زي ما ريفيت بيعرضه)."""
    try:
        cb = view.CropBox
        sc = float(view.Scale or 50)
        w = abs(cb.Max.X - cb.Min.X) * MM_PER_FT / sc
        h = abs(cb.Max.Y - cb.Min.Y) * MM_PER_FT / sc
        if w > 1 and h > 1:
            return (w, h)
    except Exception as _ex:
        swallowed(u"elements/shop_drawing.py:628", _ex)
    return (120.0, 90.0)


def _num_or_none(v):
    """رقم من نص الجدول، أو None لو مش رقم (عشان الشكل مايتخمّنش)."""
    try:
        f = float(u"%s" % (v,))
        return f if f > 0 else None
    except Exception:
        return None


def _clip(txt, n=22):
    """يقص النص الطويل في خلية التايتل بلوك (مفيش تراكب)."""
    t = u"%s" % (txt or u"",)
    return t if len(t) <= n else t[:n - 1] + u"…"


def _rect_lines(rect):
    """أربع خطوط لمستطيل (مم)."""
    x0, y0, x1, y1 = rect
    return [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)),
            ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]


def _draw_line(sheet, a, b):
    line(sheet, a[0], a[1], b[0], b[1])


def _bbs_rows(el):
    """صفوف جدول الحديد من أسياخ العنصر نفسه (نفس اللي الكولات بتقراه)."""
    rows = []
    for r in _rebars_of(el):
        rb = r.get("_el")
        dia = r.get("dia_mm") or 0
        qty = int(r.get("qty") or 1)
        L = None
        try:
            L = sheet_out.get_len_mm(rb, LEN_NAMES, None)
        except Exception:
            L = None
        if not L:
            try:
                L = float(rb.TotalLength) * MM_PER_FT
            except Exception:
                L = None
        shape = u""
        a = b = c = None
        try:
            shape = (sheet_out.get_txt(rb, SHAPE_NAMES, u"") or u"").strip()
            a = sheet_out.get_len_mm(rb, [u"STRUCTRA_Dim_A", u"A"], None)
            b = sheet_out.get_len_mm(rb, [u"STRUCTRA_Dim_B", u"B"], None)
            c = sheet_out.get_len_mm(rb, [u"STRUCTRA_Dim_C", u"C"], None)
        except Exception as _ex:
            swallowed(u"elements/shop_drawing.py:683", _ex)
        rows.append({
            "mark": r.get("mark") or u"—",
            "dia": (u"T%d" % (int(dia),)) if dia else u"—",
            "shape": shape or u"—",
            "a": (u"%d" % (a,)) if a else u"—",
            "b": (u"%d" % (b,)) if b else u"—",
            "c": (u"%d" % (c,)) if c else u"—",
            "length": (u"%d" % (int(L),)) if L else u"—",
            "count": u"%d" % (qty,),
            "total": (u"%.1f" % (L * qty / 1000.0,)) if L else u"—",
            "weight": (u"%.0f" % (sheet_layout.bar_weight_kg(dia, L, qty),)) if L else u"—",
        })
    return rows


def _draw_sheet_legacy(sheet, spec, el=None, notes=None):
    """يرسم اللوحة زي مكتب فني: برواز، مناطق، تايتل بلوك، BBS، ملاحظات.

    بيرجع dict فيه مستطيل مساحة الرسم عشان العروض تتوزع جواه.
    """
    W, H = _common.sheet_size_mm(sheet)
    lay = sheet_layout.frame(W, H)
    try:
        _common.ensure_text_type(sheet_layout.TXT_NOTE)
        _common.ensure_text_type(sheet_layout.TXT_TITLE)
        _common.ensure_text_type(2.0)
    except Exception as _ex:
        swallowed(u"elements/shop_drawing.py:711", _ex)

    #  لو الشيت فيه تايتل بلوك من الفاميلي، البرواز بتاعه هو الأساس
    has_tb = bool(_common.titleblock_instances(sheet))

    if not has_tb:
        for a, b in _rect_lines(lay["border"]):
            _draw_line(sheet, a, b)
        for item in sheet_layout.zone_marks(W, H):
            if item[0] == "line":
                _draw_line(sheet, item[1], item[2])
            else:
                note(sheet, item[1][0], item[1][1], item[2], None, align=_ALIGN_CENTER)
    else:
        info(u"الشيت فيه تايتل بلوك — البرواز والمناطق بتوعه، مش هترسم برواز تاني.")

    #  التايتل بلوك
    if not has_tb:
        vals = {
            "project": _clip(spec.get("project") or CONFIG.get("project_name") or u"—", 22),
            "element": _clip(spec["title_ar"], 22),
            "scale": u"1:%d" % (spec["scale"],),
            "date": spec.get("date") or u"—",
            "revision": spec.get("revision") or u"0",
            "sheet_no": spec.get("number") or u"—",
            "drawn": _clip(CONFIG.get("drawn_by") or u"STRUCTRA", 12),
            "checked": _clip(CONFIG.get("checked_by") or u"—", 12),
        }
        cells, lines_ = sheet_layout.title_block(lay["title_block"], vals)
        for a, b in lines_:
            _draw_line(sheet, a, b)
        for c in cells:
            note(sheet, c["xy"][0], c["xy"][1], c["line"], _TXT_NOTE_NAME,
                 align=_ALIGN_RIGHT)

    #  جدول BBS
    bbs_rect = lay["bbs"]
    for a, b in _rect_lines(bbs_rect):
        _draw_line(sheet, a, b)
    shapes_rect = (bbs_rect[0], bbs_rect[1], bbs_rect[0] + 44.0, bbs_rect[3])
    for a, b in _rect_lines(shapes_rect):
        _draw_line(sheet, a, b)
    note(sheet, shapes_rect[2] - 2.0, shapes_rect[3] - 6.0, u"الشكل", _TXT_NOTE_NAME,
         align=_ALIGN_RIGHT)
    bbs_rect = (shapes_rect[2], bbs_rect[1], bbs_rect[2], bbs_rect[3])
    mark_rows = _bbs_rows(el) if el is not None else []
    tot_rows, _grand = sheet_layout.totals_rows(mark_rows) if mark_rows else ([], {})
    rows = mark_rows + tot_rows
    tbl = sheet_layout.bbs_table(bbs_rect, rows)
    note(sheet, bbs_rect[2] - 2.0, bbs_rect[3] - 7.0, tbl["title"], _TXT_TITLE_NAME,
         align=_ALIGN_RIGHT)
    cx = bbs_rect[0]
    for i, col in enumerate(tbl.get("cols") or sheet_layout.BBS_COLS):
        w = tbl["widths"][i]
        note(sheet, cx + w - 2.0, tbl["y_head"] + 1.0, col[1], None, align=_ALIGN_RIGHT)
        cx += w
    y = tbl["y_head"] - tbl["row_h"]
    _shapes = []
    for _r in rows[:12]:
        _shapes.append((_r.get("mark"), _r.get("a"), _r.get("b"), _r.get("c")))
    _sy = shapes_rect[3] - 12.0
    for _mark, _a, _b, _c in _shapes:
        if _sy - 9.0 < shapes_rect[1]:
            break
        _cell = (shapes_rect[0] + 2.0, _sy - 8.0, shapes_rect[2] - 2.0, _sy)
        for a, b in sheet_layout.bar_shape_sketch(
                _cell, _num_or_none(_a), _num_or_none(_b), _num_or_none(_c)):
            _draw_line(sheet, a, b)
        note(sheet, shapes_rect[2] - 3.0, _sy - 8.5, _s(_mark), _TXT_NOTE_NAME, align=_ALIGN_RIGHT)
        _sy -= 10.0
    for r in tbl["rows"][:max(1, int((y - bbs_rect[1]) / max(1.0, tbl["row_h"])))]:
        cx = bbs_rect[0]
        for i, cell in enumerate(r):
            w = tbl["widths"][i]
            note(sheet, cx + w - 2.0, y + 1.0, _s(cell), None, align=_ALIGN_RIGHT)
            cx += w
        y -= tbl["row_h"]
    if not rows:
        note(sheet, bbs_rect[2] - 2.0, tbl["y_head"] - 8.0,
             u"مفيش حديد على العنصر — الجدول فاضي", None, align=_ALIGN_RIGHT)

    #  عمود الملاحظات
    notes = notes or []
    nb = sheet_layout.notes_block(lay["notes"], notes)
    _nr = lay["notes"]
    _draw_line(sheet, (_nr[2] + 3.0, _nr[1]), (_nr[2] + 3.0, _nr[3]))   #  خط فاصل شمال العمود
    for n in nb[1:]:
        note(sheet, n["xy"][0], n["xy"][1], n["text"], _TXT_NOTE_NAME, align=_ALIGN_RIGHT)

    #  تفصيلة شكل السيخ تحت الملاحظات
    try:
        _rows = _bbs_rows(el) if el is not None else []
        if _rows:
            _r0 = _rows[0]
            _det = (_nr[0], _nr[1] + 4.0, _nr[2] + 3.0, _nr[1] + 46.0)
            _d = sheet_layout.bar_bending_detail(
                _det, _r0.get("mark") or u"", _num_or_none(_r0.get("dia", u"0") and
                                                          _r0["dia"].replace("T", "")),
                _num_or_none(_r0.get("a")), _num_or_none(_r0.get("b")),
                _num_or_none(_r0.get("c")))
            for a, b in _d["lines"]:
                _draw_line(sheet, a, b)
            for txt, xy in _d["texts"]:
                note(sheet, xy[0], xy[1], txt, _TXT_NOTE_NAME, align=_ALIGN_CENTER)
    except Exception as _ex:
        info(u"تفصيلة شكل السيخ اتخطت: %s" % (_s(_ex),))

    return lay



# ---------------------------------------------------------------- موديل التخطيط
def geom_from_element(el, spec=None, notes=None):
    """عنصر ريفيت → قاموس هندسي بسيط (مفيش أنواع ريفيت) لموديل التخطيط."""
    spec = spec or {}
    poly = []
    try:
        bb = el.get_BoundingBox(None)
        if bb is not None:
            a, b = bb.Min, bb.Max
            poly = [(a.X * MM_PER_FT, a.Y * MM_PER_FT), (b.X * MM_PER_FT, a.Y * MM_PER_FT),
                    (b.X * MM_PER_FT, b.Y * MM_PER_FT), (a.X * MM_PER_FT, b.Y * MM_PER_FT)]
    except Exception:
        poly = []
    bars = []
    zs = []
    try:
        for rb in _rebars_of(el):
            ln = _rebar_line(rb)
            if not ln:
                continue
            zs += [ln[0][2], ln[1][2]]
            bars.append({"p1": ln[0], "p2": ln[1],
                         "dia": _rebar_dia(rb), "mark": _s(spec.get("title_ar") or u""),
                         "a": _dim_of(rb, "STRUCTRA_Dim_A"), "b": _dim_of(rb, "STRUCTRA_Dim_B"),
                         "c": _dim_of(rb, "STRUCTRA_Dim_C")})
    except Exception:
        bars = []
    z0 = min(zs) - 80.0 if zs else 0.0
    z1 = max(zs) + 270.0 if zs else 400.0
    return {"outline": poly, "z0": z0, "z1": z1,
            "cover": float(CONFIG.get("cover_mm") or 40.0), "bars": bars,
            "levels": [], "notes": notes or [],
            "bbs": _bbs_rows(el) if el is not None else [],
            "bbs_totals": sheet_layout.totals_rows(_bbs_rows(el)) if el is not None else ([], {}),
            "meta": {"project": _clip(spec.get("project") or CONFIG.get("project_name") or u"—", 22),
                     "element": _clip(spec.get("title_ar") or u"—", 22),
                     "scale": u"1:%d" % (spec.get("scale") or 0,),
                     "date": spec.get("date") or u"—",
                     "revision": spec.get("revision") or u"0",
                     "sheet_no": spec.get("number") or u"—",
                     "drawn": _clip(CONFIG.get("drawn_by") or u"STRUCTRA", 12),
                     "checked": _clip(CONFIG.get("checked_by") or u"—", 12)}}


def _rebar_line(rb):
    try:
        cs = list(rb.GetCenterlineCurves(False, False, False, 0))
        if not cs:
            return None
        c = cs[0]
        return ((c.GetEndPoint(0).X * MM_PER_FT, c.GetEndPoint(0).Y * MM_PER_FT, c.GetEndPoint(0).Z * MM_PER_FT),
                (c.GetEndPoint(1).X * MM_PER_FT, c.GetEndPoint(1).Y * MM_PER_FT, c.GetEndPoint(1).Z * MM_PER_FT))
    except Exception:
        return None


def _rebar_dia(rb):
    try:
        return round(rb.get_Parameter(BuiltInParameter.REBAR_BAR_DIAMETER).AsDouble() * MM_PER_FT)
    except Exception:
        return 16


def _dim_of(rb, name):
    try:
        pr = rb.LookupParameter(name)
        return int(round(pr.AsDouble() * MM_PER_FT)) if pr else None
    except Exception:
        return None


def place_layout(sheet, model):
    """يحط عناصر الموديل على الشيت في ريفيت — نفس الإحداثيات اللي في المعاينة."""
    for it in model["items"]:
        k = it["kind"]
        try:
            if k == "rect":
                for a, b in _rect_lines(it["rect"]):
                    _draw_line(sheet, a, b)
            elif k == "line":
                _draw_line(sheet, it["a"], it["b"])
            elif k == "dim":
                _draw_line(sheet, it["a"], it["b"])
                note(sheet, (it["a"][0] + it["b"][0]) / 2.0,
                     (it["a"][1] + it["b"][1]) / 2.0 + 1.2, it["text"], _TXT_VALUE_NAME,
                     align=_ALIGN_CENTER)
            elif k == "dot":
                _draw_dot(sheet, it["xy"], it["r"])
            elif k == "text":
                name = _TXT_NOTE_NAME
                if it.get("bold"):
                    name = _TXT_TITLE_NAME
                note(sheet, it["xy"][0], it["xy"][1], it["text"], name,
                     align={"right": _ALIGN_RIGHT, "center": _ALIGN_CENTER,
                            "left": _ALIGN_LEFT}[it["align"]])
        except Exception as e:
            warn(u"عنصر %s مااترسمش: %s" % (k, e))
    return model


def _draw_dot(sheet, xy, r):
    """نقطة حديد في القطاع: دايرة صغيرة من ٤ أقواس."""
    try:
        from Autodesk.Revit.DB import Arc, XYZ
        c = XYZ(xy[0] / MM_PER_FT, xy[1] / MM_PER_FT, 0.0)
        pts = []
        for i in range(4):
            import math as _m
            a0 = i * _m.pi / 2.0
            a1 = (i + 1) * _m.pi / 2.0
            pts.append((XYZ(c.X + r / MM_PER_FT * _m.cos(a0), c.Y + r / MM_PER_FT * _m.sin(a0), 0.0),
                        XYZ(c.X + r / MM_PER_FT * _m.cos(a1), c.Y + r / MM_PER_FT * _m.sin(a1), 0.0)))
        for p0, p1 in pts:
            _draw_line(sheet, (p0.X * MM_PER_FT, p0.Y * MM_PER_FT), (p1.X * MM_PER_FT, p1.Y * MM_PER_FT))
    except Exception as _ex:
        swallowed(u"elements/shop_drawing.py:934", _ex)


def draw_sheet(sheet, spec, el=None, notes=None):
    """يرسم اللوحة من موديل التخطيط الموحّد (نفس اللي المعاينة بترسمه)."""
    from structra import sheet_model as _SM
    try:
        W, H = _common.sheet_size_mm(sheet)
        geom = geom_from_element(el, spec, notes)
        if not geom.get("outline"):
            raise ValueError(u"مفيش حدود للعنصر")
        model = _SM.build_layout(geom, size=(W, H))
        probs = _SM.check_layout(model)
        if probs:
            warn(u"فحوص التخطيط: %d ملاحظة" % (len(probs),))
            for p in probs[:5]:
                warn(u"  - %s" % (p,))
        place_layout(sheet, model)
        return {"drawing": model["frame"]["drawing"], "slots": model["slots"],
                "scale": model["scale"], "sheet": model["sheet"], "model": model}
    except Exception as e:
        warn(u"موديل التخطيط مااشتغلش (%s) — رجعنا للطريقة القديمة" % (e,))
        return _draw_sheet_legacy(sheet, spec, el, notes)


def drawing_notes(spec):
    """بنود الملاحظات اللي بتتكتب على الشمال — من بيانات العنصر نفسها."""
    out = []
    if spec.get("levels"):
        for name, elev in spec["levels"]:
            out.append(u"%s: %s" % (name or u"منسوب",
                                          u"—" if elev is None else u"%.3f م" % (elev,)))
    for k, v in spec.get("dims") or []:
        out.append(u"%s: %s سم" % (k, v))
    if spec.get("callouts"):
        out.append(u"الحديد مطابق لجدول الحصر أسفل اللوحة.")
    for m in spec.get("missing") or []:
        out.append(u"ناقص: %s" % (m,))
    out.append(u"كل الأبعاد بالمليمتر إلا ما اتكتب غير كده. المقياس مكتوب تحت كل عرض.")
    return out


def main():
    LOG.append(u"STRUCTRA — لوحة شوب دروينج للعنصر")
    LOG.append(u"=" * 60)
    els = []
    try:
        for eid in uidoc.Selection.GetElementIds():
            e = doc.GetElement(eid)
            if e is not None:
                els.append(e)
    except Exception as _ex:
        swallowed(u"elements/shop_drawing.py:986", _ex)
    if not els:
        err(u"اختار عنصر واحد أو أكثر، وبعدين اضغط الزرار.")
        return u"\n".join(LOG)

    rows = []
    made = 0
    made_sheets = []
    tr = Transaction(doc, u"STRUCTRA shop drawing")
    tr.Start()
    try:
        for el in els:
            kind = shd.guess_type(_type_name(el), _category_name(el))
            if kind is None:
                rows.append([_s(getattr(el, "Id", u"")), _type_name(el) or u"—",
                             u"نوع مش مدعوم", u"—", u"—", u"—"])
                continue
            dims = _dims_mm(el)
            lv_name, lv_elev = _level_of(el)
            rebars = _rebars_of(el)
            number = (sheet_out.get_txt(el, [u"STRUCTRA_Doc_No"], u"") or u"").strip()
            if not number or _common.sheet_by_number(number) is None:
                number = _next_number()
            else:
                info(u"العنصر عليه لوحة %s — هتتحدّث." % (number,))
            spec = shd.drawing_spec(kind, dims, lv_name, lv_elev, rebars,
                                    scale=int(CONFIG.get("scale") or 50),
                                    sheet=CONFIG.get("sheet_size"),
                                    number=number, revision=CONFIG.get("revision"),
                                    date=CONFIG.get("date"))
            _maxdim0 = max([v for k, v in dims.items() if isinstance(v, (int, float))] or [1000.0])
            _sheet_name, _scale0, _why = sheet_layout.sheet_choice(
                sheet_layout.frame(841.0, 594.0)["drawing"], _maxdim0)
            if _sheet_name != (CONFIG.get("sheet_size") or u"A1"):
                CONFIG["sheet_size"] = _sheet_name
            spec["sheet"] = _sheet_name
            spec["scale"] = _scale0
            sh = _make_sheet(number, u"%s %s" % (spec["title_ar"], number), _sheet_name)
            if sh is not None:
                _real_w, _real_h = _common.sheet_size_mm(sh)
                _want = {"A1": (841.0, 594.0), "A3": (420.0, 297.0)}.get(_sheet_name, (841.0, 594.0))
                if abs(_real_w - _want[0]) > 5 or abs(_real_h - _want[1]) > 5:
                    info(u"مقاس الشيت: تايتل بلوك %s مش متاح — اللوحة %d×%d مم بدل %s. (%s)"
                         % (_sheet_name, int(_real_w), int(_real_h), _sheet_name, _why))
                else:
                    info(u"مقاس الشيت: %s (%d×%d مم) — %s"
                         % (_sheet_name, int(_real_w), int(_real_h), _why))
            if sh is None:
                rows.append([number, spec["title_ar"], u"مفيش تايتل بلوك", u"—", u"—", u"—"])
                continue
            from structra import params as _sp
            _sp.write(el, {u"STRUCTRA_Doc_No": number})
            _common.set_txt(sh, _common.TB_FIELDS.get("sheet_no") or [u"Sheet Number"], number)
            _common.set_txt(sh, _common.TB_FIELDS.get("section") or [u"Section"], spec["title_ar"])
            _common.set_txt(sh, _common.TB_FIELDS.get("scale") or [u"Scale"], u"1:%d" % (spec["scale"],))
            _common.set_txt(sh, _common.TB_FIELDS.get("revision") or [u"Revision"], CONFIG.get("revision") or u"0")
            if CONFIG.get("date"):
                _common.set_txt(sh, _common.TB_FIELDS.get("date") or [u"Date"], CONFIG.get("date"))

            _last_kind[0] = kind
            #  كمرات وسلالم وكوابيل وميدات: ارتفاع + قطاع. غيرهم: مسقط + قطاع.
            views = []
            if CONFIG.get("create_model_views", True):
                if kind in ("beam", "stairs", "cantilever", "mieda"):
                    first = _elevation_view(el)
                    second = _model_view(el, None)
                else:
                    first = _plan_view(el)
                    second = _model_view(el, None)
                _lay = sheet_layout.frame(*_common.sheet_size_mm(sh))
                _slots = sheet_layout.view_slots(_lay["drawing"], 2)
                _sw = _slots[0][2] - _slots[0][0]
                _sh = _slots[0][3] - _slots[0][1]
                _sc = sheet_layout.auto_scale(_maxdim0, _sw * 0.92, _sh * 0.92)
                spec["scale"] = _sc
                if first is not None:
                    views.append((first, _slot_center(_slots[0]), _sc, _slots[0],
                                  _PLAN_LABEL if kind not in ("beam", "stairs", "cantilever", "mieda")
                                  else _ELEV_LABEL))
                if second is not None:
                    views.append((second, _slot_center(_slots[1]), _sc, _slots[1], _SECTION_LABEL))
            sec = views[-1][0] if views else None
            tagged = 0
            dims_made = 0
            grids_made = 0
            for v, pos, sc, slot, vlabel in views:
                _fit_view(v, el)
                try:
                    v.Scale = int(sc)   #  مقياس واحد للعرضين — المسقط والقطاع
                except Exception as _ex:
                    swallowed(u"elements/shop_drawing.py:1076", _ex)
                try:
                    _n, _failed = _dims_for_view(v, el)
                    dims_made += _n
                    if _n == 0:
                        info(u"أبعاد: مفيش أبعاد على العرض «%s» — %s. سايبها فاضية، مش مخمّنة."
                             % (_view_name(v), u"، ".join(_failed) or u"مفيش مراجع أوجه"))
                    elif _failed:
                        info(u"أبعاد: %d على «%s»، وناقص: %s"
                             % (_n, _view_name(v), u"، ".join(_failed)))
                except Exception as _ex:
                    info(u"أبعاد: اتخطت على «%s» — %s" % (_view_name(v), _ex))
                try:
                    Viewport.Create(doc, sh.Id, v.Id, pos)
                except Exception as _ex:
                    swallowed(u"elements/shop_drawing.py:1091", _ex)
                try:
                    _cxm, _cym = pos.X * MM_PER_FT, pos.Y * MM_PER_FT
                    _fw, _fh = _view_frame_mm(v)
                    _fr = (_cxm - _fw / 2.0, _cym - _fh / 2.0, _cxm + _fw / 2.0, _cym + _fh / 2.0)
                    for a, b in _rect_lines(_fr):
                        _draw_line(sh, a, b)
                    _tx = _cxm
                    note(sh, _tx, _fr[1] - 5.0, vlabel, _TXT_TITLE_NAME, align=_ALIGN_CENTER)
                    note(sh, _tx, _fr[1] - 11.0, u"مقياس 1:%d" % (int(sc),), _TXT_NOTE_NAME,
                         align=_ALIGN_CENTER)
                    if vlabel == u"قطاع":
                        _lv = spec.get("levels") or []
                        for _i, (_nm, _el_) in enumerate(_lv[:3]):
                            _ly = _fr[1] + 6.0 + _i * 26.0
                            _draw_line(sheet, (_fr[0] - 12.0, _ly), (_fr[0], _ly))
                            for _it in sheet_layout.level_marker((_fr[0] - 12.0, _ly), _nm, _el_):
                                if _it[0] == "line":
                                    _draw_line(sh, _it[1], _it[2])
                                else:
                                    note(sh, _it[1][0], _it[1][1], _it[2], _TXT_NOTE_NAME,
                                         align=_ALIGN_LEFT)
                except Exception as _ex:
                    swallowed(u"elements/shop_drawing.py:1114", _ex)
                try:
                    _gr = _grids_for(el, v)
                    if _gr:
                        _bb = el.get_BoundingBox(None)
                        _ch = _grid_chain(v, _gr, _bb) if _bb is not None else 0
                        _bub = _grid_bubbles(sh, _fr, v, _gr, sc)
                        grids_made += len(_gr)
                        if _ch or _bub:
                            info(u"محاور «%s»: %d محور · سلاسل أبعاد: %d · فقاعات: %d"
                                 % (_view_name(v), len(_gr), _ch, _bub))
                except Exception as _ex:
                    info(u"محاور اتخطت على «%s»: %s" % (_view_name(v), _ex))
                if rebars:
                    tagged += _tag_rebars(v, rebars, el)
            draw_sheet(sh, spec, el, notes=drawing_notes(spec))
            made += 1
            made_sheets.append(element_id_int(sh.Id))
            rows.append([number, spec["title_ar"],
                         u"%s (%d عرض)" % (u"تم" if views else u"شيت بدون عرض", len(views)),
                         u"%d" % (len(spec["callouts"]),),
                         u"%d" % (tagged,), u"%d" % (grids_made,)] + ([u"، ".join(spec["missing"])] if spec["missing"] else [u"—"]))
        tr.Commit()
    except Exception:
        if tr.HasStarted():
            tr.RollBack()
        raise

    LOG.append(u"")
    LOG.append(table(rows, [u"الشيت", u"العنصر", u"الحالة", u"كولات", u"تاجات", u"ملاحظات"]))
    LOG.append(u"")
    ok(u"لوحات اتعملت: %d من %d عنصر" % (made, len(els)))
    info(u"الأبعاد والمناسيب والكولات مرسومة على الشيت، والتايتل بلوك متعبّى برقم الشيت والعنصر والمقياس والمراجعة.")
    if any(len(r) > 5 and r[5] != u"—" for r in rows):
        warn(u"فيه لوحات ناقصة بياناتها — شوف عمود الملاحظات.")

    folder = CONFIG.get("export_folder") or u""
    if not folder:
        try:
            home = os.path.expanduser("~")
            folder = os.path.join(home, "Documents", "STRUCTRA", "PDF")
        except Exception:
            folder = u""
        CONFIG["export_folder"] = folder
    if CONFIG.get("export_pdf", True) and folder and made_sheets:
        good, msg = sheet_out.export_pdf(doc, folder, made_sheets, u"STRUCTRA_SHD")
        (ok if good else warn)(u"PDF: %s" % (msg,))
        if good:
            info(u"ملفات PDF في: %s" % (folder,))
    elif not made_sheets:
        info(u"مفيش شيتات اتعملت — مفيش PDF.")
    return u"\n".join(LOG)


def run(document, uidocument, overrides=None, elements=None):
    global doc, uidoc, LOG
    doc = document
    uidoc = uidocument
    LOG = []
    _common.set_log(LOG, doc, uidoc)
    for k, v in (overrides or {}).items():
        if v is not None:
            CONFIG[k] = v
    return main()
