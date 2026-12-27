# -*- coding: utf-8 -*-
"""خريطة لايرات الرسم: تصنيف كل لاير لفئة، مع خريطة محفوظة لكل مكتب.

الترتيب: الخريطة المحفوظة → قواعد الكلمات → (اختياري) موديل → unknown.
كل تصنيف بيرجع معاه مصدره، والتقرير بيقول أي مصدر اشتغل.
"""
import io
import json
import os

from structra import ai

CATEGORIES = ["column", "beam", "slab", "footing", "wall", "stairs", "grid",
              "level", "rebar", "text", "hatch"]

AR = {
    "column": u"أعمدة", "beam": u"كمرات", "slab": u"بلاطات", "footing": u"قواعد",
    "wall": u"حوائط", "stairs": u"سلالم", "grid": u"محاور", "level": u"مناسيب",
    "rebar": u"حديد", "text": u"نصوص", "hatch": u"تهشير", "unknown": u"غير معروف",
}

DEFAULT_MAP = {
    "s-col": "column", "s-cols": "column", "col": "column", "column": "column",
    "s-beam": "beam", "s-beams": "beam", "beam": "beam",
    "s-slab": "slab", "s-slab": "slab", "slab": "slab", "floor": "slab",
    "s-fnd": "footing", "s-found": "footing", "footing": "footing",
    "s-wall": "wall", "wall": "wall", "a-wall": "wall",
    "s-stair": "stairs", "stair": "stairs",
    "s-grid": "grid", "grid": "grid", "axis": "grid",
    "s-level": "level", "level": "level",
    "s-rebar": "rebar", "rebar": "rebar",
    "s-text": "text", "text": "text", "txt": "text",
    "s-hatch": "hatch", "hatch": "hatch",
    "s-opening": "opening", "opening": "opening", "openings": "opening",
    #  كلمات عربية شائعة في رسومات المكاتب المصرية
    u"أعمدة": "column", u"اعمده": "column", u"كمرات": "beam", u"كمرة": "beam",
    u"بلاطات": "slab", u"بلاطة": "slab", u"قواعد": "footing", u"قاعدة": "footing",
    u"حوائط": "wall", u"حائط": "wall", u"سلالم": "stairs", u"سلم": "stairs",
    u"محاور": "grid", u"مناسيب": "level", u"فتحات": "opening", u"فتحة": "opening",
    u"حديد": "rebar",
}


def map_path():
    try:
        from structra import defaults
        root = os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))))
        return os.path.join(root, "STRUCTRA_cad_map.json")
    except Exception:
        return u"STRUCTRA_cad_map.json"


def load_map(path=None):
    """{اسم لاير (lower): فئة} — خريطة المكتب المحفوظة."""
    p = path or map_path()
    out = {}
    try:
        if os.path.exists(p):
            d = json.loads(io.open(p, encoding="utf-8").read())
            for k, v in (d.get("layers") or {}).items():
                if v in CATEGORIES:
                    out[(u"%s" % (k,)).strip().lower()] = v
    except Exception:
        pass
    return out


def save_map(mapping, path=None, office=None):
    p = path or map_path()
    data = {"office": office or u"", "layers": dict(mapping)}
    d = os.path.dirname(os.path.abspath(p))
    if d and not os.path.isdir(d):
        try:
            os.makedirs(d)
        except Exception:
            pass
    io.open(p, "w", encoding="utf-8").write(
        json.dumps(data, ensure_ascii=False, indent=2))
    return p


def classify(layer, mapping=None, use_model=True):
    """(فئة, المصدر, الثقة). المصدر: saved / default / keyword / model / unknown."""
    name = (u"%s" % (layer or u"",)).strip().lower()
    mp = mapping if mapping is not None else load_map()
    if name in mp:
        return mp[name], "saved", 1.0
    if name in DEFAULT_MAP:
        return DEFAULT_MAP[name], "default", 0.95
    for k, v in DEFAULT_MAP.items():
        if k and k in name:
            return v, "keyword", 0.8
    if use_model and ai.enabled():
        cat, path, conf = ai.classify_layer(name)
        if cat in CATEGORIES:
            return cat, "model", conf
    return "unknown", "unknown", 0.0


def build(layers, mapping=None, use_model=True):
    """{لاير: (فئة, مصدر)} لكل لايرات الرسم."""
    mp = mapping if mapping is not None else load_map()
    out = {}
    for l in layers:
        out[l] = classify(l, mp, use_model)
    return out


def report_rows(mapping, counts=None):
    """صفوف تقرير: لاير، فئة، مصدر، عدد العناصر."""
    rows = []
    for layer in sorted(mapping):
        cat, src = mapping[layer][0], mapping[layer][1]
        n = (counts or {}).get(layer, 0)
        rows.append([layer, AR.get(cat, cat), src, u"%d" % (n,)])
    return rows
