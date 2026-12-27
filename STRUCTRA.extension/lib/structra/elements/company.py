# -*- coding: utf-8 -*-
"""بند ١٤ — مستوى الشركة: كل المشاريع في مكان واحد.

بيشتغل بطريقتين:
  - تصدير: بياخد أرقام المشروع الحالي (من الإكسل أو الموديل) ويكتب ملف
    STRUCTRA_company_<اسم المشروع>.json في فولدر الشركة.
  - تجميع: بيقرا كل ملفات المشاريع من الفولدر ويعمل جدول واحد: قيمة تعاقدية،
    منفذ، محتجز، صافي، عدد المقاولين، ونسبة الإنجاز لكل مشروع.
مفيش رقم بيتجمع من غير ملف مشروع حقيقي.
"""
import io
import json
import os

from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List

from structra.elements import _common
from structra.elements._common import _s, err, warn, info, ok, table
from structra import boq, boq_source, sheet_out

doc = None
uidoc = None
LOG = []

CONFIG = {
    "mode": u"both",              # export / aggregate / both
    "folder": u"",                # فولدر الشركة
    "excel_path": u"",
    "retention_pct": 5.0,
    "project_name": u"",          # فاضي = من Project Information
    "sheet_number": u"CO-01",
    "sheet_name": u"مستوى الشركة",
}


def project_name():
    if CONFIG.get("project_name"):
        return CONFIG["project_name"]
    try:
        return doc.ProjectInformation.Name or os.path.splitext(os.path.basename(doc.PathName))[0]
    except Exception:
        return u"مشروع"


def safe_name(txt):
    out = []
    for ch in (txt or u"project"):
        out.append(ch if (ch.isalnum() or ch in u"-_. ") else u"_")
    return u"".join(out).strip() or u"project"


def do_export(folder):
    items, errors, src, headers = boq_source.read(doc, CONFIG.get("excel_path"))
    if errors:
        warn(u"أخطاء بيانات (%d) — التصدير هيتم بالأرقام المقروءة بس." % (len(errors),))
    if not items:
        err(u"مفيش بنود للمشروع ده — مش هيتصدّر ملف.")
        return None
    cert = boq.certificate(items, CONFIG.get("retention_pct"), 0.0)
    subs = boq.subcontractor_summary(items, CONFIG.get("retention_pct"))
    snap = {
        "project": project_name(),
        "source": src,
        "certificates": 1,
        "contract_value": cert["totals"]["contract_value"],
        "executed_value": cert["totals"]["executed_value"],
        "retention": cert["totals"]["retention"],
        "net": cert["totals"]["net"],
        "progress": cert["totals"]["progress"],
        "subcontractors": len(subs["rows"]),
        "over_claims": len(cert["over_claims"]),
        "items": len(items),
    }
    try:
        if not os.path.isdir(folder):
            os.makedirs(folder)
        p = os.path.join(folder, u"STRUCTRA_company_%s.json" % (safe_name(snap["project"]),))
        io.open(p, "w", encoding="utf-8").write(json.dumps(snap, ensure_ascii=False, indent=2))
        ok(u"ملف المشروع اتصدّر: %s" % (p,))
        return snap
    except Exception as ex:
        err(u"مش قادر أكتب ملف المشروع: %s" % (ex,))
        return None


def read_projects(folder):
    out, bad = [], []
    try:
        names = sorted(os.listdir(folder))
    except Exception as ex:
        err(u"مش قادر أقرا فولدر الشركة: %s" % (ex,))
        return (out, bad)
    for n in names:
        if not (n.lower().startswith(u"structra_company_") and n.lower().endswith(u".json")):
            continue
        p = os.path.join(folder, n)
        try:
            out.append(json.loads(io.open(p, encoding="utf-8").read()))
        except Exception as ex:
            bad.append(u"%s: %s" % (n, ex))
    return (out, bad)


def main():
    LOG.append(u"STRUCTRA — مستوى الشركة")
    LOG.append(u"=" * 60)
    folder = (CONFIG.get("folder") or u"").strip()
    if not folder:
        err(u"حدد فولدر الشركة (مجلد واحد لكل المشاريع).")
        return u"\n".join(LOG)
    mode = (CONFIG.get("mode") or u"both").strip().lower()

    if mode in (u"export", u"both"):
        do_export(folder)

    if mode in (u"aggregate", u"both"):
        projects, bad = read_projects(folder)
        if bad:
            warn(u"ملفات مش مقروءة (%d): %s" % (len(bad), u"، ".join(bad[:5])))
        if not projects:
            err(u"مفيش ملفات مشاريع في الفولدر — اصدّر مشروع الأول (وضع «تصدير»).")
            return u"\n".join(LOG)
        res = boq.company_summary(projects)
        rows = []
        for r in res["rows"]:
            rows.append([r["project"], r["subcontractors"], boq.money(r["contract_value"]),
                         boq.money(r["executed_value"]), boq.money(r["retention"]),
                         boq.money(r["net"]),
                         u"—" if r["progress"] is None else u"%.0f%%" % (r["progress"],)])
        t = res["totals"]
        tr = Transaction(doc, u"STRUCTRA company")
        tr.Start()
        try:
            out = sheet_out.write_table(
                doc, u"STRUCTRA — مستوى الشركة", u"مستوى الشركة", rows,
                [u"المشروع", u"مقاولين", u"قيمة تعاقدية", u"منفذ", u"محتجز", u"صافي", u"الإنجاز"],
                [80, 24, 40, 40, 32, 36, 26],
                sheet_number=CONFIG.get("sheet_number"), sheet_name=CONFIG.get("sheet_name"),
                notes=[u"عدد المشاريع: %d" % (t["projects"],),
                       u"إجمالي التعاقدي: %s" % (boq.money(t["contract_value"]),),
                       u"إجمالي المنفذ: %s" % (boq.money(t["executed_value"]),),
                       u"إجمالي المحتجز: %s" % (boq.money(t["retention"]),),
                       u"إجمالي الصافي: %s" % (boq.money(t["net"]),),
                       u"نسبة الإنجاز: %s" % (u"—" if t["progress"] is None else u"%.0f%%" % (t["progress"],),)])
            tr.Commit()
        except Exception:
            if tr.HasStarted():
                tr.RollBack()
            raise
        LOG.append(u"")
        LOG.append(table(rows, [u"المشروع", u"مقاولين", u"تعاقدي", u"منفذ", u"محتجز", u"صافي", u"الإنجاز"]))
        LOG.append(u"")
        ok(u"%d مشروع · تعاقدي %s · منفذ %s · صافي %s"
           % (t["projects"], boq.money(t["contract_value"]), boq.money(t["executed_value"]),
              boq.money(t["net"])))
        if out.get("view") is not None:
            ok(u"جدول الشركة على شيت %s" % (CONFIG.get("sheet_number"),))
    return u"\n".join(LOG)


def run(document, uidocument, overrides=None, elements=None):
    global doc, uidoc, LOG
    doc = document
    uidoc = uidocument
    LOG = []
    _common.set_log(LOG, doc, uidoc)
    for k, v in (overrides or {}).items():
        if v is not None:
            CONFIG[k] = v
    return main()
