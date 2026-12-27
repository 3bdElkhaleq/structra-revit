# -*- coding: utf-8 -*-
"""سجل التشغيل: ملف لكل جلسة، فيه الزرار والخطوات والاستثناء كامل، ومسار السجل في التقرير."""
import os
import shutil
import sys
import tempfile

import harness as H
import model

TMP = tempfile.mkdtemp(prefix="structra_log_")
os.environ["STRUCTRA_LOG_DIR"] = TMP

from structra import sessionlog, buttons, specs, bridge, selfcheck, params

doc = model.build()
params.ensure(doc)


class _U(object):
    def __init__(self, d, els):
        self.Selection = H.Sel(els)
        self.ActiveView = None
        self.Document = d


els = [e for e in doc._elements if getattr(e, "_bic", None) is not None]
bridge.doc_uidoc = lambda: (doc, _U(doc, els))

#  ١) زرار ناجح: بيتكتب في السجل ومساره بيظهر في التقرير
txt = buttons.run("bbs_schedule", specs.ALL.get("bbs_schedule"), u"جداول", show_report=False)
p = sessionlog.path()
H.check(u"اتعمل ملف سجل", os.path.exists(p), p)
body = open(p, encoding="utf-8").read()
H.check(u"السجل فيه اسم الزرار", u"bbs_schedule" in body)
H.check(u"السجل فيه خطوات", u"قيم الفورم" in body and u"فحص قبل التنفيذ" in body)
H.check(u"السجل فيه وقت", u"20" in body and u":" in body)
H.check(u"السجل فيه اختيار العناصر", u"selected" in body or u"ids" in body)
H.check(u"التقرير بيوري مسار السجل", isinstance(txt, str) and u"سجل التشغيل:" in txt and p in txt,
        [l for l in (txt or u"").splitlines() if u"سجل التشغيل" in l][:1])

#  ٢) زرار بيوقع: استثناء كامل + traceback + العناصر
import structra.elements.columns as _cols
_orig = _cols.run


def _boom(*a, **k):
    raise RuntimeError("عطل متعمد للسجل")


_cols.run = _boom
_orig_ask = buttons.ui.ask
buttons.ui.ask = lambda title, fields, note=u"": (
    {"fcu_n_mm2": "30", "cover_override_mm": "4", "bars_x": u"5 فاي 16",
     "bars_y": u"4 فاي 16", "tie_dia": "8", "tie_space": "15", "add_hooks": False}, [])
txt2 = buttons.run("columns", specs.ALL.get("columns"), u"أعمدة", show_report=False)
buttons.ui.ask = _orig_ask
_cols.run = _orig
body2 = open(p, encoding="utf-8").read()
H.check(u"الاستثناء مكتوب باسمه", u"RuntimeError: عطل متعمد للسجل" in body2)
H.check(u"الـtraceback مكتوب", u"Traceback" in body2)
H.check(u"المرحلة اللي وقع عندها مكتوبة", u"تنفيذ المحرك" in body2)

#  ٣) «تقرير كامل»: بيشغّل الفحص، بيكتب تفاصيل الفشل، وبيفتح المجلد
opened = {"n": 0}
_orig_open = sessionlog.open_folder
sessionlog.open_folder = lambda: (opened.__setitem__("n", opened["n"] + 1), True)[1]
full = selfcheck.full_report(show_report=False)
sessionlog.open_folder = _orig_open
H.check(u"تقرير كامل رجع تقرير", isinstance(full, str) and u"فحص شامل" in full, (full or u"")[:80])
H.check(u"تقرير كامل فتح مجلد السجل", opened["n"] == 1, opened)
body3 = open(p, encoding="utf-8").read()
H.check(u"السجل فيه تفاصيل الأدوات الفاشلة", u"أسباب" in body3 or u"تفاصيل" in body3)
H.check(u"تقرير كامل بيوري المسار", u"سجل التشغيل:" in (full or u""))

#  ٤) ملف واحد لكل جلسة (مش ملف لكل زرار)
files = [f for f in os.listdir(TMP) if f.endswith(".log")]
H.check(u"ملف سجل واحد للجلسة", len(files) == 1, u"%s" % (files,))

shutil.rmtree(TMP, ignore_errors=True)
sys.exit(H.summary())
