# -*- coding: utf-8 -*-
"""فاحص واجهة ريفيت: بيتأكد إنه بيمسك الأخطاء فعلًا، وإن كودنا نضيف."""
import os
import subprocess
import sys
import tempfile

import harness as H

HERE = os.path.dirname(os.path.abspath(__file__))
APICHECK = os.path.join(os.path.dirname(HERE), "apicheck")
CHECK = os.path.join(APICHECK, "check_api.py")

H.check(u"فاحص الـAPI موجود", os.path.exists(CHECK), CHECK)
H.check(u"سطح الـAPI موجود (من DLL حقيقي)",
        os.path.exists(os.path.join(APICHECK, "surface.json.gz")) or
        os.path.exists(os.path.join(APICHECK, "surface.json")))

#  ١) الفاحص بيمسك الأنواع الأربعة اللي وقعت قبل كده
bad = u'''# -*- coding: utf-8 -*-
from Autodesk.Revit.DB import *
from System.Windows import Window
from System.Windows.Controls import Border


def f(doc):
    c = BuiltInCategory.OST_NotARealCategory          # قيمة enum مش موجودة
    w = Window()
    w.NotARealProperty = 1                            # عضو مش موجود
    b = Border()
    b.Text = u"x"                                     # عضو WinForms مش في WPF
    ViewSchedule.CreateSchedule(doc)                  # عدد معاملات غلط
    return c, w, b
'''
tmp = tempfile.mkdtemp()
p = os.path.join(tmp, "bad.py")
open(p, "w", encoding="utf-8").write(bad)
env = dict(os.environ)
env["STRUCTRA_LIB"] = tmp
r = subprocess.run([sys.executable, CHECK], capture_output=True, env=env, cwd=APICHECK)
out = (r.stdout or b"").decode("utf-8", "replace")
H.check(u"الفاحص بيمسك enum مش موجود", u"OST_NotARealCategory" in out, out[:200])
H.check(u"الفاحص بيمسك عضو مش موجود", u"NotARealProperty" in out, out[:200])
H.check(u"الفاحص بيمسك عضو WinForms في WPF", u"Text" in out and (u"WinForms" in out or u"مش موجود" in out), out[:200])
H.check(u"الفاحص بيمسك عدد معاملات غلط", u"عدد المعاملات" in out, out[:200])
H.check(u"الفاحص بيرجع كود فشل عند وجود مشاكل", r.returncode != 0, r.returncode)

#  ٢) كودنا الحقيقي: صفر مشاكل
r2 = subprocess.run([sys.executable, CHECK], capture_output=True, cwd=APICHECK)
out2 = (r2.stdout or b"").decode("utf-8", "replace")
import re
n = 0
m = re.search(u"اتفحصوا:\\s*(\\d+)", out2)
if m:
    n = int(m.group(1))
H.check(u"كود الإضافة نضيف على واجهة 2023", r2.returncode == 0, out2[:400])
H.check(u"الفاحص بيفحص أكتر من 1000 استدعاء", n > 1000, n)

sys.exit(H.summary())
