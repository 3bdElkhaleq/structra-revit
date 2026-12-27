# -*- coding: utf-8 -*-
# ============================================================================
#  تعبئة التايتل بلوك
#  محرك STRUCTRA — اتولد من 25_titleblock_fill.py (نفس المنطق، من غير هيدر دينامو).
#  بينادي عليه من زرار الإضافة: run(doc, uidoc, overrides)
# ============================================================================


import Autodesk.Revit.DB
import Autodesk.Revit.DB.Architecture
from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List
from structra.elements import _common
from structra.elements._common import (TB_FIELDS, _s, err, info, ok, set_project_fields, set_txt, sheet_by_number, sheet_size_mm, sorted_sheets, table, titleblock_instances, warn)

# globals بتتظبط من run()
doc = None
uidoc = None
LOG = []

CONFIG = {
    # ---- بيانات المشروع (بتتكتب في Project Information مرة واحدة)
    "apply_to_project_info": True,
    "project": {
        # "project": u"MILITARY ACADEMY",
        # "project_no": u"32147",
        # "owner": u"الفيئة الهندسية للقوات المسلحة",
        # "entity": u"وزارة الدفاع",
        # "consultant": u"INTERNATIONAL CONSULTING ENGINEERS - DCA STUDIO",
        # "project_date": u"MAY. 2023",
    },

    # ---- حقول على كل شيت (بتتكتب في التايتل بلوك)
    "sheet_fields": {
        # "scale": u"1:100",
        # "sheet_size": u"A1",
        # "structural_class": u"ST 400E",
        # "building_type": u"S",
    },

    # ---- شيتات معيّنة بمراجعة أو تاريخ مختلف
    # {"SD-01": {"revision": u"1", "sheet_date": u"JUN. 2023"}}
    "per_sheet": {},

    # ---- فاضي = كل الشيتات
    "sheets": [],

    # ---- يطبع أسماء البارامترات الموجودة في التايتل بلوك (مرة واحدة)
    "show_titleblock_params": True,
}


# ============================================================================
#  2) الشغل
# ============================================================================
def param_names(el):
    out = []
    try:
        for p in el.Parameters:
            try:
                nm = p.Definition.Name
                if nm:
                    out.append(_s(nm))
            except Exception:
                pass
    except Exception:
        pass
    return out


def apply_to_sheet(sh, values):
    """يرجع (اتكتب, مش لاقي) لكل حقل."""
    done, missing = [], []
    tbs = titleblock_instances(sh)
    if not tbs:
        return done, [(k, u"مفيش تايتل بلوك") for k in values.keys()]
    for key, val in values.items():
        names = TB_FIELDS.get(key) or [key]
        hit = False
        for tb in tbs:
            if set_txt(tb, names, val):
                hit = True
        if hit:
            done.append(key)
        else:
            missing.append((key, u", ".join(names[:2])))
    return done, missing


def main():
    LOG.append(u"سكريبت 25 — تعبئة التايتل بلوك من بيانات المشروع")
    LOG.append(u"=" * 60)

    proj = dict(CONFIG.get("project") or {})
    if proj and CONFIG.get("apply_to_project_info", True):
        set_project_fields(proj)
    elif not proj:
        info(u"CONFIG[\"project\"] فاضي - بيانات المشروع مش هتتغير.")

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
        err(u"مفيش شيتات في المشروع.")
        return u"\n".join(LOG)

    base = dict(CONFIG.get("sheet_fields") or {})
    per_sheet = CONFIG.get("per_sheet") or {}

    rows = []
    missing_all = {}
    shown = False
    _tr = Transaction(doc, u"STRUCTRA")
    _tr.Start()
    try:
        for sh in sheets:
            values = dict(base)
            extra = per_sheet.get(sh.SheetNumber)
            if extra:
                values.update(extra)
            # قيم ثابتة من الشيت نفسه
            values.setdefault("sheet_no", sh.SheetNumber)
            values.setdefault("work_desc", sh.SheetName)
            try:
                w, h = sheet_size_mm(sh)
                values.setdefault("sheet_size", u"A1" if w > 700 else u"A3")
            except Exception:
                pass
            done, missing = apply_to_sheet(sh, values)
            rows.append([_s(sh.SheetNumber), str(len(done)), str(len(missing)),
                         u", ".join([m[0] for m in missing])])
            for m in missing:
                missing_all[m[0]] = m[1]
            if CONFIG.get("show_titleblock_params") and not shown:
                tbs = titleblock_instances(sh)
                if tbs:
                    info(u"بارامترات التايتل بلوك المتاحة على الشيت {}: {}".format(
                        sh.SheetNumber, u" | ".join(param_names(tbs[0])[:40])))
                    shown = True
        _tr.Commit()
    except Exception:
        if _tr.HasStarted():
            _tr.RollBack()
        raise

    LOG.append(u"")
    LOG.append(table(rows[:60], [u"الشيت", u"اتكتب", u"ناقص", u"الحقول الناقصة"]))
    if len(rows) > 60:
        info(u"... و{} شيت كمان".format(len(rows) - 60))
    LOG.append(u"")
    ok(u"شيتات اتظبطت: {}".format(len(rows)))
    if missing_all:
        LOG.append(u"")
        warn(u"حقول مش لاقية بارامتر في التايتل بلوك ({}):".format(len(missing_all)))
        for k, v in sorted(missing_all.items()):
            LOG.append(u"   - {} (بندوّر على: {})".format(k, v))
        info(u"لو التايتل بلوك بتاعك بأسماء تانية: افتح العائلة في Family Editor، "
             u"أو ضيف الاسم في TB_FIELDS في أول السكريبت.")
    else:
        ok(u"كل الحقول اتكتبت.")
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
