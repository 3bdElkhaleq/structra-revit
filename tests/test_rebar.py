# -*- coding: utf-8 -*-
"""فورم التسليح: اللي المهندس بيكتبه، الصيغة القياسية، والقيم المحسوبة."""
import sys
import harness as H
import model

from structra import rebar, specs, params

# ١) الفهم: عربي وإنجليزي وأرقام عربية
cases = [
    (u"5 فاي 16", 5, 16.0, None),
    (u"٥ فاي ١٦", 5, 16.0, None),
    (u"8T16", 8, 16.0, None),
    (u"5 Ø 16", 5, 16.0, None),
    (u"فاي 12 كل 15 سم", None, 12.0, 150.0),
    (u"فاي 12 كل 150 مم", None, 12.0, 150.0),
    (u"T12@150", None, 12.0, 150.0),
    (u"فاي 10 كل 20", None, 10.0, 200.0),
]
bad = []
for txt, n, d, s in cases:
    r = rebar.parse(txt)
    if not r["ok"] or r["count"] != n or abs((r["dia_mm"] or 0) - d) > 0.01 or \
            ((r["spacing_mm"] is None) != (s is None)) or \
            (s is not None and abs(r["spacing_mm"] - s) > 0.01):
        bad.append((txt, r))
H.check(u"فهم صيغ التسليح (عربي/إنجليزي/أرقام عربية)", not bad, u"%s" % (bad[:3],))
H.check(u"صيغة قياسية للموديل", rebar.text_of(rebar.parse(u"5 فاي 16")) == u"5T16" and
        rebar.text_of(rebar.parse(u"فاي 12 كل 15 سم")) == u"T12@150")

# ٢) الفورم: مش بيسأل عن قسم تعرض ولا نوع صلب ولا Ld ولا طول جنش
for eng in ("columns", "beams", "slab_solid", "footings", "stairs"):
    keys = [f["key"] for f in specs.ALL[eng]]
    banned = [k for k in keys if k in ("exposure_class", "steel_type", "ld_mm",
                                       "hook_extension_s_mm")]
    H.check(u"فورم %s: مفيش أسئلة كود/صلب/Ld/جنش" % (eng,), not banned, u"%s" % (banned,))
    H.check(u"فورم %s: فيه fcu وغطاء وجنش" % (eng,),
            all(k in keys for k in ("fcu_n_mm2", "cover_override_mm", "add_hooks")))
    hf = [f for f in specs.ALL[eng] if f["key"] == "add_hooks"][0]
    H.check(u"فورم %s: الجنش مقفول افتراضيًا" % (eng,), hf.get("default") is False)

H.check(u"أعمدة: اتجاهين", [f["key"] for f in specs.COLUMNS][2:4] == ["bars_x", "bars_y"])
H.check(u"كمرات: علوي وسفلي", [f["key"] for f in specs.BEAMS][2:4] == ["bars_top", "bars_bottom"])
H.check(u"بلاطات: سفلي وعلوي", all(k in [f["key"] for f in specs.SLAB_SOLID]
                                 for k in ("bars_x", "bars_y", "bars_top_x", "bars_top_y")))
H.check(u"سلالم: رئيسي وتوزيع", all(k in [f["key"] for f in specs.STAIRS]
                                  for k in ("bars_main", "bars_dist")))

# ٢ب) كل محركات التسليح: مفاتيح فريدة وحقل تسليح واحد على الأقل
bad2 = []
for eng in sorted(rebar.REBAR_ENGINES):
    fs = specs.ALL.get(eng)
    if not fs:
        bad2.append(eng + ": مفيش فورم")
        continue
    keys = [f["key"] for f in fs]
    if len(keys) != len(set(keys)):
        bad2.append(eng + ": مفاتيح مكررة")
    if not any(k.startswith("bars_") for k in keys):
        bad2.append(eng + ": مفيش حقل تسليح")
H.check(u"كل محركات التسليح ليها فورم سليم (%d محرك)" % (len(rebar.REBAR_ENGINES),), not bad2,
        u"%s" % (bad2[:4],))

# ٣) الكتابة على الموديل بالصيغة القياسية
from Autodesk.Revit.DB import BuiltInCategory
doc = model.build()
col = model.BoxEl("C-1", size=(model.mm(400), model.mm(600), model.mm(3000)))
col._bic = BuiltInCategory.OST_StructuralColumns
col._p("Mark", "C-1")
doc.Add(col)
params.ensure(doc)
vals = {"fcu_n_mm2": "30", "cover_override_mm": "4",
        "bars_x": u"5 فاي 16", "bars_y": u"4 فاي 16",
        "tie_dia": "8", "tie_space": "15", "add_hooks": False}
lines, errs, over = rebar.apply(doc, [col], "columns", vals)
H.check(u"apply: مفيش أخطاء", not errs, u"%s" % (errs,))
H.check(u"اتكتب اتجاه X", col.LookupParameter("STRUCTRA_BarsX").AsString() == u"5T16",
        col.LookupParameter("STRUCTRA_BarsX").AsString())
H.check(u"اتكتب اتجاه Y", col.LookupParameter("STRUCTRA_BarsY").AsString() == u"4T16")
H.check(u"اتكتبت الكانات", col.LookupParameter("STRUCTRA_Ties").AsString() == u"T8@150")
H.check(u"الغطاء اتحول سم→مم", abs(float(col.LookupParameter("STRUCTRA_Cover").AsDouble() or 0) - 40.0) < 0.01 or
        abs(float(col.LookupParameter("STRUCTRA_Cover").AsString() or 0) - 40.0) < 0.01)
H.check(u"الجنش مقفول = مفيش طول جنش", over.get("hook_extension_s_mm", "x") is None)
H.check(u"جنش مقفول مكتوب على العنصر", col.LookupParameter("STRUCTRA_Hooks").AsString() == u"لا")

# ٤) حقل مطلوب فاضي = رسالة بتسمي الحقل
lines2, errs2, _ = rebar.apply(doc, [col], "columns",
                               {"bars_x": u"5 فاي 16", "bars_y": u"", "tie_dia": None,
                                "tie_space": None})
H.check(u"اتجاه Y مطلوب: رسالة بتسمي الحقل",
        any(u"اتجاه Y" in e and u"مطلوب" in e for e in errs2), u"%s" % (errs2,))
lines3, errs3, _ = rebar.apply(doc, [col], "columns", {"bars_x": u"خمسة أسياخ"})
H.check(u"نص مش مفهوم: رسالة بتوضح الشكل", any(u"مش مفهوم" in e for e in errs3), u"%s" % (errs3,))

# ٥) القيم المحسوبة: عدد ووزن وبدون جنش وLd ناقص
rep = rebar.derived_report("columns", [col], vals, over)
H.check(u"القيم المحسوبة ظاهرة", u"القيم المحسوبة" in rep and u"C-1" in rep, rep[:120])
H.check(u"عدد الأسياخ محسوب (14)", u"14 سيخ" in rep, [l for l in rep.splitlines() if u"إجمالي" in l][:2])
H.check(u"الأبعاد بالمم صح", u"400" in rep and u"3000" in rep, rep.splitlines()[1:3])
H.check(u"الوزن محسوب", u"كجم" in rep)
H.check(u"مفيش جنش في الرسم", u"بدون جنش" in rep)
H.check(u"Ld مش مخترع", u"Ld: ناقص" in rep)

# ٦) جنش مطلوب بدون طول معروف: مفيش رقم مخترع
lines4, errs4, over4 = rebar.apply(doc, [col], "columns", dict(vals, add_hooks=True))
H.check(u"جنش مطلوب وطوله مش معروف: مفيش رقم مخترع",
        over4.get("hook_extension_s_mm") is None and
        any(u"الجنش: مطلوب" in l and u"مش في الدليل" in l for l in lines4), u"%s" % (lines4,))

# ٧) المحركات بتقرا STRUCTRA الأول
import importlib
for eng, key, pn in (("columns", "vertical", "STRUCTRA_BarsX"),
                     ("beams", "bottom", "STRUCTRA_BarsBottom"),
                     ("slab_solid", "bottom_x", "STRUCTRA_BarsX"),
                     ("stairs", "main_bottom", "STRUCTRA_BarsMain")):
    m = importlib.import_module("structra.elements." + eng)
    H.check(u"%s بيقرا %s من الموديل الأول" % (eng, pn),
            m.CONFIG["params"][key][0] == pn, m.CONFIG["params"][key][:2])
cols = importlib.import_module("structra.elements.columns")
H.check(u"الأعمدة فيها اتجاه Y", "vertical_y" in cols.CONFIG["params"])

# ٨) توزيع الاتجاهين على الوشين (الأركان مرة واحدة)
pts, note = cols.positions_per_face(5, 4, 0.0, 400.0, 0.0, 600.0)
H.check(u"توزيع اتجاهين: 5+4 = 14 سيخ", len(pts) == 14, u"%d" % (len(pts),))
H.check(u"الأركان الأربعة موجودة", all(p in pts for p in
        [(0.0, 0.0), (400.0, 0.0), (400.0, 600.0), (0.0, 600.0)]))
H.check(u"كل الأسياخ جوه المقطع",
        all(0.0 <= x <= 400.0 and 0.0 <= y <= 600.0 for (x, y) in pts))
H.check(u"مفيش تكرار", len(set(pts)) == len(pts))

sys.exit(H.summary())
