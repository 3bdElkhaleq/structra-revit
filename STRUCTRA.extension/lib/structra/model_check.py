# -*- coding: utf-8 -*-
"""فحص الموديل قبل إصدار الـIssue: منطق بايثون بحت (مفيش Revit هنا).

الدخل: قائمة عناصر كـ dict: {"id", "category", "mark", "level", "volume_m3", "params": {...}}
الخرج: قائمة مشاكل، كل مشكلة {"severity": "error"|"warning", "id", "text"}.
"""
from collections import defaultdict

REQUIRED_PARAMS = ("STRUCTRA_Mark", "STRUCTRA_Level")


def check_elements(elements, required_params=REQUIRED_PARAMS):
    issues = []
    marks = defaultdict(list)
    for el in elements or []:
        eid = el.get("id")
        cat = el.get("category") or u"?"
        mark = (el.get("mark") or u"").strip()
        if not el.get("level"):
            issues.append({"severity": "error", "id": eid, "text": u"%s: مش متربط بمستوى" % cat})
        vol = el.get("volume_m3")
        if vol is not None and float(vol) <= 0:
            issues.append({"severity": "error", "id": eid, "text": u"%s: حجم صفر أو سالب" % cat})
        if not mark:
            issues.append({"severity": "warning", "id": eid, "text": u"%s: من غير علامة (Mark)" % cat})
        else:
            marks[mark].append(eid)
        params = el.get("params") or {}
        for name in required_params:
            if params.get(name) in (None, u""):
                issues.append({"severity": "warning", "id": eid,
                               "text": u"%s: بارامتر '%s' فاضي" % (cat, name)})
    for mark, ids in sorted(marks.items()):
        if len(ids) > 1:
            issues.append({"severity": "error", "id": ids[0],
                           "text": u"علامة مكررة '%s' على %d عناصر" % (mark, len(ids))})
    return issues


def summarize(issues):
    """عدد الأخطاء والتحذيرات للتقرير."""
    errors = sum(1 for i in issues if i["severity"] == "error")
    return {"errors": errors, "warnings": len(issues) - errors, "total": len(issues)}
