# -*- coding: utf-8 -*-
"""ملف الثوابت الواحد: الفورم بيفتح متعبي، والملف بيغلب الافتراضي."""
import json
import os
import sys
import tempfile

import harness as H
import model

from structra import defaults, rebar, specs

#  ١) الملف موجود وجوّه كل الأقسام
p = defaults.config_path()
H.check(u"ملف الثوابت موجود", os.path.exists(p), p)
data = defaults.load()
H.check(u"أقسام الملف كاملة",
        all(k in data for k in ("concrete", "cover_mm", "steel", "detailing", "drawings")),
        sorted(data))
H.check(u"جدول الغطاء ٤-١٣ موجود", defaults.cover_mm(30) == 25.0 and defaults.cover_mm(20) == 30.0,
        (defaults.cover_mm(30), defaults.cover_mm(20)))
H.check(u"قسم التعرض III", defaults.cover_mm(30, "III") == 30.0)

#  ٢) الفورم بيفتح متعبي
f = dict((x["key"], x) for x in specs.ALL["columns"])
H.check(u"fcu متعبي في الفورم", f["fcu_n_mm2"].get("default") == 25, f["fcu_n_mm2"].get("default"))
H.check(u"الغطاء متعبي بالسم", f["cover_override_mm"].get("default") == 3.0,
        f["cover_override_mm"].get("default"))
H.check(u"الجنش مقفول", f["add_hooks"].get("default") is False)
H.check(u"التسليح بس هو اللي فاضي",
        all((f[k].get("default") or u"") == u"" for k in ("bars_x", "bars_y")))

#  ٣) ملف تاني بيغلب: fcu=35 وغطاء قسم IV وLd=600
tmp = tempfile.mkdtemp()
cfg2 = os.path.join(tmp, "STRUCTRA_config.json")
open(cfg2, "w", encoding="utf-8").write(json.dumps({
    "concrete": {"fcu_default_n_mm2": 35, "exposure_class": "IV"},
    "steel": {"ld_mm": 600, "hook_extension_s_mm": 120},
    "detailing": {"min_long_dia_mm": 14},
}, ensure_ascii=False))
_orig = defaults.config_path
defaults.config_path = lambda: cfg2
defaults._CACHE.update(data=None, path=None, mtime=None)
from structra import ui
vals2 = ui._defaults(specs.ALL["columns"])
H.check(u"fcu من الملف الجديد", vals2.get("fcu_n_mm2") == 35, vals2.get("fcu_n_mm2"))
H.check(u"الغطاء من قسم IV", vals2.get("cover_override_mm") == 4.0, vals2.get("cover_override_mm"))
adv = rebar.advanced_defaults()
H.check(u"Ld من الملف", adv.get("ld_mm") == 600, adv.get("ld_mm"))
H.check(u"أدنى قطر من الملف", adv.get("min_long_dia_mm") == 14)

#  ٤) القيم المتقدمة بتوصل للمحرك والقيم المحسوبة
doc = model.build()
col = model.BoxEl("C-9", size=(model.mm(400), model.mm(600), model.mm(3000)))
from Autodesk.Revit.DB import BuiltInCategory
col._bic = BuiltInCategory.OST_StructuralColumns
doc.Add(col)
from structra import params
params.ensure(doc)
vals = {"bars_x": u"5 فاي 16", "bars_y": u"4 فاي 16", "tie_dia": "8", "tie_space": "15",
        "add_hooks": False}
lines, errs, over = rebar.apply(doc, [col], "columns", vals)
H.check(u"Ld اتبعت للمحرك", over.get("ld_mm") == 600, over.get("ld_mm"))
rep = rebar.derived_report("columns", [col], vals, over)
H.check(u"القيم المحسوبة بتستخدم Ld", u"Ld: 600" in rep, [l for l in rep.splitlines() if u"Ld" in l][:1])

defaults.config_path = _orig
defaults._CACHE.update(data=None, path=None, mtime=None)
sys.exit(H.summary())
