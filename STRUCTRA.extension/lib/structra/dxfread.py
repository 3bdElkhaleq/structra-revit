# -*- coding: utf-8 -*-
"""قارئ DXF مبسّط (ASCII) — من غير أي مكتبة خارجية.

بيقرا: LAYER من الجداول، وBLOCKS، وLINE / LWPOLYLINE / POLYLINE / CIRCLE / ARC /
TEXT / MTEXT / INSERT / HATCH من ENTITIES. بيرجع قائمة عناصر بإحداثيات بالمليمتر
ولكل عنصر اللاير بتاعه — التصنيف بيحصل بعد كده في cadmap.
"""
import io

_ENT = ("LINE", "LWPOLYLINE", "POLYLINE", "VERTEX", "SEQEND", "CIRCLE", "ARC",
        "TEXT", "MTEXT", "INSERT", "HATCH", "POINT", "DIMENSION", "SOLID")


def read_pairs(text):
    lines = text.splitlines()
    out = []
    i = 0
    while i + 1 < len(lines):
        code = lines[i].strip()
        val = lines[i + 1].rstrip("\n")
        i += 2
        try:
            c = int(code)
        except Exception:
            continue
        out.append((c, val))
    return out


def read_file(path):
    with io.open(path, "r", encoding="utf-8", errors="replace") as f:
        return read_pairs(f.read())


def parse(pairs):
    """(layers, blocks, entities) — كله بإحداثيات الرسم زي ما هي."""
    layers = []
    blocks = {}
    entities = []
    section = None
    cur_ent = None
    cur_block = None
    poly_pts = []
    in_poly = False

    def flush():
        nonlocal cur_ent, poly_pts, in_poly
        if cur_ent is not None:
            if cur_ent["type"] in ("POLYLINE", "LWPOLYLINE") and poly_pts:
                cur_ent["pts"] = list(poly_pts)
            if cur_block is not None:
                cur_block["entities"].append(cur_ent)
            else:
                entities.append(cur_ent)
        cur_ent = None
        poly_pts = []
        in_poly = False

    i = 0
    while i < len(pairs):
        code, val = pairs[i]
        v = val.strip()
        if code == 0 and v == "SECTION":
            if i + 1 < len(pairs) and pairs[i + 1][0] == 2:
                section = pairs[i + 1][1].strip()
                i += 2
                continue
        elif code == 0 and v == "ENDSEC":
            flush()
            section = None
        elif code == 0 and v == "BLOCK":
            flush()
            name = u""
            j = i + 1
            while j < len(pairs) and pairs[j][0] != 0:
                if pairs[j][0] == 2:
                    name = pairs[j][1].strip()
                j += 1
            cur_block = {"name": name, "entities": []}
            blocks[name] = cur_block
            i = j
            continue
        elif code == 0 and v == "ENDBLK":
            flush()
            cur_block = None
        elif code == 0 and v in _ENT:
            flush()
            cur_ent = {"type": v, "layer": u"", "pts": [], "text": u"",
                       "block": u"", "insert": None, "radius": None,
                       "start_angle": None, "end_angle": None}
            in_poly = v in ("POLYLINE", "LWPOLYLINE")
        elif cur_ent is not None:
            if code == 8:
                cur_ent["layer"] = v
            elif code == 10:
                cur_ent.setdefault("_x", float(_f(v)))
            elif code == 20:
                cur_ent.setdefault("_y", float(_f(v)))
            elif code == 11:
                cur_ent["_x2"] = float(_f(v))
            elif code == 21:
                cur_ent["_y2"] = float(_f(v))
            elif code == 40:
                cur_ent["radius"] = float(_f(v))
            elif code == 50:
                cur_ent["start_angle"] = float(_f(v))
            elif code == 51:
                cur_ent["end_angle"] = float(_f(v))
            elif code == 1:
                cur_ent["text"] = (cur_ent.get("text") or u"") + v
            elif code == 3:
                cur_ent["text"] = (cur_ent.get("text") or u"") + v
            elif code == 2:
                if cur_ent["type"] == "INSERT":
                    cur_ent["block"] = v
                else:
                    cur_ent["_name"] = v
            elif code in (41, 42) and cur_ent["type"] == "INSERT":
                cur_ent.setdefault("_scale", []).append(float(_f(v)))
            elif code == 50 and cur_ent["type"] == "INSERT":
                cur_ent["_rot"] = float(_f(v))
            elif code == 70 and cur_ent["type"] in ("LWPOLYLINE", "POLYLINE"):
                #  بت ١ = الشكل مقفول
                try:
                    cur_ent["closed"] = bool(int(float(v)) & 1)
                except Exception:
                    pass
        #  نقاط الـpolyline
        if cur_ent is not None and in_poly:
            if code == 10:
                poly_pts.append([float(_f(v)), 0.0])
            elif code == 20 and poly_pts:
                poly_pts[-1][1] = float(_f(v))
        i += 1
    flush()

    #  نحوّل كل عنصر لشكل موحّد بالمليمتر
    out = []
    for e in entities:
        r = _normalize(e, blocks)
        if r:
            out.append(r)
    return layers, blocks, out


def _f(v):
    try:
        return float(v)
    except Exception:
        return 0.0


def _normalize(e, blocks, depth=0):
    t = e["type"]
    base = {"type": t, "layer": e.get("layer") or u"", "text": e.get("text") or u""}
    if t == "LINE":
        if "_x" not in e or "_x2" not in e:
            return None
        base["pts"] = [[e["_x"], e.get("_y", 0.0)], [e["_x2"], e.get("_y2", 0.0)]]
        return base
    if t in ("LWPOLYLINE", "POLYLINE"):
        pts = e.get("pts") or []
        if len(pts) < 2:
            return None
        base["pts"] = [list(p) for p in pts]
        base["closed"] = bool(e.get("closed"))
        return base
    if t == "CIRCLE":
        if "_x" not in e:
            return None
        r = e.get("radius") or 0.0
        base["pts"] = [[e["_x"] - r, e.get("_y", 0.0) - r],
                       [e["_x"] + r, e.get("_y", 0.0) + r]]
        base["circle"] = True
        return base
    if t == "ARC":
        if "_x" not in e:
            return None
        r = e.get("radius") or 0.0
        base["pts"] = [[e["_x"] - r, e.get("_y", 0.0) - r],
                       [e["_x"] + r, e.get("_y", 0.0) + r]]
        return base
    if t in ("TEXT", "MTEXT"):
        if "_x" not in e:
            return None
        base["pts"] = [[e["_x"], e.get("_y", 0.0)]]
        base["text"] = e.get("text") or u""
        return base
    if t == "INSERT":
        name = e.get("block") or u""
        b = blocks.get(name)
        base["block"] = name
        if "_x" not in e:
            return None
        base["pts"] = [[e["_x"], e.get("_y", 0.0)]]
        if b and depth < 2:
            sub = []
            for se in b["entities"]:
                n = _normalize(se, blocks, depth + 1)
                if n:
                    n["pts"] = [[p[0] + e["_x"], p[1] + e.get("_y", 0.0)] for p in n["pts"]]
                    sub.append(n)
            base["sub"] = sub
            xs = [p[0] for s in sub for p in s["pts"]]
            ys = [p[1] for s in sub for p in s["pts"]]
            if xs:
                base["bbox"] = [min(xs), min(ys), max(xs), max(ys)]
        return base
    if t == "HATCH":
        if "_x" in e:
            base["pts"] = [[e["_x"], e.get("_y", 0.0)]]
        return base
    return None


def bbox(ent):
    pts = []
    for p in ent.get("pts") or []:
        pts.append(p)
    for s in ent.get("sub") or []:
        pts.extend(s.get("pts") or [])
    if not pts:
        return None
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))
