# -*- coding: utf-8 -*-
"""بوابة قبل الإصدار: منطق بايثون بحت (مفيش Revit هنا).

الكتالوج في rules_catalogue.json (رقم ثابت، خطورة، مصدر، حالة تحقق لكل قاعدة).
البوابة بتجمع المشاكل على القواعد دي، وبتقرر هل التصدير يتوقف:
التصدير بيتوقف لو فيه قاعدة خطأ (error) فيها مخالفات، إلا لو المستخدم اختار التجاوز
وده بيتسجل في ملف JSON-lines.
"""
import csv
import datetime
import html as _html
import io
import json
import os
import re

from structra import model_check

CATALOGUE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rules_catalogue.json")
SEVERITIES = ("error", "warning", "info")
STATUSES = ("verified", "unverified")
SOURCE_TYPES = ("internal", "code")
FLAG_AR = u"مش متأكد"
REQUIRED_FIELDS = ("id", "title", "description", "severity", "source_type", "source",
                   "clause", "status", "status_label")
ID_RE = re.compile(r"^STR-\d{3}$")
SEV_AR = {"error": u"خطأ", "warning": u"تحذير", "info": u"معلومة"}
CSV_HEADER = [u"رقم القاعدة", u"العنوان", u"الخطورة", u"الحالة", u"بند الكود",
              u"عدد المخالفات", u"النتيجة", u"التفاصيل"]
DETAIL_LIMIT = 30
# القواعد اللي بتعتمد على عناصر الموديل (بتتفحص لما قائمة العناصر تتبعت)
ELEMENT_RULES = ("STR-001", "STR-002", "STR-003", "STR-004", "STR-005", "STR-006")


def load_catalogue(path=None):
    with io.open(path or CATALOGUE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def validate_catalogue(cat):
    """بترجع قائمة مشاكل في الكتالوج (فاضية = سليم)."""
    problems = []
    rules = (cat or {}).get("rules")
    if not isinstance(rules, list) or not rules:
        return [u"الكتالوج مافيهوش قواعد"]
    seen = set()
    for r in rules:
        rid = r.get("id") or u""
        where = rid or u"?"
        for f in REQUIRED_FIELDS:
            if f == "clause":
                if f not in r:
                    problems.append(u"%s: مفيش حقل clause" % where)
            elif not r.get(f):
                problems.append(u"%s: حقل %s فاضي" % (where, f))
        if not ID_RE.match(rid):
            problems.append(u"%s: الرقم لازم يكون STR-###" % where)
        if rid in seen:
            problems.append(u"%s: رقم مكرر" % where)
        seen.add(rid)
        if r.get("severity") not in SEVERITIES:
            problems.append(u"%s: خطورة غلط" % where)
        if r.get("status") not in STATUSES:
            problems.append(u"%s: حالة تحقق غلط" % where)
        if r.get("source_type") not in SOURCE_TYPES:
            problems.append(u"%s: نوع المصدر غلط" % where)
        if (r.get("status") == "unverified") != (r.get("status_label") == FLAG_AR):
            problems.append(u"%s: الحالة وعلامة «مش متأكد» مش متطابقين" % where)
        clause = r.get("clause") or u""
        if r.get("source_type") == "internal":
            if clause:
                problems.append(u"%s: قاعدة داخلية مينفعش يبقى ليها بند كود" % where)
        elif r.get("source_type") == "code":
            if not clause:
                problems.append(u"%s: بند الكود فاضي (لازم رقم بند أو «مش متأكد»)" % where)
            if r.get("status") != "verified" and clause != FLAG_AR:
                problems.append(u"%s: بند كود مش متحقق لازم يتكتب «مش متأكد»" % where)
            if r.get("status") == "verified" and clause == FLAG_AR:
                problems.append(u"%s: بند كود متحقق مكتوب عليه «مش متأكد»" % where)
    return problems


def _result_label(r):
    if not r["checked"]:
        return u"ما اتفحصش"
    return u"نجح" if r["count"] == 0 else u"فشل"


def evaluate(elements=None, views=None, revit_warnings=None, ld_unverified=None, catalogue=None):
    """بيجمع المخالفات على القواعد.

    elements: قائمة عناصر بنفس شكل model_check (None = ما اتفحصش).
    views: [{"id","name","on_sheet"}] (None = ما اتفحصش).
    revit_warnings: [{"text","element_id"}] (None = ما اتفحصش).
    ld_unverified: أسماء ثوابت Ld مش متأكدة (None = ما اتفحصش).
    """
    cat = catalogue or load_catalogue()
    by_id = {}
    for r in cat["rules"]:
        by_id[r["id"]] = r
    items = dict((rid, []) for rid in by_id)
    checked = dict((rid, False) for rid in by_id)

    if elements is not None:
        for rid in ELEMENT_RULES:
            checked[rid] = True
        for i in model_check.check_elements(elements):
            rid = i.get("rule")
            if rid not in items:
                raise ValueError("unknown rule id from model check: %s" % (rid,))
            items[rid].append({"id": i.get("id"), "text": i.get("text") or u""})

    if views is not None:
        checked["STR-007"] = True
        for v in views:
            if not v.get("on_sheet"):
                items["STR-007"].append({"id": v.get("id"),
                                         "text": u"منظر '%s' مش متحط على أي لوحة" % (v.get("name") or u"?")})

    if revit_warnings is not None:
        checked["STR-008"] = True
        for w in revit_warnings:
            items["STR-008"].append({"id": w.get("element_id"),
                                     "text": u"تحذير من ريفيت: %s" % (w.get("text") or u"")})

    if ld_unverified is not None:
        checked["STR-009"] = True
        for name in ld_unverified:
            items["STR-009"].append({"id": None, "text": u"ثابت Ld '%s': %s" % (name, FLAG_AR)})

    results = []
    totals = {"error": 0, "warning": 0, "info": 0}
    for r in cat["rules"]:
        rid = r["id"]
        its = items[rid]
        totals[r["severity"]] += len(its)
        results.append({
            "id": rid, "title": r["title"], "severity": r["severity"],
            "status": r["status"], "status_label": r["status_label"],
            "source": r["source"], "clause": r.get("clause") or u"",
            "checked": checked[rid], "count": len(its), "items": its,
        })
    failing = [x["id"] for x in results if x["severity"] == "error" and x["count"] > 0]
    return {
        "checked_elements": len(elements) if elements is not None else 0,
        "rules": results,
        "errors": totals["error"], "warnings": totals["warning"], "infos": totals["info"],
        "failing_error_rules": failing,
    }


def decide(report, override=False):
    """التصدير بيتوقف لو فيه قاعدة خطأ فيها مخالفات، إلا بتجاوز صريح."""
    failing = list(report.get("failing_error_rules") or [])
    blocked = bool(failing) and not override
    override_used = bool(failing) and bool(override)
    msg = u""
    if blocked:
        msg = (u"التصدير اتوقف: فيه %d قاعدة خطأ لازم تتصلح (%s). "
               u"افتح تقرير البوابة وصلّح الأخطاء، أو فعّل «تجاوز وتصدير على مسؤوليتي» "
               u"لو عايز تصدّر على مسؤوليتك، وده بيتسجل.") % (len(failing), u"، ".join(failing))
    elif override_used:
        msg = (u"اتصدّر بتجاوز على مسؤوليتك، والقواعد اللي لسه فيها أخطاء: %s. "
               u"التجاوز اتسجل.") % (u"، ".join(failing))
    return {"blocked": blocked, "override_used": override_used,
            "message_ar": msg, "failing": failing}


def log_override(path, context, report, now=None):
    """بيضيف سطر JSON لكل تجاوز. مفيهوش بيانات حساسة."""
    when = now or datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    rec = {
        "ts": when.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "event": "override",
        "context": context,
        "failing_error_rules": list(report.get("failing_error_rules") or []),
        "errors": report.get("errors", 0),
        "warnings": report.get("warnings", 0),
        "checked_elements": report.get("checked_elements", 0),
    }
    folder = os.path.dirname(path)
    if folder and not os.path.isdir(folder):
        os.makedirs(folder)
    with io.open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + u"\n")
    return rec


def result_label(r):
    return _result_label(r)


def _safe_cell(s):
    """يمنع تفسير الخلية كمعادلة في Excel."""
    s = u"%s" % (s,)
    if s[:1] in (u"=", u"+", u"-", u"@"):
        return u"'" + s
    return s


def csv_rows(report):
    rows = [list(CSV_HEADER)]
    for r in report["rules"]:
        det = u" | ".join(i["text"] for i in r["items"][:DETAIL_LIMIT])
        if len(r["items"]) > DETAIL_LIMIT:
            det += u" | … و%d كمان" % (len(r["items"]) - DETAIL_LIMIT,)
        rows.append([
            _safe_cell(r["id"]), _safe_cell(r["title"]), SEV_AR[r["severity"]],
            _safe_cell(r["status_label"]), _safe_cell(r["clause"] or u"—"),
            u"%d" % r["count"], _result_label(r), _safe_cell(det),
        ])
    return rows


def write_csv(report, path):
    with io.open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        for row in csv_rows(report):
            w.writerow(row)
    return path


def summary_lines_ar(report):
    lines = [
        u"عدد العناصر اللي اتفحصت: %d" % report.get("checked_elements", 0),
        u"أخطاء: %d   |   تحذيرات: %d   |   معلومات: %d" % (
            report.get("errors", 0), report.get("warnings", 0), report.get("infos", 0)),
        u"",
    ]
    for r in report["rules"]:
        lines.append(u"- %s %s: %s" % (r["id"], r["title"], _result_label(r)))
    return lines


def render_html(report, generated=u""):
    """تقرير قابل للطباعة (RTL). كل النصوص بتتهرب قبل ما تتكتب."""
    e = lambda s: _html.escape(u"%s" % (s,), quote=True)
    parts = [
        u"<!DOCTYPE html><html dir=\"rtl\" lang=\"ar\"><head><meta charset=\"utf-8\">",
        u"<title>تقرير بوابة قبل الإصدار</title>",
        u"<style>body{font-family:Arial,sans-serif;margin:24px;}"
        u"table{border-collapse:collapse;width:100%;font-size:13px;}"
        u"th,td{border:1px solid #888;padding:4px 6px;vertical-align:top;}"
        u"th{background:#eee;}.fail{color:#a00;font-weight:bold;}"
        u".ok{color:#070;}@media print{body{margin:8mm;}}</style></head><body>",
        u"<h2>تقرير بوابة قبل الإصدار</h2>",
    ]
    if generated:
        parts.append(u"<p>%s</p>" % e(generated))
    parts.append(u"<p>عدد العناصر اللي اتفحصت: %d &nbsp;|&nbsp; أخطاء: %d &nbsp;|&nbsp; "
                 u"تحذيرات: %d &nbsp;|&nbsp; معلومات: %d</p>" % (
                     report.get("checked_elements", 0), report.get("errors", 0),
                     report.get("warnings", 0), report.get("infos", 0)))
    parts.append(u"<table><tr><th>الرقم</th><th>القاعدة</th><th>الخطورة</th>"
                 u"<th>الحالة</th><th>بند الكود</th><th>المخالفات</th><th>النتيجة</th></tr>")
    for r in report["rules"]:
        res = _result_label(r)
        cls = "fail" if res == u"فشل" else "ok"
        parts.append(u"<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td>"
                     u"<td>%d</td><td class=\"%s\">%s</td></tr>" % (
                         e(r["id"]), e(r["title"]), e(SEV_AR[r["severity"]]),
                         e(r["status_label"]), e(r["clause"] or u"—"), r["count"], cls, e(res)))
    parts.append(u"</table>")
    details = [r for r in report["rules"] if r["items"]]
    if details:
        parts.append(u"<h3>التفاصيل</h3><ul>")
        for r in details:
            parts.append(u"<li><b>%s</b>" % e(r["id"]))
            parts.append(u"<ul>")
            for i in r["items"][:DETAIL_LIMIT]:
                parts.append(u"<li>%s</li>" % e(i["text"]))
            if len(r["items"]) > DETAIL_LIMIT:
                parts.append(u"<li>… و%d كمان</li>" % (len(r["items"]) - DETAIL_LIMIT))
            parts.append(u"</ul></li>")
        parts.append(u"</ul>")
    parts.append(u"</body></html>")
    return u"".join(parts)
