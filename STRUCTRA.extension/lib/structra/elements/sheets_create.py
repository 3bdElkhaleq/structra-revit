# -*- coding: utf-8 -*-
# ============================================================================
#  إنشاء الشيتات
#  محرك STRUCTRA — اتولد من 21_sheets_create.py (نفس المنطق، من غير هيدر دينامو).
#  بينادي عليه من زرار الإضافة: run(doc, uidoc, overrides)
# ============================================================================


import Autodesk.Revit.DB
import Autodesk.Revit.DB.Architecture
from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List
from structra.elements import _common
from structra.elements._common import (TB_FIELDS, _s, err, fmt, info, ok, set_txt, sheet_by_number, sheet_size_mm, table, titleblock_instances, titleblock_symbol, warn)

# globals بتتظبط من run()
doc = None
uidoc = None
LOG = []

CONFIG = {
    # ---- التايتل بلوك: بندوّر على اسم فيه "A1" الأول (معيار المشروع: ورق A1)
    "title_block_pref": [u"A1", u"Title Block A1", u"A1 metric", u"مترية"],

    # ---- قايمة الشيتات المطلوبة (من معيار الشوب دروينج)
    "sheets": [
        # {"number": u"SD-01", "name": u"HZ BEAMS SHD", "desc": u"شدات كمرات أفقية"},
        # {"number": u"SD-02", "name": u"VL BEAMS SHD", "desc": u"شدات كمرات رأسية"},
        # {"number": u"SD-03", "name": u"01 LOWER MESH ( X- DIR ) REINFORCEMENT",
        #  "desc": u"شبكة سفلية اتجاه X"},
    ],

    # ---- لو القايمة فاضية: شيت لكل عرض محدد في ريفيت
    "auto_from_views": True,
    "prefix": u"SD-",
    "start_no": 1,

    # ---- المراجعة الابتدائية
    "revision": u"0",

    # ---- بيانات تتكتب على كل شيت جديد (بتتكتب لو البارامتر موجود في التايتل بلوك)
    "fields": {
        "revision": u"0",
        "scale": u"1:100",
        "sheet_size": u"A1",
    },
}


# ============================================================================
#  2) الشغل
# ============================================================================
def create_sheet(sym, number, name, fields):
    """شيت برقم: لو الرقم موجود بيتحدّث في مكانه، وميتعملش نسخة تانية."""
    from structra import naming as _nm
    sh, created = _nm.ensure_sheet(doc, number, sym, name, fields)
    if created:
        ok(u"شيت جديد: {}".format(number))
    else:
        info(u"الشيت {} موجود — هيتحدّث (مفيش تكرار).".format(number))
    # حقول التايتل بلوك
    tbs = titleblock_instances(sh)
    if not tbs:
        warn(u"الشيت {} من غير تايتل بلوك (مفيش instance).".format(number))
    for tb in tbs:
        for key, val in (fields or {}).items():
            names = TB_FIELDS.get(key) or [key]
            if not set_txt(tb, names, val):
                pass
    return sh


def main():
    LOG.append(u"سكريبت 21 — إنشاء شيتات بمقاس وتايتل بلوك")
    LOG.append(u"=" * 60)

    sym = titleblock_symbol(CONFIG.get("title_block_pref"))
    if sym is None:
        err(u"مفيش Title Block محمّل في المشروع.")
        err(u"الحل: Load Family > Titleblocks > A1 metric.rfa، وبعدها شغّل السكريبت تاني.")
        return u"\n".join(LOG)
    info(u"التايتل بلوك المستخدم: {} / {}".format(sym.Family.Name, sym.Name))

    fields = dict(CONFIG.get("fields") or {})

    # قايمة الشيتات
    todo = []
    for item in (CONFIG.get("sheets") or []):
        todo.append((_s(item.get("number") or u"").strip(),
                     _s(item.get("name") or u"").strip(),
                     _s(item.get("desc") or u"").strip()))

    # من العروض المحددة
    if not todo and CONFIG.get("auto_from_views"):
        try:
            sel = uidoc.Selection.GetElementIds()
        except Exception:
            sel = []
        views = []
        for eid in sel:
            e = doc.GetElement(eid)
            if e is not None and e.__class__.__name__.find("View") == 0:
                views.append(e)
        if not views:
            warn(u"مفيش عروض محددة، ومفيش قايمة شيتات في CONFIG.")
        no = int(CONFIG.get("start_no") or 1)
        for v in views:
            todo.append((u"{}{:02d}".format(CONFIG.get("prefix") or u"SD-", no),
                         _s(v.Name), _s(v.Name)))
            no += 1

    if not todo:
        info(u"مفيش شيتات مطلوبة. املأ CONFIG[\"sheets\"] أو اختار عروض وشغّل تاني.")
        return u"\n".join(LOG)

    rows = []
    made = skipped = 0
    _tr = Transaction(doc, u"STRUCTRA")
    _tr.Start()
    try:
        for number, name, desc in todo:
            if not number:
                err(u"سطر في CONFIG من غير رقم شيت - اتجاهل.")
                continue
            exist = sheet_by_number(number)
            if exist is not None:
                skipped += 1
                rows.append([number, name, u"موجود بالفعل", u"-"])
                continue
            f = dict(fields)
            if desc:
                f["work_desc"] = desc
            f["section"] = desc or name
            f["sheet_no"] = number
            try:
                sh = create_sheet(sym, number, name, f)
                w, h = sheet_size_mm(sh)
                made += 1
                rows.append([number, name, u"اتعمل", u"{}×{}".format(fmt(w), fmt(h))])
            except Exception as ex:
                err(u"فشل إنشاء الشيت {}: {}".format(number, _s(ex)))
                rows.append([number, name, u"فشل", u"-"])
        _tr.Commit()
    except Exception:
        if _tr.HasStarted():
            _tr.RollBack()
        raise

    LOG.append(u"")
    LOG.append(table(rows, [u"رقم الشيت", u"الاسم", u"النتيجة", u"المقاس"]))
    LOG.append(u"")
    ok(u"شيتات اتعملت: {}   |   موجودة بالفعل: {}".format(made, skipped))
    if made:
        info(u"الحقول اللي مش لاقيها في التايتل بلوك مش هتتكتب - شوف سكريبت 25 "
             u"عشان يطلعلك قايمة بالحقول الناقصة.")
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
