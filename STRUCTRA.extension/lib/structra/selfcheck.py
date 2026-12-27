# -*- coding: utf-8 -*-
"""فحص شامل: بيشغّل كل أدوات الإضافة على الموديل المفتوح في وضع تجريبي.

مفيش أي تعديل على الموديل: كل أداة بتشتغل جوه TransactionGroup وبيترولباك في الآخر.
كل أداة معزولة — لو واحدة وقعت، الباقي بيكمل. التقرير بيقول لكل أداة:
هتشتغل / هتتخطى وليه / وقعت ليه.
"""
from structra.revit_compat import element_id_int
import os
import traceback

import Autodesk.Revit.DB as _DB

from structra import bridge, report
from structra import sessionlog

HERE = os.path.dirname(os.path.abspath(__file__))
ELEMENTS = os.path.join(HERE, "elements")

#  الفئات اللي كل أداة بتشتغل عليها (اللي مش متحدد ليها فئة بتاخد كل العناصر)
TARGETS = {
    "columns": ["OST_StructuralColumns"],
    "beams": ["OST_StructuralFraming"],
    "mieda": ["OST_StructuralFraming"],
    "cantilever": ["OST_StructuralFraming"],
    "slab_solid": ["OST_Floors"],
    "slab_flat": ["OST_Floors"],
    "slab_hollow": ["OST_Floors"],
    "raft": ["OST_Floors", "OST_StructuralFoundation"],
    "footings": ["OST_StructuralFoundation"],
    "footings_combined": ["OST_StructuralFoundation"],
    "stairs": ["OST_Stairs"],
    "wall_retaining": ["OST_Walls"],
    "openings": ["OST_Walls"],
    "openings_proj": ["OST_Walls"],
    "formwork": ["OST_Floors", "OST_Walls"],
    "finishes": ["OST_Rooms"],
    "areas_sched": ["OST_Rooms"],
    "shop_drawing": ["OST_StructuralFoundation", "OST_StructuralColumns",
                     "OST_StructuralFraming", "OST_Floors"],
}

#  أدوات مش محتاجة عناصر (شغل على الجداول والمستندات)
NO_ELEMENTS = set([
    "documents", "certificate", "contract_exec", "sub_billing", "company",
    "revisions", "bcf", "cutting_plan", "ifc_data", "time_cost", "bbs_schedule",
    "bbs_fab", "sheets_create", "sections_create", "views_layout", "titleblock_fill",
    "bar_marks", "levels_grids", "columns_model", "beams_model", "slabs_model",
    "footings_model", "stairs_model", "dwg_grids", "dwg_walls", "custom",
    "finishes_tiles", "areas",
])

LABELS = {
    "columns": u"تسليح أعمدة", "beams": u"تسليح كمرات", "mieda": u"تسليح ميدات",
    "cantilever": u"تسليح كوابيل", "slab_solid": u"تسليح بلاطة صلبة",
    "slab_flat": u"تسليح بلاطة لاكمرية", "slab_hollow": u"تسليح هولو بلوك",
    "raft": u"تسليح لِبشة", "footings": u"تسليح قواعد",
    "footings_combined": u"قواعد مشتركة", "stairs": u"تسليح سلالم",
    "wall_retaining": u"حوائط ساندة", "openings": u"فتحات", "openings_proj": u"فتحات (مشروع)",
    "formwork": u"شدة خشبية", "finishes": u"تشطيبات", "areas_sched": u"جداول مساحات",
    "shop_drawing": u"شوب دروينج", "documents": u"مستندات", "certificate": u"مستخلص",
    "contract_exec": u"تعاقدي/منفذ", "sub_billing": u"مقاول باطن", "company": u"مستوى الشركة",
    "revisions": u"مراجعات", "bcf": u"BCF", "cutting_plan": u"خطة قطع الحديد",
    "ifc_data": u"بيانات IFC", "time_cost": u"زمن وتكلفة", "bbs_schedule": u"جداول BBS",
    "bbs_fab": u"BBS تصنيع", "sheets_create": u"إنشاء شيتات",
    "sections_create": u"قطاعات", "views_layout": u"توزيع عروض",
    "titleblock_fill": u"تايتل بلوك", "bar_marks": u"أرقام الحديد",
    "levels_grids": u"مناسيب ومحاور", "columns_model": u"نمذجة أعمدة",
    "beams_model": u"نمذجة كمرات", "slabs_model": u"نمذجة بلاطات",
    "footings_model": u"نمذجة قواعد", "stairs_model": u"نمذجة سلالم",
    "dwg_grids": u"محاور من CAD", "dwg_walls": u"حوائط من CAD",
    "custom": u"سكربتاتي", "finishes_tiles": u"سيراميك", "areas": u"مساحات",
}


def _engine_names():
    out = []
    for f in sorted(os.listdir(ELEMENTS)):
        if f.endswith(".py") and not f.startswith("_"):
            out.append(f[:-3])
    return out


def _elements_for(doc, name):
    if name in NO_ELEMENTS:
        return []
    bics = TARGETS.get(name)
    if not bics:
        return []
    out = []
    seen = set()
    for b in bics:
        try:
            bic = getattr(_DB.BuiltInCategory, b)
        except Exception:
            continue
        try:
            for el in _DB.FilteredElementCollector(doc).OfCategory(bic):
                try:
                    k = element_id_int(el.Id)
                except Exception:
                    k = id(el)
                if k not in seen:
                    seen.add(k)
                    out.append(el)
        except Exception:
            continue
    return out


class _Sel(object):
    def __init__(self, ids):
        self._ids = ids

    def GetElementIds(self):
        return self._ids


class _UIDoc(object):
    """بديل uidoc للفحص: بيقدم العناصر المختارة من غير ما يكون فيه ريفيت."""

    def __init__(self, els):
        ids = []
        for e in els:
            try:
                ids.append(e.Id)
            except Exception:
                continue
        try:
            from System.Collections.Generic import List
            from Autodesk.Revit.DB import ElementId
            lst = List[ElementId]()
            for i in ids:
                lst.Add(i)
            self.Selection = _Sel(lst)
        except Exception:
            self.Selection = _Sel(ids)
        self.ActiveView = None


def _classify(text):
    """(status, errors, warnings, dones) من نص تقرير المحرك."""
    errors, warns, dones = [], [], []
    for line in (text or u"").splitlines():
        s = line.strip()
        if s.startswith(u"[خطأ]"):
            errors.append(s[6:].strip())
        elif s.startswith(u"[تحذير]"):
            warns.append(s[8:].strip())
        elif s.startswith(u"[تم]"):
            dones.append(s[5:].strip())
    def _uniq(lst):
        seen, out = set(), []
        for x in lst:
            if x not in seen:
                seen.add(x)
                out.append(x)
        return out

    errors, warns, dones = _uniq(errors), _uniq(warns), _uniq(dones)
    if errors:
        return u"هتتخطى", errors, warns, dones
    if dones:
        return u"هتشتغل", errors, warns, dones
    return u"مفيش نتيجة", errors, warns, dones


def run_one(doc, name):
    """يشغّل أداة واحدة في وضع تجريبي. بيرجع dict — مبيوميش exception."""
    res = {"engine": name, "status": u"", "errors": [], "warns": [], "dones": [],
           "text": u"", "exc": u""}
    try:
        mod = __import__("structra.elements." + name, fromlist=[str(name)])
    except Exception as ex:
        res["status"] = u"مش قادرة تتحمل"
        res["exc"] = u"%s: %s" % (type(ex).__name__, ex)
        return res
    if not hasattr(mod, "run"):
        res["status"] = u"مفيش دالة تشغيل"
        return res

    els = _elements_for(doc, name)
    tg = None
    try:
        try:
            tg = _DB.TransactionGroup(doc, u"STRUCTRA فحص")
            tg.Start()
        except Exception:
            tg = None
        try:
            txt = mod.run(doc, _UIDoc(els), {}, None)
        finally:
            if tg is not None:
                try:
                    tg.RollBack()
                except Exception:
                    pass
        res["text"] = txt or u""
        st, errs, warns, dones = _classify(txt)
        res.update(status=st, errors=errs, warns=warns, dones=dones)
    except Exception as ex:
        res["status"] = u"وقعت"
        res["exc"] = u"%s: %s" % (type(ex).__name__, ex)
        res["trace"] = traceback.format_exc()
    if not res["status"]:
        res["status"] = u"مفيش نتيجة"
    return res


def run(show_report=True):
    """الفحص الشامل — بيرجع نص التقرير."""
    try:
        doc, _uidoc = bridge.doc_uidoc()
    except Exception as ex:
        report.warn(u"%s" % (ex,))
        return None

    names = _engine_names()
    try:
        sessionlog.start(u"فحص", model=getattr(doc, "Title", u""), engines=len(names))
    except Exception:
        pass
    results = []
    for _n in names:
        _r = run_one(doc, _n)
        results.append(_r)
        try:
            sessionlog.step(u"فحص", _n, status=_r["status"],
                            errors=len(_r.get("errors") or []))
            if _r["status"] in (u"وقعت", u"مش قادرة تتحمل"):
                sessionlog.state(u"فحص", u"تفاصيل %s" % (_n,),
                                 (_r.get("trace") or _r.get("exc") or u""))
            elif _r["status"] == u"هتتخطى":
                sessionlog.state(u"فحص", u"أسباب %s" % (_n,),
                                 u"\n".join(_r.get("errors") or []))
        except Exception:
            pass

    ok_n = len([r for r in results if r["status"] == u"هتشتغل"])
    skip_n = len([r for r in results if r["status"] == u"هتتخطى"])
    bad_n = len([r for r in results if r["status"] in (u"وقعت", u"مش قادرة تتحمل")])
    none_n = len([r for r in results if r["status"] in (u"مفيش نتيجة", u"مفيش دالة تشغيل")])

    title = u"STRUCTRA — فحص شامل (وضع تجريبي، مفيش تعديل على الموديل)"
    lines = [u"# " + title, u""]
    try:
        lines.append(u"الموديل: %s" % (doc.Title,))
    except Exception:
        pass
    lines.append(u"الأدوات: %d — هتشتغل: %d · هتتخطى: %d · وقعت: %d · مفيش نتيجة: %d"
                 % (len(results), ok_n, skip_n, bad_n, none_n))
    lines.append(u"")

    #  اللي محتاج تصليح الأول
    problems = [r for r in results if r["status"] in (u"وقعت", u"مش قادرة تتحمل", u"هتتخطى")]
    if problems:
        lines.append(u"## محتاج تصليح أو بيانات (%d)" % (len(problems),))
        for r in problems:
            label = LABELS.get(r["engine"], r["engine"])
            lines.append(u"### %s — %s" % (label, r["status"]))
            if r.get("exc"):
                lines.append(u"- %s" % (r["exc"],))
            for e in r["errors"][:4]:
                lines.append(u"- %s" % (e,))
            if len(r["errors"]) > 4:
                lines.append(u"- ... و%d سبب كمان" % (len(r["errors"]) - 4,))
            lines.append(u"")

    lines.append(u"## الباقي (%d)" % (ok_n + none_n,))
    for r in results:
        if r["status"] in (u"هتشتغل", u"مفيش نتيجة", u"مفيش دالة تشغيل"):
            label = LABELS.get(r["engine"], r["engine"])
            first = (r["dones"][0] if r["dones"] else u"")
            if len(first) > 110:
                first = first[:110] + u"…"
            lines.append(u"- %s — %s%s" % (
                label, r["status"],
                (u": " + first) if first else u""))
    lines.append(u"")
    lines.append(u"مفيش أي تعديل على الموديل من الفحص: كل أداة اشتغلت جوه مجموعة "
                 u"وبعدين اترولباك.")

    txt = u"\n".join(lines)
    try:
        sessionlog.state(u"فحص", u"تقرير الفحص", txt)
        txt = txt + u"\n\nسجل التشغيل: %s" % (sessionlog.path(),)
    except Exception:
        pass
    if show_report:
        report.show(txt, u"STRUCTRA — فحص")
    return txt


def full_report(show_report=True):
    """«تقرير كامل»: فحص + كتابة تفاصيل كل أداة فاشلة في السجل + فتح مجلد السجل."""
    try:
        txt = run(show_report=False)
    except Exception as ex:
        try:
            sessionlog.exc(u"تقرير كامل", u"الفحص", ex)
        except Exception:
            pass
        report.warn(u"الفحص نفسه وقع: %s" % (ex,))
        return None
    try:
        sessionlog.step(u"تقرير كامل", u"تم الفحص، التفاصيل اتكتبت في السجل")
        p = sessionlog.path()
        txt = (txt or u"") + u"\n\nسجل التشغيل: %s" % (p,)
    except Exception:
        p = u""
    try:
        sessionlog.open_folder()
    except Exception:
        pass
    if show_report:
        report.show(txt, u"STRUCTRA — تقرير كامل")
    return txt
