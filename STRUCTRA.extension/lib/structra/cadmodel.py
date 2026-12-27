# -*- coding: utf-8 -*-
"""استخراج العناصر من رسم DXF مصنّف: أعمدة، حوائط، محاور، مناسيب.

كل استخراج بيرجع عناصره + اللي اتخطى وليه، عشان التقرير يقول للمهندس
يصلّح الرسم أو الخريطة بدل التخمين.
"""
import math

from structra import dxfread

BEAM_MIN_MM = 200.0      #  أقل عرض كمرة
BEAM_MAX_MM = 1200.0     #  أكبر عرض كمرة
BEAM_RATIO = 3.0         #  الطول/العرض: أقل من كده يبقى مش كمرة
SLAB_MIN_AREA_M2 = 1.0   #  أقل مساحة بلاطة
FOOT_MIN_MM = 800.0      #  أقل بعد قاعدة
FOOT_MAX_MM = 5000.0     #  أكبر بعد قاعدة
FOOT_RATIO = 2.5         #  القاعدة شبه مربعة
STAIR_MIN_W_MM = 900.0   #  أقل عرض سلم
OPEN_MIN_MM = 300.0      #  أقل فتحة
OPEN_MAX_MM = 4000.0     #  أكبر فتحة
PLAN_GAP_MM = 3000.0     #  المسافة اللي تفصل لوحتين فوق بعض

COL_MIN_MM = 150.0
COL_MAX_MM = 1500.0
WALL_MIN_MM = 80.0
WALL_MAX_MM = 600.0
GRID_MIN_MM = 2000.0
PARALLEL_DEG = 1.0
TEXT_NEAR_MM = 1500.0


def _dist(a, b):
    return math.hypot(b[0] - a[0], b[1] - a[1])


def _angle(a, b):
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180.0


def _bbox(ent):
    return dxfread.bbox(ent)


def _poly_points(e):
    """نقاط الشكل المقفول (LWPOLYLINE/POLYLINE مقفول) أو None."""
    pts = e.get("pts") or []
    if len(pts) < 3:
        return None
    if e.get("closed") is None:
        #  DXF: لو أول نقطة = آخر نقطة يبقى مقفول
        if _dist(pts[0], pts[-1]) < 1.0:
            return pts[:-1]
        return None
    return pts[:-1] if e.get("closed") and _dist(pts[0], pts[-1]) < 1.0 else (pts if e.get("closed") else None)


def _area_mm2(pts):
    a = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        a += x1 * y2 - x2 * y1
    return abs(a) / 2.0


def _closed_boxes(entities, cats, cat):
    """كل الأشكال المقفولة على لاير فئة معينة: (e, pts, w, h, cx, cy)."""
    out = []
    for e in entities:
        if cats.get(e["layer"], ("unknown",))[0] != cat:
            continue
        pts = _poly_points(e)
        if not pts:
            continue
        bb = _bbox(e)
        if bb is None:
            continue
        out.append((e, pts, bb[2] - bb[0], bb[3] - bb[1],
                    (bb[0] + bb[2]) / 2.0, (bb[1] + bb[3]) / 2.0))
    return out


def beams(entities, cats):
    """كمرات: مستطيل طويل رفيع على لاير الكمرات، أو خطين متوازيين بعرض كمرة."""
    out, skipped = [], []
    for e, pts, w, h, cx, cy in _closed_boxes(entities, cats, "beam"):
        long_side, short_side = max(w, h), min(w, h)
        if short_side < BEAM_MIN_MM or short_side > BEAM_MAX_MM:
            skipped.append((e["layer"], u"عرض كمرة مش منطقي %d مم" % (short_side,)))
            continue
        if short_side > 0 and long_side / short_side < BEAM_RATIO:
            skipped.append((e["layer"], u"مستطيل مش طويل (%d×%d) — يمكن بلاطة" % (w, h)))
            continue
        horizontal = w >= h
        out.append({"p1": (min(p[0] for p in pts), cy) if horizontal else (cx, min(p[1] for p in pts)),
                    "p2": (max(p[0] for p in pts), cy) if horizontal else (cx, max(p[1] for p in pts)),
                    "width": short_side, "layer": e["layer"], "src": "rect"})
    pairs, sk = _line_pairs(entities, cats, "beam", BEAM_MIN_MM, BEAM_MAX_MM)
    for pr in pairs:
        pr["width"] = pr.pop("thickness")
        pr["src"] = "lines"
        out.append(pr)
    skipped.extend(sk)
    return out, skipped


def slabs(entities, cats):
    """بلاطات: شكل مقفول بمساحة معقولة على لاير البلاطات."""
    out, skipped = [], []
    for e, pts, w, h, cx, cy in _closed_boxes(entities, cats, "slab"):
        area_m2 = _area_mm2(pts) / 1e6
        if area_m2 < SLAB_MIN_AREA_M2:
            skipped.append((e["layer"], u"مساحة بلاطة صغيرة %.2f م²" % (area_m2,)))
            continue
        out.append({"pts": pts, "area_m2": area_m2, "layer": e["layer"],
                    "w": w, "h": h, "cx": cx, "cy": cy})
    return out, skipped


def footings(entities, cats):
    """قواعد: مستطيل شبه مربع ببعد من ٨٠ سم لـ٥ م على لاير القواعد."""
    out, skipped = [], []
    for e, pts, w, h, cx, cy in _closed_boxes(entities, cats, "footing"):
        small, big = min(w, h), max(w, h)
        if small < FOOT_MIN_MM:
            skipped.append((e["layer"], u"قاعدة صغيرة %d×%d مم" % (w, h)))
            continue
        if big > FOOT_MAX_MM:
            skipped.append((e["layer"], u"قاعدة كبيرة %d×%d مم — يمكن لبشة" % (w, h)))
            continue
        if small > 0 and big / small > FOOT_RATIO:
            skipped.append((e["layer"], u"شكل مش قاعدة (%d×%d)" % (w, h)))
            continue
        out.append({"pts": pts, "x": cx, "y": cy, "w": w, "h": h, "layer": e["layer"]})
    return out, skipped


def stairs(entities, cats):
    """سلالم: مسقط السلم على لاير السلالم (مش تفاصيل الدرج)."""
    out, skipped = [], []
    for e, pts, w, h, cx, cy in _closed_boxes(entities, cats, "stairs"):
        width = min(w, h)
        if width < STAIR_MIN_W_MM:
            skipped.append((e["layer"], u"عرض سلم %d مم أقل من المسموح" % (width,)))
            continue
        out.append({"pts": pts, "x": cx, "y": cy, "w": w, "h": h, "layer": e["layer"]})
    return out, skipped


def openings(entities, cats):
    """فتحات: شكل مقفول على لاير الفتحات بمقاس معقول."""
    out, skipped = [], []
    for e, pts, w, h, cx, cy in _closed_boxes(entities, cats, "opening"):
        small, big = min(w, h), max(w, h)
        if small < OPEN_MIN_MM or big > OPEN_MAX_MM:
            skipped.append((e["layer"], u"مقاس فتحة مش منطقي %d×%d مم" % (w, h)))
            continue
        out.append({"pts": pts, "x": cx, "y": cy, "w": w, "h": h, "layer": e["layer"]})
    return out, skipped


def plans(entities):
    """تقسيم الرسم لطوابق: مجموعات مفصولة بفراغ رأسي كبير (PLAN_GAP_MM)."""
    items = [e for e in entities if (e.get("pts") or [])]
    if not items:
        return []
    boxes = []
    for e in items:
        bb = _bbox(e)
        if bb:
            boxes.append((bb, e))
    boxes.sort(key=lambda t: t[0][1])
    bands, cur = [], None
    for bb, e in boxes:
        if cur is None or bb[1] > cur["y1"] + PLAN_GAP_MM:
            cur = {"y0": bb[1], "y1": bb[3], "x0": bb[0], "x1": bb[2], "ents": [e]}
            bands.append(cur)
        else:
            cur["y1"] = max(cur["y1"], bb[3])
            cur["x0"] = min(cur["x0"], bb[0])
            cur["x1"] = max(cur["x1"], bb[2])
            cur["ents"].append(e)
    return bands


def columns(entities, cats):
    """أعمدة من polylines مقفولة أو بلوكات على لاير أعمدة."""
    out, skipped = [], []
    for e in entities:
        if cats.get(e["layer"], ("unknown",))[0] != "column":
            continue
        bb = _bbox(e)
        if bb is None:
            skipped.append((e["layer"], u"عنصر أعمدة من غير نقاط"))
            continue
        w = bb[2] - bb[0]
        h = bb[3] - bb[1]
        if w < COL_MIN_MM or h < COL_MIN_MM:
            skipped.append((e["layer"], u"مقاس عمود صغير %d×%d مم" % (w, h)))
            continue
        if w > COL_MAX_MM or h > COL_MAX_MM:
            skipped.append((e["layer"], u"مقاس عمود كبير %d×%d مم — يمكن مش عمود" % (w, h)))
            continue
        cx = (bb[0] + bb[2]) / 2.0
        cy = (bb[1] + bb[3]) / 2.0
        out.append({"x": cx, "y": cy, "w": w, "h": h, "layer": e["layer"],
                    "block": e.get("block") or u"", "src": e["type"]})
    return out, skipped


def walls(entities, cats):
    """حوائط من خطين متوازيين المسافة بينهم = سماكة الحائط."""
    return _line_pairs(entities, cats, "wall", WALL_MIN_MM, WALL_MAX_MM)


def _line_pairs(entities, cats, cat, min_t, max_t):
    """تزاوج خطين متوازيين والمسافة بينهم = السماكة (حوائط أو كمرات)."""
    lines = []
    for e in entities:
        if cats.get(e["layer"], ("unknown",))[0] != cat:
            continue
        if e["type"] != "LINE" or len(e.get("pts") or []) < 2:
            continue
        a, b = e["pts"][0], e["pts"][1]
        if _dist(a, b) < 300.0:
            continue
        lines.append({"a": a, "b": b, "ang": _angle(a, b),
                      "len": _dist(a, b), "layer": e["layer"]})
    used = set()
    out, skipped = [], []
    for i in range(len(lines)):
        if i in used:
            continue
        li = lines[i]
        best = None
        for j in range(i + 1, len(lines)):
            if j in used:
                continue
            lj = lines[j]
            da = abs(li["ang"] - lj["ang"])
            da = min(da, 180.0 - da)
            if da > PARALLEL_DEG:
                continue
            #  المسافة العمودية بين الخطين
            ax, ay = li["a"]
            bx, by = lj["a"]
            dx = math.cos(math.radians(li["ang"]))
            dy = math.sin(math.radians(li["ang"]))
            vx, vy = bx - ax, by - ay
            perp = abs(vx * dy - vy * dx)
            if perp < min_t or perp > max_t:
                continue
            #  لازم يتقاطعوا طوليًا
            t1 = vx * dx + vy * dy
            if t1 + min(li["len"], lj["len"]) < 0:
                continue
            if best is None or perp < best[1]:
                best = (j, perp)
        if best is None:
            skipped.append((li["layer"], u"خط حائط من غير خط تاني بسماكة معقولة"))
            continue
        j, thk = best
        lj = lines[j]
        used.add(i)
        used.add(j)
        p1 = ((li["a"][0] + lj["a"][0]) / 2.0, (li["a"][1] + lj["a"][1]) / 2.0)
        p2 = ((li["b"][0] + lj["b"][0]) / 2.0, (li["b"][1] + lj["b"][1]) / 2.0)
        out.append({"p1": p1, "p2": p2, "thickness": thk, "layer": li["layer"]})
    return out, skipped


def grids(entities, cats):
    """محاور: خطوط طويلة على لاير المحاور، مكررة بتتشال."""
    out, skipped = [], []
    seen = []
    for e in entities:
        if cats.get(e["layer"], ("unknown",))[0] != "grid":
            continue
        if e["type"] != "LINE":
            continue
        a, b = e["pts"][0], e["pts"][1]
        ln = _dist(a, b)
        if ln < GRID_MIN_MM:
            skipped.append((e["layer"], u"خط محور قصير %d مم" % (ln,)))
            continue
        ang = round(_angle(a, b) / 5.0) * 5.0
        dup = False
        for (ax, ay, a2) in seen:
            if abs(a2 - ang) < 5.0 and _dist((ax, ay), a) < 200.0:
                dup = True
                break
        if dup:
            skipped.append((e["layer"], u"محور مكرر"))
            continue
        seen.append((a[0], a[1], ang))
        out.append({"p1": a, "p2": b, "layer": e["layer"], "len": ln})
    return out, skipped


def levels(entities, cats):
    """مناسيب من نصوص على لاير المناسيب (مثال +3.50 أو منسوب 3.5)."""
    out, skipped = [], []
    for e in entities:
        if cats.get(e["layer"], ("unknown",))[0] != "level":
            continue
        txt = (e.get("text") or u"").strip()
        if not txt:
            skipped.append((e["layer"], u"عنصر مناسيب من غير نص"))
            continue
        val = _parse_level(txt)
        if val is None:
            skipped.append((e["layer"], u"نص منسوب مش مفهوم: %s" % (txt,)))
            continue
        out.append({"text": txt, "z_m": val, "x": e["pts"][0][0],
                    "y": e["pts"][0][1], "layer": e["layer"]})
    return out, skipped


def _parse_level(txt):
    t = (u"%s" % (txt,)).replace(u"،", u" ").replace(u",", u" ")
    for tok in t.split():
        s = tok.strip().replace(u"م", u"").replace(u"+", u"")
        try:
            v = float(s)
        except Exception:
            continue
        if -20.0 <= v <= 300.0:
            return v
    return None


def extract(entities, cats):
    """كل الفئات مرة واحدة + تقرير باللي اتخطى."""
    res = {}
    skipped = []
    for name, fn in (("columns", columns), ("walls", walls), ("beams", beams),
                     ("slabs", slabs), ("footings", footings), ("stairs", stairs),
                     ("openings", openings), ("grids", grids), ("levels", levels)):
        try:
            items, sk = fn(entities, cats)
        except Exception as ex:
            items, sk = [], [(u"?", u"%s: %s" % (name, ex))]
        res[name] = items
        skipped.extend(sk)
    res["skipped"] = skipped
    return res


def per_layer_counts(entities):
    out = {}
    for e in entities:
        out[e["layer"]] = out.get(e["layer"], 0) + 1
    return out
