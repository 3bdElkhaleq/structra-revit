# -*- coding: utf-8 -*-
# ============================================================================
#  تقسيم العروض على الشيت
#  محرك STRUCTRA — اتولد من 23_views_layout.py (نفس المنطق، من غير هيدر دينامو).
#  بينادي عليه من زرار الإضافة: run(doc, uidoc, overrides)
# ============================================================================


import Autodesk.Revit.DB
import Autodesk.Revit.DB.Architecture
from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List
from structra.elements import _common
from structra.elements._common import (MM, _s, all_views, err, fmt, info, layout_slots, ok, place_on_sheet, sheet_by_number, sheet_size_mm, sorted_sheets, table, view_by_name, viewport_ids, views_on_sheet, warn)

# globals بتتظبط من run()
doc = None
uidoc = None
LOG = []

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

    _tr = Transaction(doc, u"STRUCTRA")

    _tr.Start()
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
        _tr.Commit()
    except Exception:
        if _tr.HasStarted():
            _tr.RollBack()
        raise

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
    _common.set_log(LOG, doc, uidoc)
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
