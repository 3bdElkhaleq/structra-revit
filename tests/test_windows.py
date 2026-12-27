# -*- coding: utf-8 -*-
"""نوافذ المجموعات: صف لكل أداة، أيقونة موجودة، اسم عربي وتحته الإنجليزي."""
import os
import sys

import harness as H
from structra import groups, picker, specs

H.check(u"فيه مجموعات معرّفة", len(groups.GROUPS) >= 4, len(groups.GROUPS))
bad_icon, bad_en, bad_ar = [], [], []
for key, g in groups.BY_KEY.items():
    for entry in g[3]:
        ar, en, engine, spec_key, icon, note, preset = entry
        if not (ar or u"").strip():
            bad_ar.append(key)
        if not (en or u"").strip():
            bad_en.append(u"%s/%s" % (key, engine))
        p = groups.icon_path(icon)
        if not p or not os.path.exists(p):
            bad_icon.append(u"%s/%s" % (key, icon))
H.check(u"كل أداة ليها اسم عربي", not bad_ar, bad_ar[:4])
H.check(u"كل أداة ليها اسم إنجليزي (سطر تحت العربي)", not bad_en, bad_en[:4])
H.check(u"كل أداة ليها أيقونة موجودة", not bad_icon, bad_icon[:4])

#  الأيقونات 32×32 زي الشريط
from PIL import Image
sizes = set()
for f in os.listdir(os.path.join(H.EXT, "lib", "structra", "icons")):
    if f.endswith(".png"):
        try:
            sizes.add(Image.open(os.path.join(H.EXT, "lib", "structra", "icons", f)).size)
        except Exception:
            pass
H.check(u"كل الأيقونات 32×32", sizes == {(32, 32)}, sizes)

#  النافذة بتفتح: اختيار بيرجع الصف الصح (بنحاكي الاختيار)
items = groups.entries(u"rebar")
H.check(u"مجموعة التسليح فيها أدوات", len(items) >= 5, len(items))
chosen = {"v": None}
_orig = picker._wpf
picker._wpf = lambda t_ar, t_en, its, secs: its[1]
try:
    got = picker.choose(u"تسليح", u"Rebar", items, groups.sections(u"rebar", len(items)))
finally:
    picker._wpf = _orig
H.check(u"النافذة بترجع الأداة المختارة", got is items[1], got)

#  كل صف في كل مجموعة بيوصل لمحرك أو أداة معروفة
bad = []
for key, g in groups.BY_KEY.items():
    for e in g[3]:
        eng = e[2]
        if eng in ("excel_import_btn", "setup_params"):
            continue
        if not os.path.exists(os.path.join(H.EXT, "lib", "structra", "elements", eng + ".py")):
            bad.append(u"%s/%s" % (key, eng))
H.check(u"كل صف بيوصل لمحرك موجود", not bad, bad[:4])

sys.exit(H.summary())
