# -*- coding: utf-8 -*-
"""كل زرار لازم يحمّل مكتبة الإضافة بنفسه، من مكانه، وبعدّي أي حالة تحميل قديمة."""
import io
import os
import re
import subprocess
import sys

import harness as H

HERE = os.path.dirname(os.path.abspath(__file__))
EXT = H.EXT
TAB = os.path.join(EXT, "STRUCTRA.tab")
MARK = u"bootstrap: مكتبة الإضافة"

scripts = []
for root, dirs, files in os.walk(TAB):
    if root.endswith(".pushbutton") and "script.py" in files:
        scripts.append(os.path.join(root, "script.py"))

H.check(u"لقيت كل سكريبتات الأزرار", len(scripts) >= 29, u"عدد=%d" % len(scripts))

no_boot = [p for p in scripts if MARK not in io.open(p, encoding="utf-8").read()]
H.check(u"كل سكريبت فيه bootstrap المكتبة", not no_boot,
        u"، ".join(os.path.basename(os.path.dirname(p)) for p in no_boot[:5]))

bad_order = []
for p in scripts:
    s = io.open(p, encoding="utf-8").read()
    i = s.find("from structra import")
    if i < 0 or s.find(MARK) > i:
        bad_order.append(p)
H.check(u"الـbootstrap بييجي قبل أي import للمكتبة", not bad_order,
        u"، ".join(os.path.basename(os.path.dirname(p)) for p in bad_order[:5]))

# كل محرك مذكور في أي سكريبت لازم يتحمّل فعلاً
engines = set()
for p in scripts:
    m = re.search(r'buttons\.run\(u"([a-z_]+)"', io.open(p, encoding="utf-8").read())
    if m:
        engines.add(m.group(1))
missing = []
for e in sorted(engines):
    try:
        __import__("structra.elements." + e, fromlist=[str(e)])
    except Exception as ex:
        missing.append(u"%s (%s)" % (e, ex))
H.check(u"كل المحركات اللي الأزرار بتناديها بتتحمّل (%d محرك)" % (len(engines),), not missing,
        u"، ".join(missing[:4]))

# باكدج حقيقي: structra.elements لازم يكون فيه __init__.py
H.check(u"structra.elements باكدج حقيقي (__init__.py)",
        os.path.exists(os.path.join(EXT, "lib", "structra", "elements", "__init__.py")))

# تشغيل حقيقي: سكريبت من مكان تاني خالص (cwd = /tmp) من غير أي sys.path مساعدة
def run_script(rel):
    env = dict(os.environ)
    env["PYTHONPATH"] = os.path.join(HERE, "mock")
    r = subprocess.run([sys.executable, os.path.join(TAB, rel)], cwd="/tmp",
                       capture_output=True, text=True, env=env, timeout=90)
    return r

CASES = [
    u"05-مستندات.panel/01-IR.pushbutton/script.py",
    u"03-شوب.panel/05-Rebar.pushbutton/script.py",
    u"02-حصر.panel/01-Areas.pushbutton/script.py",
    u"03-شوب.panel/06-ShopDrawing.pushbutton/script.py",
]
for rel in CASES:
    r = run_script(rel)
    name = os.path.basename(os.path.dirname(rel))
    ok = (r.returncode == 0) and ("ImportError" not in (r.stderr or "")) \
        and ("ModuleNotFoundError" not in (r.stderr or ""))
    H.check(u"تشغيل %s من /tmp من غير مساعدة" % (name,), ok,
            (r.stderr or r.stdout)[-300:])

# حارس النسخة القديمة: لو structra اتحمّل من مسار تاني، الـbootstrap يشيله
code = u'''
import sys, types
fake = types.ModuleType("structra")
fake.__file__ = "/old/place/structra/__init__.py"
sys.modules["structra"] = fake
sys.modules["structra.old"] = types.ModuleType("structra.old")
src = open(r"%s", encoding="utf-8").read()
head = src.split("buttons.run")[0]
g = {"__file__": r"%s", "__name__": "x"}
exec(compile(head, "script.py", "exec"), g)
print("LIB_OK", "structra" in sys.modules and sys.modules["structra"].__file__.startswith(g["_lib"]))
print("OLD_GONE", "structra.old" not in sys.modules)
''' % (os.path.join(TAB, CASES[0]), os.path.join(TAB, CASES[0]))
env = dict(os.environ)
env["PYTHONPATH"] = os.path.join(HERE, "mock")
r = subprocess.run([sys.executable, "-c", code], cwd="/tmp", capture_output=True, text=True,
                   env=env, timeout=90)
H.check(u"bootstrap بيستبدل نسخة structra القديمة", "LIB_OK True" in r.stdout and "OLD_GONE True" in r.stdout,
        (r.stdout + r.stderr)[-300:])
sys.exit(H.summary())
