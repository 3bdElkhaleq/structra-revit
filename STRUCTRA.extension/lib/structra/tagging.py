# -*- coding: utf-8 -*-
"""تاجات حديد تلقائية: تجميع الأسياخ على نفس الخط، واختيار مكان لكل تاج
من غير تراكب، وMRA للمجموعة مع IndependentTag كبديل.

المنطق هنا خالص (مفيش ريفيت) عشان يتختبر: بياخد أسياخ بإحداثيات مسطحة
وبيرجع خطة وضع — والمحرك هو اللي بينفذها في ريفيت.
"""
import math

TAG_CHAR_MM = 5.5      # عرض تقريبي للحرف في التاج (مم على الشيت)
TAG_H_MM = 4.0         # ارتفاع التاج
GAP_MM = 3.0           # أقل مسافة بين تاجين
CLEAR_MM = 40.0        # أقل مسافة من العنصر
STEP_MM = 45.0         # خطوة البحث عن مكان
TRIES = 14             # عدد المحاولات لكل جهة
PARALLEL_DOT = 0.999   # أقل تطابق في الاتجاه
LINE_TOL_MM = 12.0     # مسافة تعتبر الأسياخ على نفس الخط


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1])


def _mul(a, k):
    return (a[0] * k, a[1] * k)


def _len(a):
    return math.hypot(a[0], a[1])


def _norm(a):
    n = _len(a)
    return (a[0] / n, a[1] / n) if n > 1e-9 else (1.0, 0.0)


def _perp(a):
    return (-a[1], a[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def _cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def text_width(text):
    t = u"%s" % (text or u"",)
    return max(12.0, len(t) * TAG_CHAR_MM + 6.0)


def rect_of(head, text, align="center"):
    w = text_width(text)
    h = TAG_H_MM
    x, y = head
    return (x - w / 2.0, y - h / 2.0, x + w / 2.0, y + h / 2.0)


def overlaps(a, b, gap=GAP_MM):
    return not (a[2] + gap <= b[0] or b[2] + gap <= a[0] or
                a[3] + gap <= b[1] or b[3] + gap <= a[1])


def inside(rect, box):
    return (rect[0] >= box[0] and rect[1] >= box[1] and
            rect[2] <= box[2] and rect[3] <= box[3])


def bar_dir(b):
    return _norm(_sub(b["p2"], b["p1"]))


BAND_SPAN_MM = 4000.0   # أقصى عرض شريط يتجمّع في تاج واحد


def group_bars(bars, line_tol=LINE_TOL_MM, merge_bands=True):
    """تجميع الأسياخ اللي على نفس الخط (نفس الاتجاه ونفس المسافة عن الأصل)."""
    groups = {}
    order = []
    for b in bars:
        d = bar_dir(b)
        if d[0] < -1e-9 or (abs(d[0]) <= 1e-9 and d[1] < 0):
            d = (-d[0], -d[1])
        off = _cross(d, b["p1"])
        key = None
        for k, g in groups.items():
            if _dot(d, g["dir"]) >= PARALLEL_DOT and abs(off - g["off"]) <= line_tol:
                key = k
                break
        if key is None:
            key = len(order)
            groups[key] = {"dir": d, "off": off, "bars": []}
            order.append(key)
        groups[key]["bars"].append(b)

    out = []
    for k in order:
        g = groups[k]
        bars_g = sorted(g["bars"], key=lambda b: _dot(g["dir"], b["p1"]))
        ts = [_dot(g["dir"], b["p1"]) for b in bars_g]
        te = [_dot(g["dir"], b["p2"]) for b in bars_g]
        t0, t1 = min(ts), max(te)
        base = _add(_mul(g["dir"], t0), _mul(_perp(g["dir"]), g["off"]))
        p1 = base
        p2 = _add(base, _mul(g["dir"], max(t1 - t0, 1.0)))
        marks = set([(b.get("mark") or u"") for b in bars_g])
        out.append({"bars": bars_g, "dir": g["dir"], "off": g["off"], "p1": p1, "p2": p2,
                    "mark": (bars_g[0].get("mark") or u""),
                    "same_mark": len(marks) == 1,
                    "extent": max(t1 - t0, 1.0), "lines": [g["bars"]]})
    if not merge_bands:
        return out
    return _merge_bands(out)


def _merge_bands(lines):
    """أسياخ متوازية بنفس العلامة على خطوط متتالية = شريط واحد بتاج واحد (MRA).

    ده اللي بيخلي شبكة قاعدة أو بلاطة تاخد تاج واحد لكل اتجاه بدل تاج لكل سيخ.
    """
    bands = {}
    order = []
    for g in lines:
        mark = g["mark"]
        if not mark:
            order.append(g)
            continue
        key = None
        for k in order:
            if isinstance(k, dict):
                if (k.get("_band_key") and _dot(k["dir"], g["dir"]) >= PARALLEL_DOT
                        and k["mark"] == mark
                        and abs(k["band"][1] - k["band"][0]) <= BAND_SPAN_MM
                        and abs(g["off"] - k["band"][1]) <= BAND_SPAN_MM):
                    key = k
                    break
        if key is None:
            b = dict(g)
            b["_band_key"] = True
            b["band"] = (g["off"], g["off"])
            b["lines"] = [g["bars"]]
            b["is_band"] = False
            order.append(b)
        else:
            key["lines"].append(g["bars"])
            key["bars"] = key["bars"] + g["bars"]
            lo, hi = key["band"]
            key["band"] = (min(lo, g["off"]), max(hi, g["off"]))
            key["is_band"] = len(key["lines"]) > 1
    out = []
    for k in order:
        if isinstance(k, dict) and k.get("_band_key"):
            k.pop("_band_key", None)
            if k.get("is_band"):
                #  خط الليدر على السيخ اللي في نص الشريط
                mid_off = (k["band"][0] + k["band"][1]) / 2.0
                best = min(k["lines"], key=lambda lb: abs(_cross(k["dir"], lb[0]["p1"]) - mid_off))
                k["p1"] = best[0]["p1"]
                k["p2"] = best[0]["p2"]
            out.append(k)
        else:
            out.append(k)
    return out


def _candidate_heads(group, box, step=STEP_MM, tries=TRIES):
    """نقاط مرشحة للتاج حول المجموعة: فوق/تحت/يمين/شمال مع تباعد."""
    d = group["dir"]
    n = _perp(d)
    mid = _mul(_add(group["p1"], group["p2"]), 0.5)
    ext = group["extent"]
    clear = CLEAR_MM + TAG_H_MM
    band = group.get("band")
    if band and group.get("is_band"):
        clear += abs(band[1] - band[0]) / 2.0
        mid = _add(_mul(_add(group["p1"], group["p2"]), 0.5),
                   _mul(n, (band[0] + band[1]) / 2.0 - _cross(d, group["p1"])))
    for k in range(1, tries + 1):
        for s in (1.0, -1.0):
            base = _add(mid, _mul(n, s * (clear + (k - 1) * step)))
            yield base
            for shift in (0.25, -0.25, 0.45, -0.45):
                yield _add(base, _mul(d, shift * ext))


def plan(bars, element_box=None, occupied=None, max_tags=None, keep_outside=True):
    """خطة الوضع: لكل مجموعة تاج واحد (MRA) أو تاج مفرد، ومن غير تراكب.

    bars: [{id, mark, dia, p1, p2, mra_ok}]
    element_box: (x0,y0,x1,y1) حدود العنصر على الشيت — التاجات بتتحط بره
    occupied: مستطيلات مشغولة أصلاً (تاجات موجودة)
    """
    occ = list(occupied or [])
    placements, skipped = [], []
    groups = group_bars(bars)
    n_mra = n_single = 0
    for gi, g in enumerate(groups):
        text = g["mark"]
        if not text:
            for b in g["bars"]:
                skipped.append({"id": b.get("id"), "why": u"مفيش علامة على السيخ — اعمله أرقام حديد الأول"})
            continue
        if max_tags and (n_mra + n_single) >= max_tags:
            skipped.append({"id": g["bars"][0].get("id"), "why": u"وصلنا لأقصى عدد تاجات في العرض"})
            continue
        want_mra = len(g["bars"]) > 1 and g["same_mark"] and \
            all(b.get("mra_ok", True) for b in g["bars"])
        placed = None
        for head in _candidate_heads(g, element_box):
            r = rect_of(head, text)
            if keep_outside and element_box and not _outside(r, element_box):
                continue
            if any(overlaps(r, o) for o in occ):
                continue
            placed = head
            break
        if placed is None:
            for b in g["bars"]:
                skipped.append({"id": b.get("id"),
                                "why": u"مفيش مكان فاضي للتاج من غير تراكب"})
            continue
        r = rect_of(placed, text)
        occ.append(r)
        method = "mra" if want_mra else "tag"
        if method == "mra":
            n_mra += 1
        else:
            n_single += 1
        placements.append({"group": gi, "method": method, "text": text,
                           "head": placed, "rect": r,
                           "ref_bar": g["bars"][0],
                           "bars": g["bars"],
                           "dir": g["dir"],
                           "normal": _perp(g["dir"]),
                           "is_band": bool(g.get("is_band")),
                           "band": g.get("band"),
                           "leader_to": _mul(_add(g["p1"], g["p2"]), 0.5)})
    stats = {"groups": len(groups), "mra": n_mra, "single": n_single,
             "skipped": len(skipped), "bars": len(bars)}
    return {"placements": placements, "skipped": skipped, "stats": stats}


def _outside(rect, box):
    """التاج بره حدود العنصر (أو فوقه/تحته تمامًا)."""
    return (rect[3] <= box[1] or rect[1] >= box[3] or
            rect[2] <= box[0] or rect[0] >= box[2])


def summary_text(res):
    st = res["stats"]
    lines = [u"تاجات: %d مجموعة · MRA: %d · مفرد: %d · متخطى: %d · أسياخ: %d"
             % (st["groups"], st["mra"], st["single"], st["skipped"], st["bars"])]
    if res["skipped"]:
        reasons = {}
        for s in res["skipped"]:
            reasons[s["why"]] = reasons.get(s["why"], 0) + 1
        for why, n in sorted(reasons.items(), key=lambda x: -x[1]):
            lines.append(u"- %d × %s" % (n, why))
    return u"\n".join(lines)
