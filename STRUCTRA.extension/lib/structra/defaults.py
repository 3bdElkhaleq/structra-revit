# -*- coding: utf-8 -*-
"""ثوابت STRUCTRA من ملف واحد: STRUCTRA_config.json في جذر الإضافة.

كل قيمة ليها افتراضي مبني على دليل التفاصيل الإنشائية، والملف بيغلبها.
الفورم بيفتح بالقيم دي عشان المهندس يكتب التسليح بس.
"""
import io
import json
import os

_CACHE = {"data": None, "path": None, "mtime": None}

BUILTIN = {
    "concrete": {"fcu_default_n_mm2": 25, "exposure_class": "II", "fire_rating_h": None},
    "cover_mm": {"I": {"le25": 25, "gt25": 20}, "II": {"le25": 30, "gt25": 25},
                 "III": {"le25": 35, "gt25": 30}, "IV": {"le25": 45, "gt25": 40}},
    "steel": {"type": "hss", "surface": "ribbed", "ld_mm": None,
              "hook_extension_s_mm": None, "lap_factor_ribbed": 1.70,
              "lap_min_ribbed_mm": 200, "lap_factor_plain": 1.50,
              "lap_min_plain_mm": 150},
    "detailing": {"min_long_dia_mm": 12, "max_long_spacing_mm": 300,
                  "tie_dia_min_mm": 8, "tie_spacing_factor": 15,
                  "tie_spacing_max_mm": 300, "bend_factor_mild": 4,
                  "bend_factor_hss_le25": 6, "bend_factor_hss_gt25": 8},
    "drawings": {"sheet_size": "A1", "scale": 50, "detail_scale": 20,
                 "dimension_unit": "cm", "level_unit": "m", "pdf_folder": "",
                 "export_pdf": True},
    "units": {"length": "cm", "level": "m"},
}


def config_path():
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(os.path.dirname(here))
    return os.path.join(root, "STRUCTRA_config.json")


def _merge(base, extra):
    out = dict(base)
    for k, v in (extra or {}).items():
        if k.startswith("_"):
            continue
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load():
    p = config_path()
    try:
        mt = os.path.getmtime(p)
    except Exception:
        mt = None
    if _CACHE["data"] is not None and _CACHE["path"] == p and _CACHE["mtime"] == mt:
        return _CACHE["data"]
    data = BUILTIN
    try:
        if os.path.exists(p):
            raw = json.loads(open(p, encoding="utf-8").read())
            data = _merge(BUILTIN, raw)
    except Exception:
        data = BUILTIN
    _CACHE.update(data=data, path=p, mtime=mt)
    return data


def save(data, path=None):
    """يحفظ الإعدادات في STRUCTRA_config.json (نفس الملف اللي بيتقرا)."""
    p = path or config_path()
    try:
        cur = {}
        if os.path.exists(p):
            cur = json.loads(io.open(p, encoding="utf-8").read())
        for k, v in (data or {}).items():
            if isinstance(v, dict) and isinstance(cur.get(k), dict):
                cur[k].update(v)
            else:
                cur[k] = v
        io.open(p, "w", encoding="utf-8").write(
            json.dumps(cur, ensure_ascii=False, indent=2, sort_keys=True))
        return p
    except Exception:
        return None


def get(section, key, default=None):
    try:
        return load().get(section, {}).get(key, default)
    except Exception:
        return default


def cover_mm(fcu=None, exposure=None):
    """الغطاء من جدول 4-13 حسب قسم التعرض وfcu."""
    exp = exposure or get("concrete", "exposure_class", "II")
    try:
        f = float(fcu) if fcu not in (None, u"") else None
    except Exception:
        f = None
    gt25 = bool(f is not None and f > 25)
    row = (load().get("cover_mm") or {}).get(exp) or {}
    try:
        return float(row.get("gt25" if gt25 else "le25"))
    except Exception:
        return None


def rebar_overrides():
    """القيم اللي بتتبعت للمحركات (بتغلب CONFIG)."""
    st = load().get("steel") or {}
    co = load().get("concrete") or {}
    de = load().get("detailing") or {}
    out = {}
    for k, v in (("exposure_class", co.get("exposure_class")),
                 ("fire_rating_h", co.get("fire_rating_h")),
                 ("steel_type", st.get("type")),
                 ("bar_surface", st.get("surface")),
                 ("ld_mm", st.get("ld_mm")),
                 ("hook_extension_s_mm", st.get("hook_extension_s_mm")),
                 ("lap_factor_ribbed", st.get("lap_factor_ribbed")),
                 ("lap_min_ribbed_mm", st.get("lap_min_ribbed_mm")),
                 ("lap_factor_plain", st.get("lap_factor_plain")),
                 ("lap_min_plain_mm", st.get("lap_min_plain_mm")),
                 ("min_long_dia_mm", de.get("min_long_dia_mm")),
                 ("max_long_spacing_mm", de.get("max_long_spacing_mm")),
                 ("tie_dia_min_mm", de.get("tie_dia_min_mm")),
                 ("tie_spacing_max_mm", de.get("tie_spacing_max_mm")),
                 ("tie_spacing_factor", de.get("tie_spacing_factor")),
                 ("bend_factor_mild", de.get("bend_factor_mild")),
                 ("bend_factor_hss_le25", de.get("bend_factor_hss_le25")),
                 ("bend_factor_hss_gt25", de.get("bend_factor_hss_gt25"))):
        if v not in (None, u""):
            out[k] = v
    return out
