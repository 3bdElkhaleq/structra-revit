# -*- coding: utf-8 -*-
"""استيراد من إكسل: يقرا الجدول، يتحقق منه صارم، وينفذ صف صف.

أي خلية فاضية أو قيمة مش مفهومة = الصف بيترفض برسالة فيها رقم الصف والعمود.
مفيش تخمين ومفيش قيمة افتراضية مخفية.
"""

from structra import excel, report

try:
    from Autodesk.Revit.DB import FilteredElementCollector
except Exception:      #  بره ريفيت (اختبارات)
    FilteredElementCollector = None

# ---------------------------------------------------------------------------
#  الأعمدة: الاسم العربي والإنجليزي جنب بعض (أي واحد يتقري)
# ---------------------------------------------------------------------------
MAPPING = {
    "type": [u"النوع", u"Type", u"Element Type", u"نوع العنصر"],
    "mark": [u"العلامة", u"Mark", u"علامة العنصر", u"Element Mark"],
    "exposure": [u"قسم التعرض", u"Exposure", u"Exposure Class"],
    "fcu": [u"fcu", u"مقاومة الخرسانة", u"Fcu", u"Concrete Strength"],
    "cover": [u"الغطاء", u"Cover", u"Cover mm", u"الغطاء (مم)"],
    "ld": [u"Ld", u"طول التماسك", u"Ld mm"],
    "hook": [u"الجنش", u"Hook", u"Hook Extension", u"S (mm)", u"Hook mm"],
    "tie_spacing": [u"مسافة الروابط", u"Tie Spacing", u"Stirrup Spacing"],
    "tie_leg": [u"رجل الرابطة", u"Tie Leg"],
    "span_reduction": [u"خصم البحر", u"Span Reduction"],
    "bars_bottom": [u"حديد سفلي", u"Bottom Bars", u"Bottom"],
    "bars_top": [u"حديد علوي", u"Top Bars", u"Top"],
    "ties": [u"روابط", u"Ties", u"Stirrups"],
    "notes": [u"ملاحظات", u"Notes", u"Remarks"],
}

REQUIRED = ["type", "mark"]

TYPES = {
    u"قاعدة": "footings", u"قواعد": "footings", u"footing": "footings",
    u"قواعد منفصلة": "footings", u"isolated footing": "footings",
    u"عمود": "columns", u"أعمدة": "columns", u"column": "columns", u"columns": "columns",
    u"كمرة": "beams", u"كمرات": "beams", u"beam": "beams", u"beams": "beams",
    u"ميدة": "mieda", u"ميدات": "mieda", u"mieda": "mieda",
    u"بلاطة سوليد": "slab_solid", u"solid slab": "slab_solid", u"سوليد": "slab_solid",
    u"بلاطة فلات": "slab_flat", u"flat slab": "slab_flat", u"فلات": "slab_flat",
    u"هولو بلوك": "slab_hollow", u"hollow block": "slab_hollow",
    u"قاعدة مشتركة": "footings_combined", u"combined footing": "footings_combined",
    u"لبشة": "raft", u"raft": "raft",
    u"سلم": "stairs", u"سلالم": "stairs", u"stairs": "stairs",
    u"كابولي": "cantilever", u"cantilever": "cantilever",
    u"حائط ساند": "wall_retaining", u"retaining wall": "wall_retaining",
    u"شدة": "formwork", u"شدات": "formwork", u"formwork": "formwork",
}

NUM_FIELDS = [
    ("fcu", "fcu_n_mm2"),
    ("cover", "cover_override_mm"),
    ("ld", "ld_mm"),
    ("hook", "hook_extension_s_mm"),
    ("tie_spacing", "tie_spacing_mm"),
    ("tie_leg", "tie_leg_mm"),
    ("span_reduction", "span_reduction_mm"),
]

MARK_PARAMS = [u"Mark", u"علامة", u"العلامة", u"Type Mark", u"رقم", u"رقم العنصر"]


# ---------------------------------------------------------------------------
#  البحث عن العنصر بالعلامة
# ---------------------------------------------------------------------------
def _param_text(el, names):
    for n in names:
        try:
            p = el.LookupParameter(n)
            if p is not None:
                try:
                    v = p.AsString()
                except Exception:
                    v = None
                if v:
                    return (u"%s" % (v,)).strip()
                try:
                    v2 = p.AsValueString()
                    if v2:
                        return (u"%s" % (v2,)).strip()
                except Exception:
                    pass
        except Exception:
            pass
    return u""


def find_element(doc, uidoc, mark, category_hint):
    """بيدور على العنصر بالعلامة في المحدد الأول، وبعدين في الموديل كله."""
    want = (mark or u"").strip().lower()
    if not want:
        return None, u"العلامة فاضية"
    els = []
    try:
        for eid in uidoc.Selection.GetElementIds():
            e = doc.GetElement(eid)
            if e is not None:
                els.append(e)
    except Exception:
        pass
    pool = els
    if not pool:
        try:
            pool = list(FilteredElementCollector(doc).WhereElementIsNotElementType().ToElements())
        except Exception:
            pool = []
    for e in pool:
        if _param_text(e, MARK_PARAMS).lower() == want:
            return e, None
    for e in pool:
        try:
            if (e.Name or u"").strip().lower() == want:
                return e, None
        except Exception:
            pass
    return None, u"مفيش عنصر في الموديل بعلامة «{}»".format(mark)


# ---------------------------------------------------------------------------
#  التحقق
# ---------------------------------------------------------------------------
def validate(headers, rows, mapping_override=None):
    """بيرجع (cols, errors[], ok_rows[]). كل خطأ فيه رقم الصف والعمود."""
    mapping = dict(MAPPING)
    if mapping_override:
        for k, v in mapping_override.items():
            mapping[k] = v if isinstance(v, list) else [v]
    cols, missing = excel.map_columns(headers, mapping)
    errors = []
    for key in REQUIRED:
        if key not in cols:
            errors.append(u"عمود مطلوب مش موجود: {} (الأسماء المقبولة: {})".format(
                key, u" / ".join(mapping.get(key, [key])[:3])))
    if errors:
        return cols, errors, []

    ok = []
    for row in rows:
        rn = row.get("__row__", u"?")
        row_errors = []
        tval = excel.cell(row, cols, "type")
        if not tval:
            row_errors.append(u"صف {}: خلية «{}» فاضية".format(rn, cols.get("type")))
        else:
            eng = TYPES.get(tval.lower())
            if eng is None:
                row_errors.append(u"صف {}: نوع غير معروف «{}» في العمود «{}»".format(
                    rn, tval, cols.get("type")))
        mv = excel.cell(row, cols, "mark")
        if not mv:
            row_errors.append(u"صف {}: خلية «{}» فاضية".format(rn, cols.get("mark")))
        ov = {}
        for key, cfg_key in NUM_FIELDS:
            raw = excel.cell(row, cols, key)
            if raw == u"":
                continue
            try:
                ov[cfg_key] = excel.to_number(raw)
            except Exception:
                row_errors.append(u"صف {}: قيمة مش رقم في العمود «{}»: «{}»".format(
                    rn, cols.get(key), raw))
        exp = excel.cell(row, cols, "exposure")
        if exp:
            e = exp.upper()
            if e not in (u"I", u"II", u"III", u"IV"):
                row_errors.append(u"صف {}: قسم تعرض غير صحيح «{}» (المسموح I/II/III/IV)".format(rn, exp))
            else:
                ov["exposure_class"] = e
        if row_errors:
            errors.extend(row_errors)
            continue
        ok.append({"row": rn, "engine": TYPES.get(tval.lower()), "mark": mv,
                   "overrides": ov, "raw": row})
    return cols, errors, ok


# ---------------------------------------------------------------------------
#  التنفيذ
# ---------------------------------------------------------------------------
def run_import(doc, uidoc, path, mapping_override=None, execute=True):
    headers, rows = excel.read_table(path)
    if not rows:
        return u"الملف فاضي (مفيش صفوف بيانات بعد صف العناوين).", []
    cols, errors, ok_rows = validate(headers, rows, mapping_override)

    lines = [u"# استيراد من إكسل", u"", u"الملف: {}".format(path),
             u"صفوف: {}   |   أعمدة: {}".format(len(rows), len(headers)), u""]

    if errors:
        lines.append(u"## أخطاء تحقق ({}):".format(len(errors)))
        for e in errors[:60]:
            lines.append(u"- " + e)
        if len(errors) > 60:
            lines.append(u"- ... و{} خطأ كمان".format(len(errors) - 60))
        lines.append(u"")

    try:
        from structra import params as _pp
        _ens = _pp.ensure(doc)
        if _ens.get("message"):
            lines.append(u"")
            lines.append(u"**%s**" % (_ens["message"],))
    except Exception:
        pass

    results = []
    if execute and ok_rows:
        done = 0
        for item in ok_rows:
            el, why = find_element(doc, uidoc, item["mark"], item["engine"])
            if el is None:
                results.append((item["row"], item["engine"], item["mark"], u"مرفوض", why))
                continue
            try:
                mod = __import__("structra.elements." + item["engine"],
                                 fromlist=[str(item["engine"])])
                txt = mod.run(doc, uidoc, item["overrides"], [el])
                okk = (u"[خطأ]" not in (txt or u""))
                done += 1 if okk else 0
                results.append((item["row"], item["engine"], item["mark"],
                                u"تم" if okk else u"تم مع تحذيرات", u""))
            except Exception as ex:
                results.append((item["row"], item["engine"], item["mark"], u"فشل",
                                u"%s: %s" % (type(ex).__name__, ex)))

    if results:
        lines.append(u"## نتيجة التنفيذ")
        lines.append(u"")
        lines.append(u"| صف | النوع | العلامة | النتيجة | السبب |")
        lines.append(u"|---|---|---|---|---|")
        for r in results:
            lines.append(u"| {} | {} | {} | {} | {} |".format(*r))
        n_ok = len([r for r in results if r[3] == u"تم"])
        lines.append(u"")
        lines.append(u"**اتنفذ: {} من {}**".format(n_ok, len(results)))

    return u"\n".join(lines), results
