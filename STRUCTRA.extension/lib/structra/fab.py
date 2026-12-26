# -*- coding: utf-8 -*-
"""جدول القص والثني للمصنع (BBS تصنيع) — منطق خالص.

وزن المتر W = D²/162 كجم/م (من صفحات مرجعه، صفحة ٦).
مفيش كود شكل مخترع: الشكل بييجي من Rebar Shape في ريفيت أو من بارامتر
STRUCTRA_Shape_Code اللي كتبه محرك تاني. لو مش معروف → «مش متأكد».
"""

WASTE_PCT = 3.0     # نسبة الهدر المسموحة — مدخل من الفورم (مش رقم مخترع)
CHAIRS_PCT = 2.5    # زيادات وكراسي — مدخل من الفورم


def weight_per_m(dia_mm):
    """كجم/م = D²/162."""
    try:
        d = float(dia_mm)
        return (d * d) / 162.0
    except Exception:
        return None


def bars_per_tonne(dia_mm):
    w = weight_per_m(dia_mm)
    if not w:
        return None
    return 1000.0 / w


def rows(rebars, waste_pct=WASTE_PCT, chairs_pct=CHAIRS_PCT):
    """rebars = [{mark, host, host_type, dia_mm, length_mm, qty, shape, a_mm, b_mm, c_mm}]

    بيرجع {rows, checks, purchase, missing}
    """
    missing = []
    groups = {}
    for rb in rebars:
        mark = (rb.get("mark") or u"").strip()
        if not mark:
            missing.append(u"سيخ من غير Mark — اتجاهل في التجميع")
            continue
        key = (mark, rb.get("dia_mm"), rb.get("length_mm"), rb.get("shape") or u"")
        g = groups.get(key)
        if g is None:
            g = {"mark": mark, "host": rb.get("host") or u"", "host_type": rb.get("host_type") or u"",
                 "dia_mm": rb.get("dia_mm"), "length_mm": rb.get("length_mm"),
                 "qty": 0, "shape": rb.get("shape") or u"",
                 "a_mm": rb.get("a_mm"), "b_mm": rb.get("b_mm"), "c_mm": rb.get("c_mm")}
            groups[key] = g
        g["qty"] += int(rb.get("qty") or 1)

    out = []
    for g in groups.values():
        L = g["length_mm"]
        wpm = weight_per_m(g["dia_mm"])
        total_len_m = (float(L) / 1000.0 * g["qty"]) if L else None
        weight = (total_len_m * wpm) if (total_len_m is not None and wpm) else None
        if L is None:
            missing.append(u"%s: طول القص مش معروف" % (g["mark"],))
        if not g["shape"]:
            missing.append(u"%s: الشكل مش متأكد — راجعه قبل الإرسال للمصنع" % (g["mark"],))
        if g["a_mm"] is None and g["b_mm"] is None and g["c_mm"] is None:
            missing.append(u"%s: أبعاد A/B/C مش موجودة في الموديل" % (g["mark"],))
        out.append({
            "mark": g["mark"], "host": g["host"], "host_type": g["host_type"],
            "dia_mm": g["dia_mm"], "shape": g["shape"] or u"مش متأكد",
            "a_mm": g["a_mm"], "b_mm": g["b_mm"], "c_mm": g["c_mm"],
            "length_mm": L, "qty": g["qty"], "total_len_m": total_len_m,
            "weight_kg": weight, "weight_per_m": wpm,
            "shape_known": bool(g["shape"]),
        })
    out.sort(key=lambda r: (r["mark"] or u""))

    net = sum(r["weight_kg"] for r in out if r["weight_kg"] is not None)
    waste = net * float(waste_pct or 0.0) / 100.0
    chairs = net * float(chairs_pct or 0.0) / 100.0
    purchase = net + waste + chairs

    # ملخص بالأقطار
    by_dia = {}
    for r in out:
        d = r["dia_mm"]
        if d is None:
            continue
        b = by_dia.setdefault(d, {"dia_mm": d, "qty": 0, "weight_kg": 0.0})
        b["qty"] += r["qty"]
        b["weight_kg"] += r["weight_kg"] or 0.0
    dia_rows = sorted(by_dia.values(), key=lambda x: x["dia_mm"])
    for b in dia_rows:
        b["pct"] = (b["weight_kg"] / net * 100.0) if net else None
        b["per_tonne"] = bars_per_tonne(b["dia_mm"])

    checks = [
        (u"كل الأسعار لها طول قص", all(r["length_mm"] for r in out)),
        (u"كل الأقطار معروفة", all(r["dia_mm"] for r in out)),
        (u"كل الأشكال معروفة", all(r["shape_known"] for r in out)),
        (u"العدد الكلي > صفر", sum(r["qty"] for r in out) > 0),
    ]
    return {
        "rows": out,
        "checks": checks,
        "by_dia": dia_rows,
        "totals": {"items": len(out), "bars": sum(r["qty"] for r in out),
                   "total_len_m": sum(r["total_len_m"] or 0.0 for r in out),
                   "weight_kg": net, "waste_kg": waste, "chairs_kg": chairs,
                   "purchase_kg": purchase, "purchase_t": purchase / 1000.0,
                   "waste_pct": float(waste_pct or 0.0), "chairs_pct": float(chairs_pct or 0.0)},
        "missing": missing,
    }
