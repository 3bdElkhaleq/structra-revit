from structra.revit_compat import element_id_int
# -*- coding: utf-8 -*-
# ============================================================================
#  جدول التسليح BBS
#  محرك STRUCTRA — اتولد من 24_bbs_schedule.py (نفس المنطق، من غير هيدر دينامو).
#  بينادي عليه من زرار الإضافة: run(doc, uidoc, overrides)
# ============================================================================


import Autodesk.Revit.DB
import Autodesk.Revit.DB.Architecture
from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List
from structra.elements import _common
from structra.elements._common import (F, _s, err, info, ok, sheet_by_number, warn)

# globals بتتظبط من run()
doc = None
uidoc = None
LOG = []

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
        (u"Mark", 18.0),
        (u"Bar Type", 24.0),
        (u"Shape", 22.0),
        (u"Bar Diameter", 16.0),
        (u"Quantity", 14.0),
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
    _tr = Transaction(doc, u"STRUCTRA")
    _tr.Start()
    try:
        from structra import naming as _nm
        sched, created = _nm.ensure_schedule(doc, name, cat_id)
        if sched is None:
            err(u"فشل إنشاء الجدول «{}» — راجع فئة الحديد في المشروع.".format(name))
            try:
                _tr.RollBack()
            except Exception:
                pass
            return u"\n".join(LOG)
        if created:
            ok(u"جدول جديد: «{}»".format(name))
        else:
            info(u"الجدول «{}» موجود — هيتحدّث في نفس المكان (مفيش تكرار).".format(name))
            _nm.clear_schedule(sched)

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
                        if element_id_int(e.ScheduleId) == element_id_int(sched.Id):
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
        _tr.Commit()
    except Exception:
        if _tr.HasStarted():
            _tr.RollBack()
        raise

    LOG.append(u"")
    ok(u"الجدول: {}   |   {}".format(name, u"اتعمل جديد" if created else u"اتحدّث"))
    info(u"الجدول ده Schedule حقيقي جوه ريفيت: بيتحدث لوحده مع أي حديد جديد، "
         u"وبيتصدّر لإكسل من File > Export > Reports > Schedule.")
    info(u"أعمدة A1/A2/D/C1/C2/S1/S2 اللي في معيار اللوحة مش حقول جاهزة في ريفيت - "
         u"الجدول ده بيعرض Mark / Bar Type / Shape / Diameter / Quantity / Length / Total / Host، "
         u"والتقسيم لشكل A1/A2 بيتعمل بالتجميع على Mark أو ببارامتر مخصص لو عايزه.")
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
    # الحصر: خرسانة + شدة + حديد لكل العناصر الإنشائية (تقرير قابل للمراجعة)
    try:
        from structra import takeoff as _tk
        _txt = (_txt or u"") + u"\n\n" + _tk.report(doc)
    except Exception as _ex:
        _txt = (_txt or u"") + u"\n\n[تحذير] الحصر مش اشتغل: %s: %s" % (type(_ex).__name__, _ex)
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
