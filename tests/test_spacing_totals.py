# -*- coding: utf-8 -*-
"""اختبارات صيغة المسافات (100@1400 / 100@%33) وإجماليات الحديد بالقطر."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
def _find_lib(start):
    """مجلد lib بتاع الإضافة: بيشتغل من tests/ أو من dev/tests/ جوه الـZIP."""
    d = start
    for _i in range(6):
        cand = os.path.join(d, "STRUCTRA.extension", "lib")
        if os.path.isdir(cand):
            return cand
        d = os.path.dirname(d)
    return os.path.join(os.path.dirname(start), "STRUCTRA.extension", "lib")

sys.path.insert(0, _find_lib(HERE))
sys.path.insert(0, HERE)

from structra import rebar, sheet_layout  # noqa: E402

FAILS = []


def chk(name, cond, detail=u""):
    if cond:
        print(u"  [ok] %s" % (name,))
    else:
        print(u"  [FAIL] %s %s" % (name, detail))
        FAILS.append(name)


def main():
    #  ١) مسافة@طول
    r = rebar.parse_segments(u"100@1400", 4200)
    chk(u"100@1400: جزء واحد وعدد ١٥", len(r["segments"]) == 1 and r["total_count"] == 15,
        r["segments"])
    #  ٢) مسافة@نسبة
    r = rebar.parse_segments(u"100@%33", 4200)
    chk(u"100@%33: الطول 1386 وعدد ١٤",
        r["segments"] and abs(r["segments"][0]["run_mm"] - 1386.0) < 0.5 and r["total_count"] == 14,
        r["segments"])
    #  ٣) أكتر من جزء
    r = rebar.parse_segments(u"100@1400, 150@%33", 4200)
    chk(u"جزئين: ١٥ + ١٠ = ٢٥", r["total_count"] == 25, r["segments"])
    #  ٤) رقم لوحده لسه شغال زي الأول
    r = rebar.parse_segments(u"12", 4200)
    chk(u"رقم لوحده = مسافة (12 سم = 120 مم)", r["plain_spacing"] == 120.0, r["plain_spacing"])
    r = rebar.parse_segments(u"150", 4200)
    chk(u"رقم كبير = مم (150)", r["plain_spacing"] == 150.0, r["plain_spacing"])
    #  ٥) اللي مش مفهوم بيتقال صراحة
    r = rebar.parse_segments(u"100@abc", 4200)
    chk(u"طول مش رقم: رسالة واضحة", r["errors"] and u"abc" in r["errors"][0], r["errors"])
    r = rebar.parse_segments(u"100@%33", None)
    chk(u"نسبة من غير طول: بيقول إن الطول ناقص", r["errors"] and u"طول" in r["errors"][0], r["errors"])
    #  ٦) المعاينة فيها الإجمالي
    lines, ok = rebar.segments_preview(u"100@1400, 150@%33", 4200, u"تسليح سفلي")
    chk(u"المعاينة: سطر لكل جزء + إجمالي",
        ok and any(u"الإجمالي" in l for l in lines) and len(lines) >= 3, lines)

    #  ٧) إجماليات الحديد بالقطر = مجموع العلامات
    rows = [
        {"mark": "B1", "dia": "T16", "length": "1750", "count": "11", "total": "19.3", "weight": "30.4"},
        {"mark": "B2", "dia": "T16", "length": "2400", "count": "6", "total": "14.4", "weight": "22.7"},
        {"mark": "B3", "dia": "T12", "length": "1500", "count": "10", "total": "15.0", "weight": "13.3"},
    ]
    per, grand = sheet_layout.diameter_totals(rows)
    by_dia = dict((d["dia"], d) for d in per)
    sum_marks_kg = sum(float(r["weight"]) for r in rows)
    sum_marks_m = sum(float(r["total"]) for r in rows)
    sum_marks_n = sum(int(r["count"]) for r in rows)
    chk(u"إجمالي الأوزان = مجموع العلامات", abs(grand["weight_kg"] - sum_marks_kg) < 0.01,
        (grand["weight_kg"], sum_marks_kg))
    chk(u"إجمالي الأطوال = مجموع العلامات", abs(grand["length_m"] - sum_marks_m) < 0.01,
        (grand["length_m"], sum_marks_m))
    chk(u"إجمالي الأعداد = مجموع العلامات", grand["count"] == sum_marks_n, (grand["count"], sum_marks_n))
    chk(u"T16 = مجموع صفوفه", abs(by_dia["T16"]["weight_kg"] - (30.4 + 22.7)) < 0.01, by_dia.get("T16"))
    trows, _g = sheet_layout.totals_rows(rows)
    chk(u"فيه صف إجمالي عام", any(u"الإجمالي العام" in r["mark"] for r in trows), trows)

    print(u"")
    if FAILS:
        print(u"%d فحص فاشل" % (len(FAILS),))
        return 1
    print(u"كل فحوص المسافات والإجماليات ناجحة")
    return 0


if __name__ == "__main__":
    sys.exit(main())
