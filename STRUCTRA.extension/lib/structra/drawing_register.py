# -*- coding: utf-8 -*-
"""سجل الرسومات + أسماء ملفات التصدير (PDF / DWG). منطق بايثون بحت."""
import re

_BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_filename(text, max_len=120):
    """اسم ملف آمن على ويندوز."""
    s = _BAD.sub(u"_", (text or u"").strip())
    s = re.sub(r"\s+", u" ", s).strip(u" .")
    return (s or u"untitled")[:max_len]


def build_register(sheets):
    """sheets: قائمة dict {"number", "name", "revision", "scale"}.
    بيرجّع صفوف مرتبة بالرقم، وأسماء ملفات مش بتتكرر (بيضيف _2, _3 لو تكرر)."""
    rows = sorted((dict(s) for s in sheets or []), key=lambda s: (s.get("number") or u""))
    seen = {}
    for r in rows:
        base = safe_filename(u"%s - %s" % (r.get("number") or u"", r.get("name") or u""))
        n = seen.get(base, 0) + 1
        seen[base] = n
        stem = base if n == 1 else u"%s_%d" % (base, n)
        r["pdf_name"] = stem + u".pdf"
        r["dwg_name"] = stem + u".dwg"
    return rows


def export_plan(rows, formats=("pdf", "dwg")):
    """قائمة عمليات التصدير. مفيش تصدير هنا — بس الخطة عشان المعاينة."""
    plan = []
    for r in rows:
        if "pdf" in formats:
            plan.append({"sheet": r.get("number"), "format": "pdf", "file": r["pdf_name"]})
        if "dwg" in formats:
            plan.append({"sheet": r.get("number"), "format": "dwg", "file": r["dwg_name"]})
    return plan
