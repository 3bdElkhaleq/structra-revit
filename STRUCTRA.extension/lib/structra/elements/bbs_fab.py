# -*- coding: utf-8 -*-
"""بند ٥ — BBS للتصنيع: علامة السيخ، القطر، الشكل، A/B/C، الطول، العدد، الوزن.

بيقرا الحديد من الموديل (Structural Rebar الحقيقي)، بيجمّع بالعلامة، بيحسب
الوزن W = D²/162 (من صفحات مرجعه)، وبيعمل:
  - جدول ريفيت «STRUCTRA جدول القص» (Schedule على Rebar).
  - جدول مصنع على الشيت (شكل + أطوال + وزن + كمية شراء).
  - تصدير CSV للمصنع.
أي شكل أو بعد مش معروف بيتكتب «مش متأكد» — مفيش كود شكل مخترع.
"""
import os

from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List

from structra.elements import _common
from structra.elements._common import _s, err, warn, info, ok, table
from structra import fab, sheet_out

doc = None
uidoc = None
LOG = []

CONFIG = {
    "only_structra": True,
    "waste_pct": fab.WASTE_PCT,
    "chairs_pct": fab.CHAIRS_PCT,
    "schedule_name": u"STRUCTRA جدول القص",
    "sheet_number": u"SD-BBS",
    "sheet_name": u"جدول القص والثني",
    "export_folder": u"",
    "export_csv": True,
    "write_params": True,
}

MARK_NAMES = [u"Mark", u"العلامة", u"STRUCTRA_Bar_Mark", u"Rebar Number", u"Schedule Mark"]
HOST_NAMES = [u"Host Mark", u"علامة العنصر", u"Host"]
DIA_NAMES = [u"Bar Diameter", u"القطر", u"Rebar Bar Diameter"]
LEN_NAMES = [u"Bar Length", u"طول السيخ", u"Cut Length"]
QTY_NAMES = [u"Quantity", u"العدد"]
SHAPE_NAMES = [u"Shape", u"الشكل", u"STRUCTRA_Shape_Code", u"Rebar Shape"]


def _mm(el, names):
    return sheet_out.get_len_mm(el, names, None)


def collect():
    out = []
    try:
        rebars = FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_Rebar).WhereElementIsNotElementType().ToElements()
    except Exception as ex:
        err(u"مش قادر أقرا الحديد: %s" % (_s(ex),))
        return out
    for rb in rebars:
        mark = (sheet_out.get_txt(rb, MARK_NAMES, u"") or u"").strip()
        comments = (sheet_out.get_txt(rb, [u"Comments"], u"") or u"")
        if CONFIG.get("only_structra", True) and not comments.startswith(u"STRUCTRA-") \
                and not (sheet_out.get_txt(rb, [u"STRUCTRA_Bar_Mark"], u"") or u"").strip():
            continue
        host = (sheet_out.get_txt(rb, HOST_NAMES, u"") or u"").strip()
        out.append({
            "mark": mark, "host": host, "host_type": u"",
            "dia_mm": _mm(rb, DIA_NAMES),
            "length_mm": _mm(rb, LEN_NAMES),
            "qty": int(sheet_out.get_num(rb, QTY_NAMES, 1) or 1),
            "shape": (sheet_out.get_txt(rb, SHAPE_NAMES, u"") or u"").strip(),
            "a_mm": _mm(rb, [u"STRUCTRA_Dim_A", u"A"]),
            "b_mm": _mm(rb, [u"STRUCTRA_Dim_B", u"B"]),
            "c_mm": _mm(rb, [u"STRUCTRA_Dim_C", u"C"]),
            "_el": rb,
        })
    return out


def schedule():
    name = CONFIG.get("schedule_name") or u"STRUCTRA جدول القص"
    try:
        for v in FilteredElementCollector(doc).OfClass(ViewSchedule).ToElements():
            try:
                if not v.IsTitle and (v.Name or u"").strip().lower() == name.strip().lower():
                    info(u"الجدول «%s» موجود — هيتحدّث." % (name,))
                    return v
            except Exception:
                pass
    except Exception:
        pass
    try:
        cat = Category.GetCategory(doc, BuiltInCategory.OST_Rebar)
        if cat is None:
            return None
        from structra import naming as _nm
        s, created = _nm.ensure_schedule(doc, name, cat.Id)
        if s is None:
            warn(u"مش قادر أعمل جدول القص «%s»." % (name,))
            return None
        if created:
            ok(u"جدول جديد: «%s»" % (name,))
        else:
            _nm.clear_schedule(s)
        return s
    except Exception as ex:
        warn(u"مش قادر أعمل جدول القص: %s" % (_s(ex),))
        return None


def fill_schedule(sched):
    d = sched.Definition
    have = set()
    for i in range(d.GetFieldCount()):
        try:
            have.add((d.GetField(i).GetName() or u"").strip().lower())
        except Exception:
            pass
    pool = {}
    try:
        for sf in d.GetSchedulableFields():
            pool[(sf.GetName(doc) or u"").strip().lower()] = sf
    except Exception:
        pass
    added, missing = [], []
    for nm in [u"Mark", u"Bar Type", u"Shape", u"Bar Diameter", u"Quantity",
               u"Bar Length", u"Total Length", u"Host Mark"]:
        k = nm.strip().lower()
        if k in have:
            added.append(nm)
            continue
        sf = pool.get(k)
        if sf is None:
            missing.append(nm)
            continue
        try:
            d.AddField(sf)
            added.append(nm)
        except Exception:
            missing.append(nm)
    return added, missing


def main():
    LOG.append(u"STRUCTRA — جدول القص والثني (BBS للتصنيع)")
    LOG.append(u"=" * 60)
    raw = collect()
    if not raw:
        err(u"مفيش حديد STRUCTRA في المشروع — ارسم الحديد الأول من بانل التسليح.")
        return u"\n".join(LOG)

    res = fab.rows(raw, CONFIG.get("waste_pct"), CONFIG.get("chairs_pct"))
    rows = []
    for i, r in enumerate(res["rows"], start=1):
        rows.append([u"BM-%02d" % (i,), r["host"] or u"—", u"%.0f" % (r["dia_mm"] or 0),
                     r["shape"],
                     u"—" if r["a_mm"] is None else u"%.0f" % (r["a_mm"] / 10.0,),
                     u"—" if r["b_mm"] is None else u"%.0f" % (r["b_mm"] / 10.0,),
                     u"—" if r["c_mm"] is None else u"%.0f" % (r["c_mm"] / 10.0,),
                     u"—" if r["length_mm"] is None else u"%.2f" % (r["length_mm"] / 1000.0,),
                     r["qty"],
                     u"—" if r["total_len_m"] is None else u"%.1f" % (r["total_len_m"],),
                     u"—" if r["weight_kg"] is None else u"%.1f" % (r["weight_kg"],)])

    tr = Transaction(doc, u"STRUCTRA BBS fab")
    tr.Start()
    try:
        if CONFIG.get("write_params", True):
            _write(raw, res)
        sched = schedule()
        if sched is not None:
            added, missing = fill_schedule(sched)
            info(u"حقول جدول القص: %s" % (u"، ".join(added) or u"—",))
            if missing:
                warn(u"حقول مش موجودة في ريفيت: %s" % (u"، ".join(missing),))
        t = res["totals"]
        out = sheet_out.write_table(
            doc, u"STRUCTRA — جدول القص والثني", u"جدول القص والثني", rows,
            [u"Bar Mark", u"العنصر", u"القطر", u"الشكل", u"A (سم)", u"B (سم)", u"C (سم)",
             u"الطول (م)", u"العدد", u"الطول الكلي (م)", u"الوزن (كجم)"],
            [22, 32, 16, 26, 18, 18, 18, 22, 16, 28, 24],
            sheet_number=CONFIG.get("sheet_number"), sheet_name=CONFIG.get("sheet_name"),
            notes=[u"عدد البنود: %d · عدد الأسياخ: %d · الطول الكلي: %.1f م · الوزن الصافي: %.1f كجم"
                   % (t["items"], t["bars"], t["total_len_m"], t["weight_kg"]),
                   u"هدر القص المسموح %.1f%% = %.1f كجم · زيادات وكراسي %.1f%% = %.1f كجم"
                   % (t["waste_pct"], t["waste_kg"], t["chairs_pct"], t["chairs_kg"]),
                   u"كمية الشراء: %.2f طن" % (t["purchase_t"],)])
        tr.Commit()
    except Exception:
        if tr.HasStarted():
            tr.RollBack()
        raise

    LOG.append(u"")
    LOG.append(table(rows, [u"Bar Mark", u"العنصر", u"القطر", u"الشكل", u"A", u"B", u"C",
                            u"الطول (م)", u"العدد", u"الكلي (م)", u"الوزن (كجم)"]))
    LOG.append(u"")
    t = res["totals"]
    ok(u"الملخص: %d بند · %d سيخ · %.1f م · %.1f كجم" % (t["items"], t["bars"], t["total_len_m"], t["weight_kg"]))
    ok(u"كمية الشراء (بهدر %.1f%% وكراسي %.1f%%): %.2f طن" % (t["waste_pct"], t["chairs_pct"], t["purchase_t"]))
    LOG.append(u"")
    LOG.append(table([[u"%.0f" % (b["dia_mm"],), b["qty"],
                       u"%.1f" % (b["weight_kg"],),
                       u"—" if b["pct"] is None else u"%.0f%%" % (b["pct"],),
                       u"—" if b["per_tonne"] is None else u"%.0f" % (b["per_tonne"],)]
                      for b in res["by_dia"]],
                     [u"القطر", u"العدد", u"الوزن (كجم)", u"النسبة", u"سيخ/طن"]))
    for label, good in res["checks"]:
        (ok if good else warn)(label)
    if res["missing"]:
        warn(u"مش متأكد / ناقص (%d):" % (len(res["missing"]),))
        for m in res["missing"][:12]:
            LOG.append(u"- " + m)

    folder = CONFIG.get("export_folder") or u""
    if folder and CONFIG.get("export_csv", True):
        p = sheet_out.export_csv(os.path.join(folder, u"STRUCTRA_BBS_fabrication.csv"),
                                 [u"BarMark", u"Element", u"Dia", u"Shape", u"A_cm", u"B_cm",
                                  u"C_cm", u"Length_m", u"Qty", u"Total_m", u"Weight_kg"],
                                 [[r["mark"], r["host"], r["dia_mm"], r["shape"], r["a_mm"],
                                   r["b_mm"], r["c_mm"], r["length_mm"], r["qty"],
                                   r["total_len_m"], r["weight_kg"]] for r in res["rows"]])
        info(u"CSV للمصنع: %s" % (p or u"فشل",))
    return u"\n".join(LOG)


def _write(raw, res):
    from structra import params as sp
    by_key = {}
    for r in res["rows"]:
        by_key[(r["mark"], r["dia_mm"], r["length_mm"])] = r
    n = 0
    for rb in raw:
        el = rb.get("_el")
        if el is None:
            continue
        r = by_key.get((rb["mark"], rb["dia_mm"], rb["length_mm"]))
        if r is None:
            continue
        # وزن العنصر نفسه (مش إجمالي المجموعة) عشان مجموع البارامتر يبقى صح
        wpm = fab.weight_per_m(rb["dia_mm"])
        own_w = None
        if wpm and rb["length_mm"]:
            own_w = (float(rb["length_mm"]) / 1000.0) * int(rb["qty"] or 1) * wpm
        vals = {u"STRUCTRA_Bar_Mark": r["mark"],
                u"STRUCTRA_Shape_Code": r["shape"],
                u"STRUCTRA_Cut_Length": rb["length_mm"],
                u"STRUCTRA_Weight_kg": None if own_w is None else round(own_w, 3)}
        vals = dict((k, v) for k, v in vals.items() if v is not None)
        sp.write(el, vals)
        n += 1
    if n:
        ok(u"اتكتب على %d سيخ: العلامة، الشكل، طول القص، الوزن" % (n,))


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
