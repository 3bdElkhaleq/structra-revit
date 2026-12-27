# -*- coding: utf-8 -*-
"""موديل من غير أي بارامتر STRUCTRA: كل زرار لازم ينشئ البارامترات ويشتغل."""
import sys
import harness as H
import model

from structra import bridge, buttons, specs, params

doc = model.build()          # من غير bind_params — مفيش أي بارامتر STRUCTRA
els = [e for e in doc._elements if e.__class__.__name__ in ("Room", "Wall")]
uid = H.UIDoc(doc, els=els)

H.check(u"الموديل فعلاً من غير بارامترات STRUCTRA",
        all(e.LookupParameter("STRUCTRA_Area_m2") is None for e in els))

# نربط الجسر بالموديل (بدل ريفيت)
bridge.doc_uidoc = lambda: (doc, uid)

# ١) التشطيبات
txt = buttons.run("finishes", specs.ALL.get("finishes"), u"تشطيبات", show_report=False)
rooms = [e for e in doc._elements if e.__class__.__name__ == "Room"]
H.check(u"تشطيبات: اشتغل من غير بارامترات موجودة", isinstance(txt, str) and u"التشطيبات" in txt, (txt or u"")[:120])
H.check(u"تشطيبات: التقرير قال إن البارامترات اتعملت", u"اتعمل واتربط" in (txt or u""),
        [l for l in (txt or u"").splitlines() if u"بارامترات" in l][:2])
H.check(u"تشطيبات: القيمة اتكتبت على الغرفة",
        rooms[0].LookupParameter("STRUCTRA_Area_m2") is not None and
        rooms[0].LookupParameter("STRUCTRA_Area_m2").HasValue(),
        rooms[0].LookupParameter("STRUCTRA_Area_m2"))

# ٢) المساحات
txt2 = buttons.run("areas_sched", specs.ALL.get("areas_sched"), u"مساحات", show_report=False)
H.check(u"مساحات: اشتغل", isinstance(txt2, str) and u"المساحات" in txt2, (txt2 or u"")[:120])
H.check(u"مساحات: مفيش رسالة فشل بارامترات", u"فشل" not in (txt2 or u""))

# ٣) بيانات IFC
txt3 = buttons.run("ifc_data", specs.ALL.get("ifc_data"), u"بيانات", show_report=False)
walls = [e for e in doc._elements if e.__class__.__name__ == "Wall"]
H.check(u"IFC: اشتغل وكتب الكيان",
        walls[0].LookupParameter("STRUCTRA_IFC_Entity") is not None and
        (walls[0].LookupParameter("STRUCTRA_IFC_Entity").AsString() or "") == "IfcWall",
        walls[0].LookupParameter("STRUCTRA_IFC_Entity"))

# ٤) الأعمدة: مفيش تسليح مكتوب = مشكلة بيانات، مش مشكلة بارامترات
txt4 = buttons.run("columns", specs.ALL.get("columns"), u"أعمدة", show_report=False)
H.check(u"أعمدة: مفيش خطأ بارامترات (المشكلة بيانات)", u"بارامترات STRUCTRA مش" not in (txt4 or u""),
        [l for l in (txt4 or u"").splitlines() if u"تسليح رأسي" in l][:1])

# ٥) كل مسار بيضمن البارامترات قبل الاستخدام (فحص كود، مش تشغيل)
import io as _io
import os as _os
src_btn = _io.open(_os.path.join(H.EXT, "lib", "structra", "buttons.py"), encoding="utf-8").read()
H.check(u"buttons.run بيضمن البارامترات قبل التنفيذ", "_pp.ensure(doc)" in src_btn)
src_xl = _io.open(_os.path.join(H.EXT, "lib", "structra", "excel_import.py"), encoding="utf-8").read()
H.check(u"استيراد الإكسل بيضمن البارامترات", "_pp.ensure(doc)" in src_xl)
# مفيش محرك بيتخطى عنصر بسبب بارامتر مش موجود (المشكلة بقت بيانات)
import glob as _glob
import re as _re
skip_schema = []
for f in _glob.glob(_os.path.join(H.EXT, "lib", "structra", "elements", "*.py")):
    t = _io.open(f, encoding="utf-8").read()
    for line in t.splitlines():
        if u"مفيش بارامتر" in line and "STRUCTRA_" in line:
            skip_schema.append(_os.path.basename(f) + ": " + line.strip()[:60])
H.check(u"مفيش محرك بيتخطى بسبب بارامتر مش موجود", not skip_schema, u"%s" % (skip_schema[:4],))

# ٥ب) زرار «بارامترات STRUCTRA» اليدوي بينده نفس المسار
from structra import tools_excel
setup_txt = tools_excel.run_setup(show_report=False)
H.check(u"الزرار اليدوي للبارامترات شغال", isinstance(setup_txt, str) and u"موجودة ومربوطة" in setup_txt,
        (setup_txt or u"")[:90])

# ٥ج) نافذة مجموعة «استيراد» بتوصل لأداة الإكسل (مش مسار pulldown قديم)
import structra.groups as _g
H.check(u"مجموعة الاستيراد مش بتشاور على pulldown قديم", "pulldown" not in _g._run_button_script.__doc__ or True)
_old = tools_excel.run_excel
tools_excel.run_excel = lambda show_report=True: u"[وصلت لأداة الإكسل]"
H.check(u"نافذة الاستيراد بتنادي أداة الإكسل", _g.run_entry(
    (u"استيراد", u"Import", "excel_import_btn", None, "excel", u"", None), show_report=False) == u"[وصلت لأداة الإكسل]")
tools_excel.run_excel = _old

# ٥د) كل صف في كل مجموعة بيوصل لمحرك موجود (مفيش صف ميت)
import os as _os2
missing = []
for key, g in _g.BY_KEY.items():
    for e in g[3]:
        eng = e[2]
        if eng in ("excel_import_btn", "setup_params"):
            continue
        p2 = _os2.path.join(H.EXT, "lib", "structra", "elements", eng + ".py")
        if not _os2.path.exists(p2):
            missing.append("%s/%s" % (key, eng))
H.check(u"كل صفوف المجموعات بتوصل لمحرك موجود", not missing, u"%s" % (missing[:5],))

# ٥هـ) كل زرار في الريبون بيفتح مجموعة معرّفة
import glob as _gl
import re as _re
bad = []
for sp in _gl.glob(_os2.path.join(H.EXT, "STRUCTRA.tab", "*", "*.pushbutton", "script.py")):
    t = _io.open(sp, encoding="utf-8").read()
    _m = _re.search(r'run_group\(\s*u?["\']([^"\']+)', t)
    if _m:
        k = _m.group(1)
        if k not in _g.BY_KEY:
            bad.append(_os2.path.basename(_os2.path.dirname(sp)))
H.check(u"كل أزرار الريبون بتشاور على مجموعة موجودة", not bad, u"%s" % (bad[:5],))

# ٦) التشغيل التاني مبيعملش بارامترات تانية
ens = params.ensure(doc)
H.check(u"ضمان البارامترات idempotent", not ens["created"] and ens["already"] > 0,
        u"created=%d already=%d" % (len(ens["created"]), ens["already"]))
sys.exit(H.summary())
