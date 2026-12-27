# -*- coding: utf-8 -*-
"""ملف المواصفات: عقد بين أي وكيل AI (أو إنسان) والإضافة.

الإضافة هي المنفّذ: بتقرا الملف، تتحقق منه بنفس قواعد الفورم، تنفّذ في ريفيت،
وتكتب ملف نتيجة فيه اللي اتبنى واللي اتخطى وليه والكميات وصفوف BBS.
"""
import io
import json
import os
import time

from structra import validate as _val
from structra import rebar as _rb

VERSION = 1

TYPES = {
    u"column": "columns",
    u"beam": "beams",
    u"mieda": "mieda",
    u"cantilever": "cantilever",
    u"slab": "slab_solid",
    u"slab_flat": "slab_flat",
    u"slab_hollow": "slab_hollow",
    u"footing": "footings",
    u"footing_combined": "footings_combined",
    u"raft": "raft",
    u"stairs": "stairs",
    u"wall": "wall_retaining",
}

#  الحقول المطلوبة لكل نوع: (مفتاح القيم، العنوان، إلزامي)
#  (مفتاح في ملف JSON, مفتاح الفورم, العنوان, إلزامي)
BAR_FIELDS = {
    u"column": [("x", "bars_x", u"تسليح اتجاه X", True),
                ("y", "bars_y", u"تسليح اتجاه Y", True)],
    u"beam": [("top", "bars_top", u"تسليح علوي", False),
              ("bottom", "bars_bottom", u"تسليح سفلي", True)],
    u"mieda": [("top", "bars_top", u"تسليح علوي", False),
               ("bottom", "bars_bottom", u"تسليح سفلي", True)],
    u"cantilever": [("top", "bars_top", u"تسليح علوي", True),
                    ("bottom", "bars_bottom", u"تسليح سفلي", False)],
    u"slab": [("x", "bars_x", u"سفلي X", True), ("y", "bars_y", u"سفلي Y", True),
              ("top_x", "bars_top_x", u"علوي X", False),
              ("top_y", "bars_top_y", u"علوي Y", False)],
    u"footing": [("x", "bars_x", u"سفلي X", True), ("y", "bars_y", u"سفلي Y", True)],
    u"stairs": [("main", "bars_main", u"رئيسي", True),
                ("dist", "bars_dist", u"توزيع", True)],
    u"wall": [("vertical", "bars_vertical", u"رأسي", True),
              ("horizontal", "bars_horizontal", u"أفقي", True)],
}
for _k in (u"slab_flat", u"slab_hollow", u"raft", u"footing_combined"):
    BAR_FIELDS.setdefault(_k, BAR_FIELDS[u"slab"])


def _s(v):
    return u"%s" % (v if v is not None else u"",)


def load(path):
    with io.open(path, encoding="utf-8") as f:
        return json.loads(f.read())


def save(path, data):
    d = os.path.dirname(os.path.abspath(path))
    if d and not os.path.isdir(d):
        try:
            os.makedirs(d)
        except Exception:
            pass
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=2))
    return path


def validate(data):
    """(مواصفة منظّمة, أخطاء) — نفس قواعد الفورم بالحرف."""
    errors = []
    if not isinstance(data, dict):
        return None, [u"الملف لازم يكون كائن JSON"]
    if int(data.get("version") or 0) != VERSION:
        errors.append(u"version لازم تكون %d" % (VERSION,))
    els = data.get("elements")
    if not isinstance(els, list) or not els:
        errors.append(u"elements: لازم قائمة فيها عنصر واحد على الأقل")
        return None, errors
    out = {"version": VERSION, "project": data.get("project") or {},
           "elements": []}
    seen = set()
    for i, e in enumerate(els):
        where = u"عنصر %d" % (i + 1,)
        if not isinstance(e, dict):
            errors.append(u"%s: لازم يكون كائن" % (where,))
            continue
        eid = _s(e.get("id")).strip()
        if not eid:
            errors.append(u"%s: id مطلوب" % (where,))
            continue
        if eid in seen:
            errors.append(u"%s: id «%s» مكرر" % (where, eid))
        seen.add(eid)
        typ = _s(e.get("type")).strip()
        if typ not in TYPES:
            errors.append(u"%s (%s): type لازم يكون واحد من: %s"
                          % (where, eid, u"، ".join(sorted(TYPES))))
            continue
        item = {"id": eid, "type": typ, "engine": TYPES[typ],
                "level": _s(e.get("level")).strip(),
                "grid": e.get("grid") or {},
                "geometry": e.get("geometry") or {},
                "values": {}}
        bars = e.get("bars") or {}
        if not isinstance(bars, dict):
            errors.append(u"%s (%s): bars لازم كائن {اسم: نص}" % (where, eid))
            bars = {}
        for skey, fkey, label, required in BAR_FIELDS.get(typ, []):
            sp, errs = _val.bars(bars.get(skey), u"%s: %s" % (eid, label),
                                 required=required)
            for x in errs:
                errors.append(u"%s (%s): %s" % (where, eid, x))
            if sp:
                item["values"][fkey] = _rb.text_of(sp)
                item.setdefault("specs", {})[fkey] = sp
        ties = e.get("ties") or {}
        if ties:
            t_txt, terr = _val.ties(ties.get("dia"), ties.get("spacing_cm"),
                                    label=u"%s: الكانات" % (eid,))
            for x in terr:
                errors.append(u"%s (%s): %s" % (where, eid, x))
            if t_txt:
                item["values"]["tie_dia"] = ties.get("dia")
                item["values"]["tie_space"] = ties.get("spacing_cm")
        f, ferr = _val.fcu(e.get("fcu"))
        for x in ferr:
            errors.append(u"%s (%s): %s" % (where, eid, x))
        if f is not None:
            item["values"]["fcu_n_mm2"] = f
        c, cerr = _val.cover_cm(e.get("cover_cm"))
        for x in cerr:
            errors.append(u"%s (%s): %s" % (where, eid, x))
        if c is not None:
            item["values"]["cover_override_mm"] = c
        item["values"]["add_hooks"] = bool(e.get("hooks"))
        code = _s((data.get("project") or {}).get("code") or u"ECP").upper()
        if code not in (u"ECP", u"SBC"):
            errors.append(u"project.code لازم ECP أو SBC (جاي: %s)" % (code,))
        item["code"] = code
        out["elements"].append(item)
    return out, errors


def result_path(spec_path):
    base = os.path.splitext(os.path.abspath(spec_path))[0]
    return base + u".result.json"


def result(spec_path, spec, built, skipped, quantities, bbs, errors=None,
           extra=None):
    data = {
        "version": VERSION,
        "spec": os.path.abspath(spec_path),
        "finished": time.strftime("%Y-%m-%d %H:%M:%S"),
        "project": (spec or {}).get("project") or {},
        "built": built,
        "skipped": skipped,
        "quantities": quantities or {},
        "bbs": bbs or [],
        "errors": errors or [],
    }
    if extra:
        data.update(extra)
    return data
