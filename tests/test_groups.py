# -*- coding: utf-8 -*-
"""المجموعات: نافذة واحدة لكل مجموعة، وكل صف بينفّذ نفس المحرك بتاعه."""
import io
import os
import re
import sys

import harness as H
from structra import groups, specs, buttons

SCRIPT_ENGINES = ("excel_import_btn", "setup_params")

missing_specs, missing_engine, bad_titles = [], [], []
for key in groups.BY_KEY:
    for e in groups.entries(key):
        ar, en, engine, spec_key, icon, note, preset = e
        if engine not in SCRIPT_ENGINES and spec_key not in specs.ALL:
            missing_specs.append((ar, spec_key))
        if engine not in SCRIPT_ENGINES:
            p = os.path.join(H.EXT, "lib", "structra", "elements", engine + ".py")
            if not os.path.exists(p):
                missing_engine.append((ar, engine))
        if not ar or not en:
            bad_titles.append(ar)
        if re.search(r"[A-Za-z]", ar or u""):
            bad_titles.append(u"عربي فيه لاتيني: %s" % ar)

H.check(u"كل مجموعات الأدوات موجودة", len(groups.BY_KEY) == 5, sorted(groups.BY_KEY))
H.check(u"كل صف ليه حقول فورم موجودة", not missing_specs, u"%s" % (missing_specs[:4],))
H.check(u"كل صف ليه محرك موجود", not missing_engine, u"%s" % (missing_engine[:4],))
H.check(u"كل صف عنده اسم عربي وإنجليزي منفصلين", not bad_titles, u"%s" % (bad_titles[:4],))

# الريبون: كل عنوان عربي بس (مفيش لاتيني على وش الزرار)
latin = []
tab = os.path.join(H.EXT, "STRUCTRA.tab")
for root, dirs, files in os.walk(tab):
    if "bundle.yaml" in files and root.endswith((".pushbutton", ".pulldown")):
        s = io.open(os.path.join(root, "bundle.yaml"), encoding="utf-8").read()
        m = re.search(r'title:\s*"([^"]*)"', s)
        t = m.group(1) if m else u""
        if re.search(r"[A-Za-z]", t):
            latin.append((os.path.basename(root), t))
H.check(u"عناوين الأزرار على الريبون عربي بس", not latin, u"%s" % (latin[:4],))

# مفيش pulldown في الريبون خلاص
pulls = [d for d in os.listdir(tab) for x in [os.path.join(tab, d)] if d.endswith(".panel")
         for d2 in os.listdir(x) if d2.endswith(".pulldown")]
H.check(u"مفيش pulldown على الريبون", not pulls, u"%s" % (pulls[:4],))

# الأقسام بتغطي كل صف مرة واحدة بالظبط
bad_sec = []
for key in groups.BY_KEY:
    n = len(groups.entries(key))
    secs = groups.sections(key, n)
    covered = []
    for _t, i0, i1 in secs:
        covered.extend(range(i0, i1))
    if sorted(covered) != list(range(n)):
        bad_sec.append((key, secs, n))
H.check(u"أقسام النافذة بتغطي كل صف مرة واحدة", not bad_sec, u"%s" % (bad_sec[:2],))

# كل صف: اسم عربي وتحته الإنجليزي (نصين منفصلين مش سطر واحد)
mixed = [e[0] for k in groups.BY_KEY for e in groups.entries(k)
         if e[1] and e[1] in e[0]]
H.check(u"الاسم الإنجليزي مش مدموج في العربي", not mixed, u"%s" % (mixed[:3],))

# النافذة: من غير واجهة بترجع None من غير ما تقع
from structra import picker
H.check(u"النافذة بترجع None بهدوء لو مفيش واجهة",
        picker.choose(u"ت", "T", groups.entries("rebar")) is None)

# كل صف بينفّذ المحرك الصح
calls = []
orig = buttons.run
buttons.run = lambda engine, fields, title, **kw: calls.append((engine, title)) or u"ok"
try:
    groups.run_entry(groups.entries("grids")[0])
    mieda = [e for e in groups.entries("rebar") if e[2] == "mieda"][0]
    groups.run_entry(mieda)
finally:
    buttons.run = orig
H.check(u"الصف بينفّذ نفس المحرك",
        calls and calls[0][0] == "levels_grids" and calls[1][0] == "mieda", calls)
sys.exit(H.summary())
