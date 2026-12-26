# -*- coding: utf-8 -*-
"""STRUCTRA — تعريف البارامترات المشتركة وربطها بالفئات (مرة واحدة على المشروع)."""
from structra import bridge, params, report, ui

try:
    doc, uidoc = bridge.doc_uidoc()
except Exception as ex:
    report.warn(u"%s" % (ex,))
else:
    vals, errs = ui.ask(u"بارامترات STRUCTRA", [
        {"key": "shared_file", "label": u"مسار Shared Parameter File (اختياري)", "kind": "text",
         "default": u"", "hint": u"فاضي = الملف المتعرّف في ريفيت"},
    ], note=u"هيتعمل تعريف لكل بارامتر وربط بفئات: قواعد/أعمدة/كمرات/بلاطات/حيطان/سلالم.")
    if vals is not None:
        log, okk = params.setup(doc, vals.get("shared_file") or u"")
        report.show(u"\n".join(log), u"STRUCTRA — بارامترات")
