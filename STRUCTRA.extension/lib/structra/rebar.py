# -*- coding: utf-8 -*-
"""تسليح: قراءة اللي المهندس بيكتبه، تحويله لصيغة قياسية، والقيم المحسوبة.

الشكل اللي بيطلب من المهندس:
  fcu  |  الغطاء  |  التسليح الطولي (عدد فاي قطر)  |  الكانات (قطر + مسافة)  |  جنش؟ (افتراضي: لا)

كل حاجة تانية بتتحسب: Ld، التماسك، طول الجنش، عدد الأسياخ، طول القطع، الوزن.
اللي مش معروف من الدليل بيظهر «ناقص» ومش بيتخترع.
"""
from structra.logs import swallowed
from structra.units import MM_PER_FT
import math
import os
import re

STEEL_DENSITY = 7850.0

_AR_DIGITS = {u"٠": u"0", u"١": u"1", u"٢": u"2", u"٣": u"3", u"٤": u"4",
              u"٥": u"5", u"٦": u"6", u"٧": u"7", u"٨": u"8", u"٩": u"9"}


def norm(text):
    t = u"%s" % ((text if text is not None else u""),)
    t = u"".join([_AR_DIGITS.get(ch, ch) for ch in t])
    for a, b in ((u"Ø", u"T"), (u"Φ", u"T"), (u"φ", u"T"), (u"⌀", u"T"), (u"#", u"T")):
        t = t.replace(a, b)
    for a in (u"فاي", u"فى", u"في", u"قطر", u"بارات", u"بار"):
        t = t.replace(a, u"T")
    t = t.replace(u"كل", u"@").replace(u"على", u"@")
    return t.upper().strip()


def parse(text):
    """يفهم: «5 فاي 16» / «5T16» / «فاي 12 كل 15 سم» / «T12@150» / «٥ فاي ١٦».

    بيرجع {ok, count, dia_mm, spacing_mm, note} — count أو spacing واحد منهم على الأقل.
    """
    out = {"ok": False, "count": None, "dia_mm": None, "spacing_mm": None, "note": u""}
    if text is None or (u"%s" % (text,)).strip() == u"":
        return out
    t = norm(text)
    cm = bool(re.search(r"\bسم\b|CM", t))
    mm = bool(re.search(r"\bمم\b|MM", t))
    t = t.replace(u"سم", u" ").replace(u"مم", u" ")

    # 5T16@150  (عدد + قطر + مسافة)
    m = re.search(r"(\d{1,3})\s*T\s*(\d{1,2})\s*@\s*(\d{1,4}(?:\.\d+)?)", t)
    if m:
        out.update(count=int(m.group(1)), dia_mm=float(m.group(2)),
                   spacing_mm=_spacing(float(m.group(3)), cm, mm))
        out["ok"] = True
        return out
    # T12@15
    m = re.search(r"T\s*(\d{1,2})\s*@\s*(\d{1,4}(?:\.\d+)?)", t)
    if m:
        out.update(dia_mm=float(m.group(1)),
                   spacing_mm=_spacing(float(m.group(2)), cm, mm))
        out["ok"] = True
        return out
    # 5T16
    m = re.search(r"(\d{1,3})\s*T\s*(\d{1,2})", t)
    if m:
        out.update(count=int(m.group(1)), dia_mm=float(m.group(2)))
        out["ok"] = True
        return out
    # T16 (قطر بس)
    m = re.search(r"T\s*(\d{1,2})", t)
    if m:
        out.update(dia_mm=float(m.group(1)))
        out["ok"] = True
        out["note"] = u"قطر من غير عدد ولا مسافة"
        return out
    return out


def parse_segments(text, clear_mm=None):
    """يفهم صيغة المسافات المصرية: «100@1400»، «100@%33»، وأكتر من جزء بفاصلة.

    بيرجع {"ok", "segments": [{spacing_mm, run_mm, count, raw}], "total_count",
    "plain_spacing", "errors": [نص المشكلة]}.
    رقم لوحده = مسافة عادية زي الأول (مفيش عدد).
    """
    out = {"ok": False, "segments": [], "total_count": None,
           "plain_spacing": None, "errors": []}
    txt = u"%s" % (text if text is not None else u"",)
    txt = txt.strip()
    if not txt:
        return out
    if u"@" not in txt:
        #  رقم لوحده = مسافة عادية زي الأول (سم لحد 40، وإلا مم)
        try:
            v = float(txt.replace(u",", u"."))
            out.update(ok=True, plain_spacing=_spacing(v, u"سم" in txt, u"مم" in txt))
            return out
        except Exception:
            pass
        sp = parse(txt)
        if sp.get("ok") and sp.get("spacing_mm"):
            out.update(ok=True, plain_spacing=sp["spacing_mm"])
            return out
        out["errors"].append(u"«%s» مش مفهوم: عايز مسافة، أو مسافة@طول، أو مسافة@%%نسبة" % (txt,))
        return out
    parts = [p.strip() for p in txt.replace(u"،", u",").split(u",") if p.strip()]
    total = 0
    for part in parts:
        body = part
        dia = None
        #  T12@150 = قطر@مسافة (الصيغة القديمة) — منسلمها للمنطق القديم
        if re.match(r"^T\s*\d{1,2}\s*@", body, re.I):
            sp = parse(body)
            if sp.get("ok") and sp.get("spacing_mm"):
                out["errors"].append(u"«%s»: دي صيغة قطر@مسافة — اكتب المسافة لوحدها "
                                     u"(مثال 150) أو مسافة@طول (مثال 100@1400)" % (part,))
            else:
                out["errors"].append(u"«%s» مش مفهومة" % (part,))
            continue
        m = re.match(r"^T\s*(\d{1,2})\s+T\s*(.*)$", body, re.I)
        if m:
            dia = float(m.group(1))
            body = m.group(2)
        if u"@" not in body:
            out["errors"].append(u"«%s»: ناقصها @ بين المسافة والطول" % (part,))
            continue
        left, right = body.split(u"@", 1)
        left, right = left.strip(), right.strip()
        try:
            spacing = _spacing(float(left.replace(u",", u".")), u"سم" in left, u"مم" in left)
        except Exception:
            out["errors"].append(u"«%s»: المسافة «%s» مش رقم" % (part, left))
            continue
        if spacing <= 0:
            out["errors"].append(u"«%s»: المسافة لازم أكبر من صفر" % (part,))
            continue
        run = None
        pct = re.match(r"^%\s*(\d{1,3}(?:\.\d+)?)$", right)
        if pct:
            if clear_mm is None or float(clear_mm) <= 0:
                out["errors"].append(u"«%s»: نسبة من طول غير معروف — محتاج الطول الصافي للعنصر" % (part,))
                continue
            run = float(clear_mm) * float(pct.group(1)) / 100.0
        else:
            try:
                run = float(right.replace(u",", u"."))
                if u"سم" in right:
                    run *= 10.0
                elif u"م" in right and u"مم" not in right:
                    run *= 1000.0
            except Exception:
                out["errors"].append(u"«%s»: الطول «%s» مش رقم ولا نسبة %%NN" % (part, right))
                continue
        if run <= 0:
            out["errors"].append(u"«%s»: الطول لازم أكبر من صفر" % (part,))
            continue
        count = int(run // spacing) + 1
        total += count
        out["segments"].append({"spacing_mm": spacing, "run_mm": run, "count": count,
                                "raw": part, "dia_mm": dia})
    out["ok"] = bool(out["segments"]) and not out["errors"]
    out["total_count"] = total if out["segments"] else None
    return out


def segments_preview(text, clear_mm=None, label=u""):
    """سطور معاينة قبل التنفيذ: المسافة والطول وعدد الأسياخ في كل جزء والإجمالي."""
    r = parse_segments(text, clear_mm)
    lines = []
    if r["errors"]:
        for e in r["errors"]:
            lines.append(u"- %s" % (e,))
        return lines, False
    if r["plain_spacing"]:
        lines.append(u"- %s: مسافة واحدة %s مم (مفيش عدد — بيتحسب من الطول)"
                     % (label or u"المسافة", _num(r["plain_spacing"])))
        return lines, True
    for seg in r["segments"]:
        lines.append(u"- %s: مسافة %s مم على طول %s مم → %d سيخ"
                     % (label or u"جزء", _num(seg["spacing_mm"]), _num(seg["run_mm"]), seg["count"]))
    lines.append(u"- الإجمالي: %d سيخ" % (r["total_count"],))
    return lines, True


def _spacing(v, cm, mm):
    if cm:
        return v * 10.0
    if mm:
        return v
    # رقم لوحده: لحد 40 يعني سم (10-30 سم هو المتعارف)، أكبر من كده مم
    return v * 10.0 if v <= 40.0 else v


def text_of(spec):
    """صيغة قياسية تكتب على الموديل: 5T16 أو T12@150."""
    if not spec or not spec.get("dia_mm"):
        return u""
    d = int(round(spec["dia_mm"]))
    if spec.get("count"):
        return u"%dT%d" % (int(spec["count"]), d)
    if spec.get("spacing_mm"):
        return u"T%d@%d" % (d, int(round(spec["spacing_mm"])))
    return u"T%d" % (d,)


def label_of(spec):
    if not spec:
        return u"—"
    d = int(round(spec.get("dia_mm") or 0))
    if spec.get("count"):
        return u"%d فاي %d" % (int(spec["count"]), d)
    if spec.get("spacing_mm"):
        return u"فاي %d كل %s سم" % (d, _num(spec["spacing_mm"] / 10.0))
    return u"فاي %d" % (d,)


def _num(v):
    v = float(v)
    return (u"%d" % v) if abs(v - round(v)) < 0.01 else (u"%.1f" % v)


# ---------------------------------------------------------------------------
#  شكل الفورم لكل نوع عنصر:  (مفتاح الحقل، العنوان، بارامتر الموديل، إلزامي، مساعدة)
# ---------------------------------------------------------------------------
def _b(key, label, param, required=True, hint=u""):
    return {"key": key, "label": label, "kind": "text", "default": u"",
            "hint": hint, "param": param, "required": required}


X_HINT = u"عدد فاي القطر — مثال: 5 فاي 16"
M_HINT = u"فاي القطر كل المسافة — مثال: فاي 12 كل 15 سم"

LAYOUT = {
    "columns": {
        "bars": [_b("bars_x", u"تسليح رأسي — اتجاه X", u"STRUCTRA_BarsX", True, X_HINT),
                 _b("bars_y", u"تسليح رأسي — اتجاه Y", u"STRUCTRA_BarsY", True, X_HINT)],
        "ties": ("tie_dia", u"قطر الكانة (مم)", "tie_space", u"مسافة الكانات (سم)",
                 u"STRUCTRA_Ties"),
    },
    "beams": {
        "bars": [_b("bars_top", u"تسليح علوي", u"STRUCTRA_BarsTop", False, X_HINT),
                 _b("bars_bottom", u"تسليح سفلي", u"STRUCTRA_BarsBottom", True, X_HINT)],
        "ties": ("stirrup_dia", u"قطر الكانة (مم)", "stirrup_space", u"مسافة الكانات (سم)",
                 u"STRUCTRA_Ties"),
    },
    "mieda": {
        "bars": [_b("bars_top", u"تسليح علوي", u"STRUCTRA_BarsTop", False, X_HINT),
                 _b("bars_bottom", u"تسليح سفلي", u"STRUCTRA_BarsBottom", True, X_HINT)],
        "ties": ("stirrup_dia", u"قطر الكانة (مم)", "stirrup_space", u"مسافة الكانات (سم)",
                 u"STRUCTRA_Ties"),
    },
    "cantilever": {
        "bars": [_b("bars_top", u"تسليح علوي (رئيسي)", u"STRUCTRA_BarsTop", True, X_HINT),
                 _b("bars_bottom", u"تسليح سفلي", u"STRUCTRA_BarsBottom", False, X_HINT),
                 _b("bars_dist", u"توزيع علوي", u"STRUCTRA_BarsDist", False, M_HINT)],
        "ties": ("stirrup_dia", u"قطر الكانة (مم)", "stirrup_space", u"مسافة الكانات (سم)",
                 u"STRUCTRA_Ties"),
    },
    "stairs": {
        "bars": [_b("bars_main", u"حديد رئيسي (سفلي)", u"STRUCTRA_BarsMain", True, M_HINT),
                 _b("bars_dist", u"حديد توزيع", u"STRUCTRA_BarsDist", True, M_HINT)],
        "ties": None,
    },
    "wall_retaining": {
        "bars": [_b("bars_vertical", u"رأسي (الوش الأمامي)", u"STRUCTRA_BarsX", True, M_HINT),
                 _b("bars_horizontal", u"أفقي (الوش الأمامي)", u"STRUCTRA_BarsY", True, M_HINT)],
        "ties": ("tie_dia", u"قطر الرابطة (مم)", "tie_space", u"مسافة الروابط (سم)",
                 u"STRUCTRA_Ties"),
    },
}

_SLAB = {
    "bars": [_b("bars_x", u"سفلي — اتجاه X", u"STRUCTRA_BarsX", True, M_HINT),
             _b("bars_y", u"سفلي — اتجاه Y", u"STRUCTRA_BarsY", True, M_HINT),
             _b("bars_top_x", u"علوي — اتجاه X", u"STRUCTRA_BarsTopX", False, M_HINT),
             _b("bars_top_y", u"علوي — اتجاه Y", u"STRUCTRA_BarsTopY", False, M_HINT)],
    "ties": None,
}
for _k in ("slab_solid", "slab_flat", "slab_hollow", "footings", "footings_combined", "raft"):
    LAYOUT[_k] = _SLAB

REBAR_ENGINES = set(LAYOUT.keys())

from structra import defaults as _defs


def _fcu_default():
    try:
        return _defs.get("concrete", "fcu_default_n_mm2")
    except Exception:
        return None


def _cover_default_cm():
    try:
        mm = _defs.cover_mm(_fcu_default())
        if mm is None:
            return None
        return round(mm / 10.0, 1)
    except Exception:
        return None


FCU_FIELD = {"key": "fcu_n_mm2", "label": u"مقاومة الخرسانة fcu (N/mm²)", "kind": "number",
             "default": None, "hint": u"متعبي من STRUCTRA_config.json — عدّله لمشروعك"}
COVER_FIELD = {"key": "cover_override_mm", "label": u"الغطاء (سم)", "kind": "number",
               "unit": "cm", "default": None,
               "hint": u"متعبي من جدول التعرض في STRUCTRA_config.json"}
HOOKS_FIELD = {"key": "add_hooks", "label": u"جنش؟", "kind": "bool", "default": False,
               "hint": u"مقفول = مفيش جنش في الرسم (الافتراضي)"}


def fields(engine):
    """حقول الفورم لنوع العنصر: fcu + غطاء + تسليح + كانات + جنش."""
    lay = LAYOUT.get(engine) or {}
    fcu_f = dict(FCU_FIELD)
    fcu_f["default"] = _fcu_default()
    fcu_f["default_fn"] = _fcu_default
    cov_f = dict(COVER_FIELD)
    cov_f["default"] = _cover_default_cm()
    cov_f["default_fn"] = _cover_default_cm
    out = [fcu_f, cov_f]
    out.extend(lay.get("bars") or [])
    t = lay.get("ties")
    if t:
        out.append({"key": t[0], "label": t[1], "kind": "number", "default": None,
                    "hint": u"مم — مثال: 8"})
        out.append({"key": t[2], "label": t[3], "kind": "number", "default": None,
                    "hint": u"سم — مثال: 15"})
    out.append(HOOKS_FIELD)
    return out


def advanced_defaults():
    """القيم المتقدمة من STRUCTRA_config.json (ملف واحد لكل الثوابت)."""
    try:
        from structra import defaults as _defs
        out = _defs.rebar_overrides()
    except Exception:
        out = {}
    #  توافق خلفي: ملف الإعدادات القديم لو موجود
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))), "STRUCTRA_rebar.json")
    try:
        if os.path.exists(p):
            import json
            d = json.loads(open(p, encoding="utf-8").read())
            for k in ("exposure_class", "steel_type", "ld_mm", "hook_extension_s_mm",
                      "bar_surface", "fire_rating_h"):
                if k in d and d[k] not in (None, u""):
                    out[k] = d[k]
    except Exception as _ex:
        swallowed(u"rebar.py:242", _ex)
    return out


def _clear_mm(el):
    """الطول الصافي للعنصر بالمليمتر (من الهندسة لو متاحة)."""
    try:
        from structra import takeoff
        g = takeoff.geometry(el)
        for k in ("clear_mm", "length_mm", "len_mm"):
            if g.get(k):
                return float(g[k])
        for k in ("dims",):
            d = g.get(k) or {}
            if d.get("L"):
                return float(d["L"])
    except Exception:
        pass
    try:
        bb = el.get_BoundingBox(None)
        if bb is not None:
            return max(abs(bb.Max.X - bb.Min.X), abs(bb.Max.Y - bb.Min.Y), abs(bb.Max.Z - bb.Min.Z)) * MM_PER_FT
    except Exception:
        pass
    return None


def segments_preview_all(values, els, engine):
    """معاينة كل حقول المسافات قبل التنفيذ: (سطور, أخطاء)."""
    lines, errors = [], []
    lay = LAYOUT.get(engine) or {}
    fields = [(f["key"], f["label"]) for f in (lay.get("bars") or [])]
    t = lay.get("ties")
    if t:
        fields.append((t[2], t[1].replace(u" (مم)", u"")))
    for key, label in fields:
        raw = u"%s" % (values.get(key) if values.get(key) is not None else u"",)
        if u"@" not in raw:
            continue
        clear = _clear_mm(els[0]) if els else None
        seg, ok = segments_preview(raw, clear, label)
        lines.extend(seg)
        if not ok:
            errors.extend([u"%s: %s" % (label, x) for x in seg])
    return lines, errors


def apply(doc, els, engine, values, log=None):
    """يحوّل قيم الفورم لصيغة قياسية ويكتبها على العناصر في بارامترات STRUCTRA.

    بيرجع (خطوط تقرير, أخطاء, overrides للمحرك).
    """
    from structra import params as _p
    lines, errors, over = [], [], {}
    lay = LAYOUT.get(engine) or {}
    spec_text = {}
    specs = {}
    from structra import validate as _val
    for f in lay.get("bars") or []:
        raw = values.get(f["key"])
        raw_txt = u"%s" % (raw if raw is not None else u"",)
        if u"@" in raw_txt:
            #  صيغة مسافة@طول: العدد بيتحسب من طول كل عنصر
            per_el = []
            for el in (els or [])[:50]:
                clear = _clear_mm(el)
                r = parse_segments(raw_txt, clear)
                if r["errors"]:
                    errors.extend([u"%s: %s" % (f["label"], e) for e in r["errors"]])
                    break
                if r["total_count"]:
                    per_el.append(r["total_count"])
            if per_el:
                dia = None
                m = re.search(r"T\s*(\d{1,2})", raw_txt.upper())
                if m:
                    dia = float(m.group(1))
                sp = {"dia_mm": dia, "count": max(per_el),
                      "spacing_mm": parse_segments(raw_txt, _clear_mm(els[0]) if els else None)["segments"][0]["spacing_mm"]
                      if parse_segments(raw_txt, _clear_mm(els[0]) if els else None)["segments"] else None}
                specs[f["key"]] = sp
                spec_text[f["param"]] = text_of(sp)
                lines.append(u"- %s: %s (من صيغة المسافات: حتى %d سيخ في العنصر)"
                             % (f["label"], label_of(sp), max(per_el)))
                continue
        sp, errs = _val.bars(raw, f["label"], required=bool(f.get("required")))
        errors.extend(errs)
        if sp:
            specs[f["key"]] = sp
            spec_text[f["param"]] = text_of(sp)
            lines.append(u"- %s: %s" % (f["label"], label_of(sp)))

    t = lay.get("ties")
    if t:
        dia = values.get(t[0])
        sp_cm = values.get(t[2])
        tie_txt, terr = _val.ties(dia, sp_cm, label=t[1].replace(u" (مم)", u""))
        errors.extend(terr)
        if tie_txt:
            spec_text[t[4]] = tie_txt
            lines.append(u"- %s: فاي %s كل %s سم" % (
                t[1].replace(u" (مم)", u""), _num(dia), _num(sp_cm)))

    cover, cerr = _val.cover_cm(values.get("cover_override_mm"))
    errors.extend(cerr)
    if cover is not None:
        spec_text["STRUCTRA_Cover"] = cover * 10.0  # سم -> مم
    fcu_v, ferr = _val.fcu(values.get("fcu_n_mm2"))
    errors.extend(ferr)
    if fcu_v is not None:
        spec_text["STRUCTRA_fcu"] = fcu_v

    hooks = bool(values.get("add_hooks"))
    adv = advanced_defaults()
    spec_text["STRUCTRA_Hooks"] = u"نعم" if hooks else u"لا"
    if hooks:
        s = adv.get("hook_extension_s_mm")
        if s:
            over["hook_extension_s_mm"] = float(s)
            lines.append(u"- الجنش: مطلوب، طوله %s مم" % (_num(s),))
        else:
            lines.append(u"- الجنش: مطلوب لكن طوله مش في الدليل — الرسم هيكون بدون جنش")
            over["hook_extension_s_mm"] = None
    else:
        over["hook_extension_s_mm"] = None

    for k, v in adv.items():
        if k == "hook_extension_s_mm":
            continue
        over[k] = v
    if adv:
        lines.append(u"- قيم متقدمة من STRUCTRA_rebar.json: " +
                     u"، ".join([u"%s=%s" % (k, adv[k]) for k in sorted(adv)]))

    if errors:
        return lines, errors, over

    if els:
        try:
            from Autodesk.Revit.DB import Transaction
            tr = Transaction(doc, u"STRUCTRA rebar input")
            tr.Start()
            try:
                missing = set()
                for el in els:
                    _done, miss = _p.write(el, spec_text)
                    missing.update(miss)
                tr.Commit()
                if missing:
                    lines.append(u"- تحذير: بارامترات مش موجودة: " + u"، ".join(sorted(missing)))
            except Exception:
                try:
                    tr.RollBack()
                except Exception as _ex:
                    swallowed(u"rebar.py:328", _ex)
                raise
        except Exception as ex:
            lines.append(u"- تحذير: مش قادر أكتب التسليح على العناصر (%s)" % (ex,))
    return lines, errors, over


# ---------------------------------------------------------------------------
#  القيم المحسوبة
# ---------------------------------------------------------------------------
def _mm(v):
    try:
        return float(v) * MM_PER_FT
    except Exception:
        return None


def bbox_mm(el):
    """(Lx, Ly, Lz) بالمم من الـbounding box."""
    try:
        bb = el.get_BoundingBox(None)
        if bb is None:
            return None
        mn, mx = bb.Min, bb.Max
        return (abs(_mm(mx.X - mn.X)), abs(_mm(mx.Y - mn.Y)), abs(_mm(mx.Z - mn.Z)))
    except Exception:
        return None


def _run_spread(engine, key, Lx, Ly, Lz):
    """(طول السيخ, الطول اللي بيتوزع عليه) بالمم لكل اتجاه."""
    span = max(Lx, Ly)
    across = min(Lx, Ly)
    if engine == "columns":
        return (Lz, Ly) if key.endswith("x") else (Lz, Lx)
    if engine in ("beams", "mieda"):
        if key in ("bars_top", "bars_bottom"):
            return (span, across)
        return (across, span)
    if engine == "cantilever":
        if key == "bars_dist":
            return (across, span)
        return (span, across)
    if engine == "stairs":
        if key == "bars_main":
            return (span, across)
        return (across, span)
    if engine == "wall_retaining":
        if key == "bars_vertical":
            return (Lz, span)
        return (span, Lz)
    # بلاطات وقواعد ولِبشة
    if key.endswith("x"):
        return (Lx, Ly)
    if key.endswith("y"):
        return (Ly, Lx)
    return (span, across)


def unit_weight(dia_mm):
    return (math.pi / 4.0) * (float(dia_mm) ** 2) / 1e6 * STEEL_DENSITY  # كجم/م


def _ld_row(ld):
    return u"- Ld: %s" % (
        (u"%s مم" % _num(ld)) if ld else
        u"ناقص — مش في الدليل (بيتقري من STRUCTRA_rebar.json لو عندك الرقم)")


def _columns_rows(values, Lx, Ly, Lz, hook_s, ld):
    """الأعمدة: اتجاهين — العدد على الوشين، والإجمالي بعد الأركان المشتركة."""
    sx, sy = parse(values.get("bars_x")), parse(values.get("bars_y"))
    if not (sx["ok"] and sy["ok"] and sx.get("count") and sy.get("count")):
        return [u"- التسليح الرأسي: ناقص (محتاج عدد وقطر في الاتجاهين)"]
    nx, ny = int(sx["count"]), int(sy["count"])
    dx, dy = sx["dia_mm"], sy["dia_mm"]
    hook = float(hook_s) if hook_s else 0.0
    lap = (1.70 * float(ld)) if ld else 0.0
    cut = Lz + 2.0 * hook + lap
    n_x_face = 2 * nx                      # وشي X (بقطر اتجاه X)
    n_y_face = 2 * (ny - 2)                # وشي Y من غير الأركان (بقطر اتجاه Y)
    total = n_x_face + n_y_face
    w = (n_x_face * (cut / 1000.0) * unit_weight(dx) +
         n_y_face * (cut / 1000.0) * unit_weight(dy))
    return [
        u"- اتجاه X: %d سيخ على الوشين (إجمالي %d) فاي %s" % (nx, n_x_face, _num(dx)),
        u"- اتجاه Y: %d سيخ على الوشين (إجمالي %d) فاي %s" % (ny, n_y_face, _num(dy)),
        u"- الإجمالي بعد الأركان المشتركة: %d سيخ × طول قطع %s مم = %s م — %s كجم%s" % (
            total, _num(cut), _num(total * cut / 1000.0), _num(w),
            (u" (فيه جنش %s مم)" % _num(hook) if hook else u" (بدون جنش)")),
        _ld_row(ld),
    ]


def derived_report(engine, els, values, over=None):
    """جدول القيم المحسوبة: عدد، طول، جنش، قطع، وزن — لكل اتجاه ولكل عنصر."""
    lay = LAYOUT.get(engine) or {}
    adv = advanced_defaults()
    over = over or {}
    hook_s = over.get("hook_extension_s_mm")
    ld = over.get("ld_mm")
    out = [u"", u"## القيم المحسوبة (مش مدخلة — محسوبة من الأبعاد والتسليح المكتوب)"]
    if not els:
        out.append(u"- مفيش عناصر محددة.")
        return u"\n".join(out)
    rows = []
    for el in els:
        dims = bbox_mm(el)
        name = u""
        try:
            for nm in (u"STRUCTRA_Mark", u"Mark", u"علامة"):
                p = el.LookupParameter(nm)
                if p is not None and p.HasValue and (p.AsString() or u"").strip():
                    name = (p.AsString() or u"").strip()
                    break
        except Exception as _ex:
            swallowed(u"rebar.py:444", _ex)
        name = name or u"(بدون علامة)"
        if dims is None:
            rows.append(u"- %s: الأبعاد مش متاحة — القيم المحسوبة ناقصة" % (name,))
            continue
        Lx, Ly, Lz = dims
        rows.append(u"**%s** — %s × %s × %s مم" % (name, _num(Lx), _num(Ly), _num(Lz)))
        if engine == "columns":
            rows.extend(_columns_rows(values, Lx, Ly, Lz, hook_s, ld))
            continue
        for f in lay.get("bars") or []:
            sp = parse(values.get(f["key"]))
            if not sp["ok"]:
                continue
            run, spread = _run_spread(engine, f["key"], Lx, Ly, Lz)
            if sp.get("count"):
                n = int(sp["count"])
            elif sp.get("spacing_mm"):
                n = int(spread / sp["spacing_mm"]) + 1
            else:
                n = None
            if n is None or not sp.get("dia_mm"):
                rows.append(u"- %s: ناقص (محتاج عدد أو مسافة + قطر)" % (f["label"],))
                continue
            hook = float(hook_s) if hook_s else 0.0
            lap = (1.70 * float(ld)) if ld else 0.0
            cut = run + 2.0 * hook + lap
            w = n * (cut / 1000.0) * unit_weight(sp["dia_mm"])
            rows.append(u"- %s: %d سيخ × طول قطع %s مم = %s م — %s كجم%s" % (
                f["label"], n, _num(cut), _num(n * cut / 1000.0), _num(w),
                (u" (فيه جنش %s مم)" % _num(hook) if hook else u" (بدون جنش)")))
        rows.append(_ld_row(ld))
        rows.append(u"")
    out.extend(rows)
    return u"\n".join(out)
