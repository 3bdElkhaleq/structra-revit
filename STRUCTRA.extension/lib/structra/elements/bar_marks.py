from structra.revit_compat import element_id_int
# -*- coding: utf-8 -*-
# ============================================================================
#  ترقيم الأسياخ
#  محرك STRUCTRA — اتولد من 26_bar_marks.py (نفس المنطق، من غير هيدر دينامو).
#  بينادي عليه من زرار الإضافة: run(doc, uidoc, overrides)
# ============================================================================


import Autodesk.Revit.DB
import Autodesk.Revit.DB.Architecture
from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List
from structra.elements import _common
from structra.elements._common import (MM, _s, err, get_txt, info, instances_of, note, ok, sheet_by_number, table, warn)

# globals بتتظبط من run()
doc = None
uidoc = None
LOG = []

CONFIG = {
    # ---- العناصر: selected (اللي مختاره) / all (كل العناصر اللي عليها حديد)
    "source": u"all",
    "host_categories": [u"beams", u"columns", u"footings"],

    # ---- الترقيم
    "prefix": u"",
    "start": 1,
    "per_host": True,        # كل عنصر يبدأ من 1 (زي NO=1 / NO=2 على اللوحة)
    "digits": 2,
    "set_schedule_mark": True,

    # ---- كتابة العلامات كنصوص على شيت (اختياري)
    "write_labels": False,
    "label_sheet": u"",       # رقم الشيت
    "label_x_mm": 20.0,
    "label_y_mm": 560.0,
    "label_step_mm": 6.0,
    "label_max": 40,
}


# ============================================================================
#  2) مساعدات
# ============================================================================
CATS = {
    u"beams": BuiltInCategory.OST_StructuralFraming,
    u"columns": BuiltInCategory.OST_StructuralColumns,
    u"footings": BuiltInCategory.OST_StructuralFoundation,
    u"floors": BuiltInCategory.OST_Floors,
    u"walls": BuiltInCategory.OST_Walls,
    u"mieda": BuiltInCategory.OST_StructuralFraming,
}


def rebars_of(host):
    try:
        hd = RebarHostData.GetRebarHostData(host)
        if hd is None:
            return []
        return list(hd.GetRebarsInHost())
    except Exception:
        return []


def hosts():
    src = (CONFIG.get("source") or u"all").strip().lower()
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
    seen = set()
    for key in (CONFIG.get("host_categories") or [u"beams"]):
        bic = CATS.get((key or u"").strip().lower())
        if bic is None:
            warn(u"فئة غير معروفة في host_categories: {}".format(_s(key)))
            continue
        for e in instances_of(bic):
            try:
                eid = element_id_int(e.Id)
            except Exception:
                eid = id(e)
            if eid in seen:
                continue
            seen.add(eid)
            out.append(e)
    return out


def mark_of(el, idx):
    v = get_txt(el, [u"Mark", u"علامة", u"العلامة", u"Type Mark", u"رقم"])
    v = (v or u"").strip()
    if not v:
        try:
            v = _s(el.Name)
        except Exception:
            v = u"E{}".format(idx + 1)
    return v


def bar_text(rb):
    dia = 0.0
    try:
        bt = doc.GetElement(rb.GetBarTypeId())
        if bt is not None:
            for nm in [u"Bar Diameter", u"قطر السيخ"]:
                p = bt.LookupParameter(nm)
                if p is not None:
                    dia = MM(p.AsDouble())
                    break
    except Exception:
        pass
    try:
        q = int(rb.Quantity)
    except Exception:
        q = 1
    return u"{}T{}".format(q, int(round(dia))) if dia > 0 else u"{}T?".format(q)


# ============================================================================
#  3) الشغل
# ============================================================================
def main():
    LOG.append(u"سكريبت 26 — ترقيم الأسياخ والعلامات (NO=1 / NO=2)")
    LOG.append(u"=" * 60)

    els = hosts()
    if not els:
        err(u"مفيش عناصر. اختار عناصر أو غيّر CONFIG[\"source\"].")
        return u"\n".join(LOG)

    rows = []
    labels = []
    n_bars = 0
    n_hosts = 0
    counter = int(CONFIG.get("start") or 1)
    digits = int(CONFIG.get("digits") or 2)
    prefix = CONFIG.get("prefix") or u""

    _tr = Transaction(doc, u"STRUCTRA")

    _tr.Start()
    try:
        for idx, el in enumerate(els):
            rs = rebars_of(el)
            if not rs:
                continue
            n_hosts += 1
            if CONFIG.get("per_host", True):
                counter = int(CONFIG.get("start") or 1)
            mark = mark_of(el, idx)
            got = 0
            for rb in rs:
                code = u"{}{}".format(prefix, str(counter).zfill(digits))
                if CONFIG.get("set_schedule_mark", True):
                    try:
                        rb.ScheduleMark = code
                        got += 1
                    except Exception as ex:
                        if n_bars == 0:
                            err(u"مش قادر أكتب Schedule Mark: " + _s(ex))
                labels.append(u"{} : NO={}   {}".format(mark, code, bar_text(rb)))
                counter += 1
                n_bars += 1
            rows.append([mark, str(len(rs)), str(got)])
        _tr.Commit()
    except Exception:
        if _tr.HasStarted():
            _tr.RollBack()
        raise

    LOG.append(u"")
    if rows:
        LOG.append(table(rows[:50], [u"العنصر", u"عدد الأسياخ", u"اترقّم"]))
        if len(rows) > 50:
            info(u"... و{} عنصر كمان".format(len(rows) - 50))
    LOG.append(u"")
    ok(u"عناصر عليها حديد: {}   |   أسياخ اترقمت: {}".format(n_hosts, n_bars))

    # العلامات كنصوص على الشيت
    if CONFIG.get("write_labels"):
        sheet = sheet_by_number(CONFIG.get("label_sheet"))
        if sheet is None:
            try:
                if uidoc.ActiveView is not None and \
                        uidoc.ActiveView.ViewType.ToString() == u"DrawingSheet":
                    sheet = uidoc.ActiveView
            except Exception:
                pass
        if sheet is None:
            warn(u"مفيش شيت للعلامات (CONFIG[\"label_sheet\"] فاضي والشيت مش مفتوح).")
        else:
            y = float(CONFIG.get("label_y_mm") or 560.0)
            step = float(CONFIG.get("label_step_mm") or 6.0)
            mx = int(CONFIG.get("label_max") or 40)
            _tr = Transaction(doc, u"STRUCTRA")
            _tr.Start()
            try:
                for txt in labels[:mx]:
                    note(sheet, float(CONFIG.get("label_x_mm") or 20.0), y, txt)
                    y -= step
                ok(u"{} علامة اتكتبت على الشيت {}.".format(min(len(labels), mx), sheet.SheetNumber))
                _tr.Commit()
            except Exception:
                if _tr.HasStarted():
                    _tr.RollBack()
                raise
            if len(labels) > mx:
                info(u"في {} علامة كمان مش مكتوبة (label_max = {}).".format(len(labels) - mx, mx))

    LOG.append(u"")
    info(u"الترقيم بيمشي على ترتيب الأسياخ جوه كل عنصر (per_host = True): "
         u"يعني NO=1 و NO=2 لنفس الكمرة، زي معيار المشروع.")
    info(u"العلامات دي بتظهر في جدول الحديد في ريفيت (Schedule Mark) وبتتحط "
         u"على الشيت كنصوص لو write_labels = True.")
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
