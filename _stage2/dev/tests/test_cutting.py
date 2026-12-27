# -*- coding: utf-8 -*-
import sys, os, tempfile
import harness as H
import model

TMP = tempfile.mkdtemp()
doc = model.bind_params(model.build())
uid = H.UIDoc(doc)

# حديد: 3 أسياخ 6400 مم T16 (من الموديل)
txt = H.engine("cutting_plan").run(doc, uid, {"stock_len_mm": 12000.0, "min_offcut_mm": 300.0,
                                             "export_folder": TMP})
H.check(u"خطة القص: تقرير فيه أسياخ المخزن", u"أسياخ المخزن" in txt)
H.check(u"خطة القص: 3 قطع 6.4م محتاجة 3 أسياخ (2×6.4 > 12م)", u"أسياخ المخزن: 3" in txt,
        [l for l in txt.splitlines() if u"أسياخ المخزن" in l])
H.check(u"خطة القص: نمط القص مكتوب", u"1×6400" in txt, [l for l in txt.splitlines() if u"×" in l][:3])
H.check(u"خطة القص: CSV اتصدّر", os.path.exists(os.path.join(TMP, "STRUCTRA_cutting_plan.csv")))

# حتمية: نفس المدخلات = نفس النمط
from structra import cutting
a = cutting.plan([{"mark": "A", "length_mm": 4200, "qty": 5, "dia_mm": 12, "shape": "11"}], 12000, 300)
b = cutting.plan([{"mark": "A", "length_mm": 4200, "qty": 5, "dia_mm": 12, "shape": "11"}], 12000, 300)
H.check(u"خطة القص: حتمية (نفس المدخلات نفس الخطة)",
        [cutting.pattern_text(x) for x in a["bars"]] == [cutting.pattern_text(x) for x in b["bars"]],
        [cutting.pattern_text(x) for x in a["bars"]])

# الهدر: 5 × 4200 = 21 م في 2 سيخ = 24 م → هدر 3 م (12.5%)
H.check(u"خطة القص: 5 قطع 4.2م = 3 أسياخ والباقي 41.7%", abs(a["totals"]["offcut_pct"] - 41.667) < 0.01,
        a["totals"]["offcut_pct"])
H.check(u"خطة القص: الباقي فوق الحد = قابل للاستخدام مش هدر", a["totals"]["waste_mm"] == 0.0,
        a["totals"]["waste_mm"])
# قطعة أطول من المخزن
c = cutting.plan([{"mark": "L", "length_mm": 14000, "qty": 1, "dia_mm": 20, "shape": "00"}], 12000, 300)
H.check(u"خطة القص: القطعة الأطول من المخزن بتتكتب", len(c["overlong"]) == 1)
# التجميع بالقطر والشكل
H.check(u"خطة القص: التجميع بالقطر والشكل", cutting.group_key({"dia_mm": 16, "shape": "00"}) == ("16", "00"))
sys.exit(H.summary())
