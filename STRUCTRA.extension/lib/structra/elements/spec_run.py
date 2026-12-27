# -*- coding: utf-8 -*-
"""تنفيذ ملف مواصفات (JSON) في ريفيت وكتابة ملف نتيجة.

العقد: أي وكيل AI يكتب الملف، الإضافة تتحقق منه بنفس قواعد الفورم، تنفّذ،
وتكتب النتيجة: اللي اتبنى، اللي اتخطى وليه، الكميات، وصفوف BBS.
"""
from structra.logs import swallowed
from structra.units import MM_PER_FT
import os

from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Structure import *

from structra.elements import _common
from structra.elements._common import _s, err, warn, info, ok, table
from structra import spec as _spec
from structra import takeoff as _tk

doc = None
uidoc = None
LOG = []

CONFIG = {
    "spec_path": u"",
    "write_result": True,
    "dry_run": False,
}


class _Ids(list):
    @property
    def Count(self):
        return len(self)

    def get_Item(self, i):
        return self[i]


class _Sel(object):
    def __init__(self, ids):
        self._ids = ids

    def GetElementIds(self):
        return self._ids


class _UIDoc(object):
    """uidoc بديل لعنصر واحد (الاختيار = العنصر)."""

    def __init__(self, el):
        self.Selection = _Sel(_Ids([el.Id]))
        self.ActiveView = None


def _mark_of(el):
    for nm in (u"STRUCTRA_Mark", u"Mark", u"علامة", u"العلامة", u"Type Mark"):
        try:
            p = el.LookupParameter(nm)
            if p is not None and p.HasValue:
                v = p.AsString()
                if v and v.strip():
                    return v.strip()
        except Exception:
            continue
    return u""


def _find_element(eid):
    """العنصر في الموديل بالعلامة (id في الملف = Mark على العنصر)."""
    want = (u"%s" % (eid,)).strip().lower()
    try:
        for el in FilteredElementCollector(doc).WhereElementIsNotElementType().ToElements():
            try:
                if _mark_of(el).lower() == want:
                    return el
            except Exception:
                continue
    except Exception as _ex:
        swallowed(u"elements/spec_run.py:77", _ex)
    return None


def _errors_from_text(txt):
    out = []
    for line in (txt or u"").splitlines():
        s = line.strip()
        if s.startswith(u"[خطأ]"):
            out.append(s[6:].strip())
    return out


def _bbs_rows(els):
    rows = []
    for el in els:
        for rb in _tk.rebars_of(doc, el):
            try:
                mark = u""
                for nm in (u"STRUCTRA_Bar_Mark", u"Mark", u"ScheduleMark", u"Comments"):
                    p = rb.LookupParameter(nm)
                    if p is not None and p.HasValue and (p.AsString() or u"").strip():
                        mark = (p.AsString() or u"").strip()
                        break
                dia = 0.0
                p = rb.LookupParameter(u"Bar Diameter")
                if p is not None and p.HasValue:
                    dia = float(p.AsDouble()) * MM_PER_FT
                qty = 1
                p = rb.LookupParameter(u"Quantity")
                if p is not None and p.HasValue:
                    try:
                        qty = int(p.AsInteger()) or 1
                    except Exception:
                        qty = 1
                ln = 0.0
                for nm in (u"Total Length", u"Bar Length"):
                    p = rb.LookupParameter(nm)
                    if p is not None and p.HasValue:
                        ln = float(p.AsDouble()) * MM_PER_FT
                        break
                rows.append({"mark": mark or _mark_of(el), "dia_mm": round(dia, 1),
                             "count": qty, "length_mm": round(ln, 0)})
            except Exception:
                continue
    return rows


def main():
    path = (CONFIG.get("spec_path") or u"").strip()
    if not path:
        err(u"حدد مسار ملف المواصفات (JSON).")
        return u"\n".join(LOG)
    if not os.path.exists(path):
        err(u"الملف مش موجود: %s" % (path,))
        return u"\n".join(LOG)
    try:
        data = _spec.load(path)
    except Exception as ex:
        err(u"الملف مش JSON صالح: %s" % (_s(ex),))
        return u"\n".join(LOG)

    sp, errors = _spec.validate(data)
    if errors:
        err(u"المواصفة فيها %d خطأ — مفيش تنفيذ:" % (len(errors),))
        for e in errors[:40]:
            info(u"- " + e)
        if CONFIG.get("write_result", True):
            res = _spec.result(path, sp, [], [], {}, [], errors=errors)
            out = _spec.save(_spec.result_path(path), res)
            info(u"ملف النتيجة: %s" % (out,))
        return u"\n".join(LOG)

    built, skipped = [], []
    built_els = []
    tr = Transaction(doc, u"STRUCTRA spec")
    tr.Start()
    try:
        for item in sp["elements"]:
            el = _find_element(item["id"])
            if el is None:
                skipped.append({"id": item["id"], "type": item["type"],
                                "reason": u"مفيش عنصر في الموديل بعلامة «%s»" % (item["id"],)})
                continue
            try:
                from structra import rebar as _rb
                overrides = dict(item["values"])
                if item["engine"] in _rb.REBAR_ENGINES:
                    _lines, _errs, _adv = _rb.apply(doc, [el], item["engine"],
                                                    item["values"])
                    if _errs:
                        skipped.append({"id": item["id"], "type": item["type"],
                                        "reason": u"؛ ".join(_errs[:3])})
                        continue
                    overrides.update(_adv or {})
                mod = __import__("structra.elements." + item["engine"],
                                 fromlist=[str(item["engine"])])
                txt = mod.run(doc, _UIDoc(el), overrides, None)
            except Exception as ex:
                skipped.append({"id": item["id"], "type": item["type"],
                                "reason": u"%s: %s" % (type(ex).__name__, ex)})
                continue
            errs = _errors_from_text(txt)
            if errs:
                skipped.append({"id": item["id"], "type": item["type"],
                                "reason": u"؛ ".join(errs[:3])})
            else:
                built.append({"id": item["id"], "type": item["type"],
                              "engine": item["engine"], "status": "built",
                              "level": item.get("level") or u""})
                built_els.append(el)
        tr.Commit()
    except Exception as ex:
        try:
            tr.RollBack()
        except Exception as _ex:
            swallowed(u"elements/spec_run.py:193", _ex)
        err(u"التنفيذ اتوقف: %s" % (_s(ex),))
        return u"\n".join(LOG)

    quantities = {}
    for el in built_els:
        try:
            row = _tk.element_row(doc, el)
            for k in ("vol", "shut", "kg"):
                if row.get(k):
                    quantities[k] = quantities.get(k, 0.0) + row[k]
        except Exception:
            continue
    bbs = _bbs_rows(built_els)

    ok(u"اتبنى: %d · اتخطى: %d" % (len(built), len(skipped)))
    if quantities:
        info(u"الكميات: خرسانة %.2f م³ · شدة %.2f م² · حديد %.1f كجم"
             % (quantities.get("vol", 0.0), quantities.get("shut", 0.0),
                quantities.get("kg", 0.0)))
    for s in skipped[:15]:
        info(u"- %s: %s" % (s["id"], s["reason"]))

    if CONFIG.get("write_result", True):
        res = _spec.result(path, sp, built, skipped, quantities, bbs)
        out = _spec.save(_spec.result_path(path), res)
        ok(u"ملف النتيجة: %s" % (out,))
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
