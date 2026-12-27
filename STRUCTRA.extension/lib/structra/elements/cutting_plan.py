# -*- coding: utf-8 -*-
"""بند ١٥ — خطة القص: توزيع أطوال الأسياخ على أسياخ المخزن بأقل هدر.

غير كمية الشراء اللي في BBS (اللي بتضيف هدر وكراسي) — دي الخطة الفعلية:
كل سيخ مخزن بيتقص إزاي، والباقي منه يتحفظ ولا يترمي.
الخوارزمية حتمية (First-Fit Decreasing): نفس الـBBS = نفس الخطة بالحرف.
"""
import os

from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List

from structra.elements import _common
from structra.elements._common import _s, err, warn, info, ok, table
from structra import cutting, rebar_read, sheet_out

doc = None
uidoc = None
LOG = []

CONFIG = {
    "stock_len_mm": 12000.0,
    "min_offcut_mm": 300.0,
    "kerf_mm": 0.0,
    "only_structra": True,
    "sheet_number": u"SD-CUT",
    "sheet_name": u"خطة القص",
    "export_folder": u"",
    "export_csv": True,
    "max_pattern_rows": 60,
}


def main():
    LOG.append(u"STRUCTRA — خطة القص (توزيع الأطوال على أسياخ المخزن)")
    LOG.append(u"=" * 60)
    raw = rebar_read.collect(doc, CONFIG.get("only_structra", True))
    if not raw:
        err(u"مفيش حديد STRUCTRA في المشروع — اتعمل BBS الأول من بانل التسويح.")
        return u"\n".join(LOG)

    groups = {}
    for rb in raw:
        groups.setdefault(cutting.group_key(rb), []).append(rb)

    results = []
    all_patterns = []
    overlong = []
    tot = {"pieces": 0, "stock_bars": 0, "piece_m": 0.0, "stock_m": 0.0,
           "waste_m": 0.0, "reusable_m": 0.0, "offcut_m": 0.0}
    for key in sorted(groups.keys()):
        dia, shape = key
        res = cutting.plan(groups[key], CONFIG.get("stock_len_mm"),
                           CONFIG.get("min_offcut_mm"), CONFIG.get("kerf_mm"))
        t = res.get("totals") or {}
        if res.get("overlong"):
            for o in res["overlong"]:
                overlong.append(u"%s: طول %d مم أطول من سيخ المخزن (%d مم)"
                                % (o["mark"], o["length_mm"], int(CONFIG.get("stock_len_mm") or 0)))
        results.append([dia, shape, t.get("pieces", 0), t.get("stock_bars", 0),
                        u"%.1f" % (t.get("piece_len_m") or 0.0,),
                        u"%.1f" % (t.get("stock_len_m") or 0.0,),
                        u"%.2f" % ((t.get("offcut_mm") or 0.0) / 1000.0,),
                        u"—" if t.get("offcut_pct") is None else u"%.1f%%" % (t["offcut_pct"],),
                        u"%.2f" % ((t.get("waste_mm") or 0.0) / 1000.0,),
                        u"%.2f" % ((t.get("reusable_mm") or 0.0) / 1000.0,)])
        for i, b in enumerate(res["bars"], start=1):
            all_patterns.append([dia, shape, u"#%d" % (i,), cutting.pattern_text(b),
                                 u"%.0f" % (b["used_mm"],), u"%.0f" % (b["offcut_mm"],)])
        tot["pieces"] += t.get("pieces", 0)
        tot["stock_bars"] += t.get("stock_bars", 0)
        tot["piece_m"] += t.get("piece_len_m") or 0.0
        tot["stock_m"] += t.get("stock_len_m") or 0.0
        tot["offcut_m"] += (t.get("offcut_mm") or 0.0) / 1000.0
        tot["waste_m"] += (t.get("waste_mm") or 0.0) / 1000.0
        tot["reusable_m"] += (t.get("reusable_mm") or 0.0) / 1000.0

    waste_pct = (tot["offcut_m"] / tot["stock_m"] * 100.0) if tot["stock_m"] else None
    lost_pct = (tot["waste_m"] / tot["stock_m"] * 100.0) if tot["stock_m"] else None

    tr = Transaction(doc, u"STRUCTRA cutting plan")
    tr.Start()
    try:
        out = sheet_out.write_table(
            doc, u"STRUCTRA — خطة القص", u"خطة القص", results,
            [u"القطر", u"الشكل", u"عدد القطع", u"أسياخ المخزن", u"طول القطع (م)",
             u"طول المخزن (م)", u"الباقي (م)", u"نسبة الباقي", u"هدر فعلي (م)",
             u"باقي قابل للاستخدام (م)"],
            [18, 26, 22, 26, 30, 30, 24, 24, 26, 40],
            sheet_number=CONFIG.get("sheet_number"), sheet_name=CONFIG.get("sheet_name"),
            notes=[u"سيخ المخزن: %d مم · أقل باقي يتحفظ: %d مم · سماكة القص: %d مم"
                   % (int(CONFIG.get("stock_len_mm") or 0), int(CONFIG.get("min_offcut_mm") or 0),
                      int(CONFIG.get("kerf_mm") or 0)),
                   u"إجمالي القطع: %d · أسياخ المخزن: %d · طول القطع: %.1f م · طول المخزن: %.1f م"
                   % (tot["pieces"], tot["stock_bars"], tot["piece_m"], tot["stock_m"]),
                   u"الباقي: %.2f م (%s) · هدر فعلي تحت الحد: %.2f م (%s) · قابل للاستخدام: %.2f م"
                   % (tot["offcut_m"], u"—" if waste_pct is None else u"%.1f%%" % (waste_pct,),
                      tot["waste_m"], u"—" if lost_pct is None else u"%.1f%%" % (lost_pct,),
                      tot["reusable_m"])])
        # جدول الأنماط (للمصنع)
        rows_pat = all_patterns[:int(CONFIG.get("max_pattern_rows") or 60)]
        out2 = sheet_out.write_table(
            doc, u"STRUCTRA — أنماط القص", u"أنماط القص", rows_pat,
            [u"القطر", u"الشكل", u"سيخ", u"نمط القص", u"مستخدم (مم)", u"باقي (مم)"],
            [18, 26, 20, 90, 30, 26],
            sheet_number=CONFIG.get("sheet_number"), sheet_name=CONFIG.get("sheet_name"),
            notes=[u"كل سطر = سيخ مخزن واحد. النمط مكتوب: عدد×الطول."])
        tr.Commit()
    except Exception:
        if tr.HasStarted():
            tr.RollBack()
        raise

    LOG.append(u"")
    LOG.append(table(results, [u"القطر", u"الشكل", u"قطع", u"أسياخ", u"قطع (م)", u"مخزن (م)",
                               u"الباقي (م)", u"نسبة الباقي", u"هدر (م)", u"قابل للاستخدام (م)"]))
    LOG.append(u"")
    ok(u"أسياخ المخزن: %d · طول القطع %.1f م · طول المخزن %.1f م"
       % (tot["stock_bars"], tot["piece_m"], tot["stock_m"]))
    ok(u"الباقي الكلي: %.2f م (%s) · هدر فعلي تحت الحد: %.2f م · قابل للاستخدام: %.2f م"
       % (tot["offcut_m"], u"—" if waste_pct is None else u"%.1f%%" % (waste_pct,),
          tot["waste_m"], tot["reusable_m"]))
    LOG.append(u"")
    LOG.append(u"أنماط القص (أول %d سيخ):" % (len(all_patterns[:30]),))
    LOG.append(table(all_patterns[:30], [u"القطر", u"الشكل", u"سيخ", u"النمط", u"مستخدم", u"باقي"]))
    if len(all_patterns) > 30:
        info(u"... و%d سيخ كمان في الجدول على الشيت والـCSV." % (len(all_patterns) - 30,))
    if overlong:
        warn(u"قطع أطول من سيخ المخزن (%d) — محتاجة وصلة أو سيخ أطول:" % (len(overlong),))
        for o in overlong[:8]:
            LOG.append(u"- " + o)
    if waste_pct is not None and waste_pct > 10.0:
        info(u"الهدر أعلى من 10%% — جرّب تقصير أقل باقي محفوظ أو تغيير سيخ المخزن.")

    folder = CONFIG.get("export_folder") or u""
    if folder and CONFIG.get("export_csv", True):
        p = sheet_out.export_csv(os.path.join(folder, u"STRUCTRA_cutting_plan.csv"),
                                 [u"Dia", u"Shape", u"StockBar", u"Pattern", u"Used_mm", u"Offcut_mm"],
                                 all_patterns)
        info(u"CSV: %s" % (p or u"فشل",))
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
