# -*- coding: utf-8 -*-
"""بوابة اللينت لازم تفشل لو سطح ريفيت 2023 ناقص أو مكسور أو فاضي.

قبل كده الملف الناقص كان بيرجع مجموعة فاضية والبوابة بتعدّي من غير ما حد يعرف.
الاختبار بيشغّل apicheck/lint.py كـprocess: على الشجرة الحقيقية، وعلى نسخ مؤقتة
(في مجلد temp، من غير ما يلمس ملفات المشروع).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

import harness as H

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINT = os.path.join(ROOT, "apicheck", "lint.py")
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")


def make_copy(surface_text=None):
    """نسخة مؤقتة من الشجرة اللي اللينت بيقراها: lint + الإضافة + موديل الاختبار.
    surface_text=None يعني مفيش surface.json خالص."""
    tmp = tempfile.mkdtemp(prefix="lint_surface_")
    os.makedirs(os.path.join(tmp, "apicheck"))
    shutil.copy(LINT, os.path.join(tmp, "apicheck", "lint.py"))
    ign = shutil.ignore_patterns("__pycache__")
    shutil.copytree(os.path.join(ROOT, "STRUCTRA.extension"),
                    os.path.join(tmp, "STRUCTRA.extension"), ignore=ign)
    shutil.copytree(os.path.join(ROOT, "tests", "mock"), os.path.join(tmp, "tests", "mock"), ignore=ign)
    if surface_text is not None:
        with open(os.path.join(tmp, "apicheck", "surface.json"), "w") as f:
            f.write(surface_text)
    return tmp


def run_json(lint_path):
    r = subprocess.run([sys.executable, lint_path, "--json"], capture_output=True,
                       text=True, env=ENV)
    try:
        rep = json.loads(r.stdout)
    except Exception:
        rep = {}
    return r.returncode, rep


def surface_problems(rep):
    return [p for p in rep.get("problems", []) if p.get("file", "").endswith("surface.json")]


#  ١) الشجرة الحقيقية: الملف موجود وسليم، ومفيش خطأ قاتل متعلق بالسطح.
#  (البيلد بيشغّل اللينت كله، وهو بيحتاج pyflakes؛ الاختبار ده ماينفعش يعتمد عليه.)
rc, rep = run_json(LINT)
H.check(u"الشجرة الحقيقية: مفيش خطأ قاتل متعلق بالسطح", surface_problems(rep) == [],
        surface_problems(rep))
H.check(u"الشجرة الحقيقية: أسماء السطح اتقرت (مش فاضية)", rep.get("surface_names", 0) > 1000,
        rep.get("surface_names"))

#  ٢) الملف ناقص: لازم تفشل برسالة واضحة، مش تعدّي بصمت
tmp = make_copy(surface_text=None)
try:
    rc, rep = run_json(os.path.join(tmp, "apicheck", "lint.py"))
    sp = surface_problems(rep)
    H.check(u"الملف الناقص: البوابة بتفشل (كود خروج 1)", rc == 1, rc)
    H.check(u"الملف الناقص: الخطأ القاتل بيقول إنه مش موجود",
            len(sp) == 1 and sp[0]["kind"] == "fatal" and u"مش موجود" in sp[0]["message"],
            sp)
    r = subprocess.run([sys.executable, os.path.join(tmp, "apicheck", "lint.py")],
                       capture_output=True, text=True, env=ENV)
    H.check(u"الملف الناقص: التقرير العادي بيطبع السطر القاتل",
            r.returncode == 1 and u"[قاتل] apicheck/surface.json" in r.stdout, r.stdout[:300])
finally:
    shutil.rmtree(tmp, ignore_errors=True)

#  ٣) الملف موجود بس مكسور أو فاضي أو شكله غلط
cases = [
    (u"مكسور", u"{ not json", u"مكسور"),
    (u"فاضي", u"{}", u"فاضي"),
    (u"شكله غلط", u"[]", u"شكله غلط"),
]
for label, text, expect in cases:
    tmp = make_copy(surface_text=text)
    try:
        rc, rep = run_json(os.path.join(tmp, "apicheck", "lint.py"))
        sp = surface_problems(rep)
        H.check(u"سطح %s: البوابة بتفشل" % label, rc == 1 and len(sp) == 1, (rc, sp))
        H.check(u"سطح %s: الرسالة بتقول الحالة" % label,
                bool(sp) and expect in sp[0]["message"], sp[:1])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

sys.exit(H.summary())
