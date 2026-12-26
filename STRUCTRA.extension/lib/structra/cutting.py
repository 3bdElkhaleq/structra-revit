# -*- coding: utf-8 -*-
"""خطة القص — توزيع أطوال الأسياخ على أسياخ مخزن بطول ثابت بأقل هدر.

الخوارزمية: First-Fit Decreasing — ترتيب الأطوال تنازليًا (وبعدها بالعلامة)
وتحط كل قطعة في أول سيخ مخزن فيه مكان. النتيجة حتمية: نفس المدخلات = نفس
الخطة بالحرف. كل الأطوال جاية من BBS — مفيش طول مخترع.
"""
from structra import fab


def _key(piece):
    return (-float(piece["length_mm"]), piece.get("mark") or u"", piece.get("seq", 0))


def plan(pieces, stock_mm=12000.0, min_offcut_mm=300.0, kerf_mm=0.0):
    """pieces = [{mark, length_mm, dia_mm, shape}]

    بيرجع {bars:[{pieces:[...], used_mm, offcut_mm}], totals:{...}, overlong:[...]}
    """
    stock = float(stock_mm or 0.0)
    if stock <= 0:
        return {"bars": [], "totals": {}, "overlong": [p for p in pieces],
                "error": u"طول سيخ المخزن لازم يكون أكبر من صفر"}
    kerf = float(kerf_mm or 0.0)
    min_off = float(min_offcut_mm or 0.0)

    items = []
    for i, p in enumerate(pieces or []):
        q = int(p.get("qty") or 1)
        L = p.get("length_mm")
        if not L:
            continue
        for _k in range(q):
            items.append({"mark": p.get("mark") or u"", "length_mm": float(L),
                          "dia_mm": p.get("dia_mm"), "shape": p.get("shape") or u"",
                          "seq": i})
    overlong = [it for it in items if it["length_mm"] > stock + 1e-9]
    items = [it for it in items if it["length_mm"] <= stock + 1e-9]
    items.sort(key=_key)

    bars = []
    for it in items:
        need = it["length_mm"] + kerf
        placed = False
        for b in bars:
            if b["used_mm"] + need <= stock + 1e-9:
                b["pieces"].append(it)
                b["used_mm"] += need
                placed = True
                break
        if not placed:
            bars.append({"pieces": [it], "used_mm": need})

    total_piece_len = sum(it["length_mm"] for it in items)
    total_stock = stock * len(bars)
    total_offcut = total_stock - total_piece_len
    waste = 0.0
    reusable = 0.0
    for b in bars:
        b["offcut_mm"] = stock - b["used_mm"]
        if b["offcut_mm"] + 1e-9 >= min_off:
            reusable += b["offcut_mm"]
        else:
            waste += b["offcut_mm"]
    waste_pct = (waste / total_stock * 100.0) if total_stock else None
    return {
        "bars": bars,
        "overlong": overlong,
        "totals": {
            "pieces": len(items),
            "stock_bars": len(bars),
            "stock_mm": stock,
            "piece_len_m": total_piece_len / 1000.0,
            "stock_len_m": total_stock / 1000.0,
            "waste_mm": waste,
            "reusable_mm": reusable,
            "waste_pct": waste_pct,
            "offcut_mm": total_offcut,
            "offcut_pct": (total_offcut / total_stock * 100.0) if total_stock else None,
            "reusable_pct": (reusable / total_stock * 100.0) if total_stock else None,
            "min_offcut_mm": min_off,
            "kerf_mm": kerf,
        },
    }


def pattern_text(bar):
    """نص القطعة: 2×6400 + 1×2800 = 12000 (باقي 0)"""
    counts = {}
    for p in bar.get("pieces") or []:
        L = int(round(p["length_mm"]))
        counts[L] = counts.get(L, 0) + 1
    parts = [u"%d×%d" % (counts[L], L) for L in sorted(counts.keys(), reverse=True)]
    return u" + ".join(parts)


def group_key(piece):
    """التجميع: القطر + الشكل (زي ما المصنع بيقص)."""
    dia = piece.get("dia_mm")
    shape = (piece.get("shape") or u"").strip() or u"غير معروف"
    return (u"%.0f" % (dia or 0), shape)
