# -*- coding: utf-8 -*-
"""حساب المقايسة والمستخلص ومقاول الباطن — منطق خالص (من غير ريفيت).

كل الأرقام هنا جاية من الموديل أو من ملف الإكسل بتاعه. مفيش رقم بيتخترع:
أي خانة ناقصة بتطلع في التقرير باسمها ورقم صفها.
"""

REQUIRED = ("item", "unit", "contract_qty", "rate")


def _num(txt):
    """نص -> رقم. بيرجع (الرقم, رسالة خطأ)."""
    t = (u"%s" % (txt if txt is not None else u"")).strip().replace(u",", u".")
    if t == u"":
        return (None, u"فاضي")
    try:
        return (float(t), None)
    except Exception:
        return (None, u"مش رقم (%s)" % (t,))


def parse_rows(headers, rows, cfg=None, mapping_mod=None):
    """يقرا صفوف إكسل -> بنود. بيرجع (items, errors)."""
    if mapping_mod is None:
        from structra import mapping as mapping_mod
    cols, missing = mapping_mod.resolve(headers, cfg)
    errors = []
    for k in REQUIRED:
        if k not in cols:
            errors.append(u"عمود مطلوب مش موجود: %s / %s — عدّل STRUCTRA_mapping.json أو سمّي العمود"
                          % (mapping_mod.LABELS[k][0], mapping_mod.LABELS[k][1]))
    if errors:
        return [], errors

    items = []
    for row in rows:
        rn = row.get("__row__", u"?")
        it = {"row": rn}
        bad = []
        for k in ("item", "unit"):
            v = u"%s" % (row.get(cols[k], u""),) if k in cols else u""
            it[k] = v.strip()
            if not it[k]:
                bad.append(u"صف %s / عمود %s: فاضي" % (rn, mapping_mod.LABELS[k][0]))
        for k in ("contract_qty", "rate", "executed_qty", "previous_qty", "month_qty",
                  "deductions", "retention"):
            if k not in cols:
                it[k] = None
                continue
            v, err = _num(row.get(cols[k], u""))
            it[k] = v
            if err and k in ("contract_qty", "rate"):
                bad.append(u"صف %s / عمود %s: %s" % (rn, mapping_mod.LABELS[k][0], err))
        it["subcontractor"] = u"%s" % (row.get(cols.get("subcontractor"), u""),) if "subcontractor" in cols else u""
        it["notes"] = u"%s" % (row.get(cols.get("notes"), u""),) if "notes" in cols else u""
        if bad:
            errors.extend(bad)
            continue
        if it["contract_qty"] is None or it["rate"] is None:
            errors.append(u"صف %s: الكمية المتعاقد أو الفئة ناقصة" % (rn,))
            continue
        items.append(it)
    return items, errors


def _executed(it):
    """المنفذ: لو فيه «هذا الشهر» بنجمعه على السابق، ولو فيه إجمالي بنستخدمه."""
    total = it.get("executed_qty")
    prev = it.get("previous_qty") or 0.0
    month = it.get("month_qty")
    if month is not None:
        return prev + month
    if total is not None:
        return total
    return None


def certificate(items, retention_pct=5.0, advance=0.0, month=u"", min_pct=0.0):
    """مستخلص شهري: صفوف + إجماليات + حماية الزيادة على التعاقدي.

    retention_pct و advance مدخلات من الفورم (مش أرقام مخترعة).
    """
    rows, over, missing = [], [], []
    total_contract_value = 0.0
    total_executed_value = 0.0
    total_this_month = 0.0
    total_this_month_value = 0.0
    for it in items:
        qty_c = float(it.get("contract_qty") or 0.0)
        rate = float(it.get("rate") or 0.0)
        cv = qty_c * rate
        total_contract_value += cv
        ex = _executed(it)
        if ex is None:
            missing.append(u"البند %s: مفيش كمية منفذة" % (it.get("item"),))
            ex = 0.0
        prev = float(it.get("previous_qty") or 0.0)
        this_month = ex - prev
        pct = (ex / qty_c * 100.0) if qty_c else None
        status = u"تم"
        if pct is not None and pct > 100.0 + 1e-9:
            status = u"زيادة"
            over.append({"item": it.get("item"), "unit": it.get("unit"),
                         "qty": ex - qty_c, "pct": pct,
                         "executed": ex, "contract": qty_c})
        rows.append({
            "item": it.get("item"), "unit": it.get("unit"),
            "contract_qty": qty_c, "previous": prev, "this_month": this_month,
            "total": ex, "pct": pct, "contract_value": cv,
            "executed_value": ex * rate, "status": status,
            "rate": rate, "subcontractor": it.get("subcontractor") or u"",
        })
        total_executed_value += ex * rate
        total_this_month += this_month
        total_this_month_value += this_month * rate
    retention = total_executed_value * float(retention_pct or 0.0) / 100.0
    net = total_executed_value - retention - float(advance or 0.0)
    progress = (total_executed_value / total_contract_value * 100.0) if total_contract_value else None
    return {
        "rows": rows, "over_claims": over, "missing": missing,
        "totals": {
            "contract_value": total_contract_value,
            "executed_value": total_executed_value,
            "this_month_value": total_this_month_value,
            "retention": retention,
            "retention_pct": float(retention_pct or 0.0),
            "advance": float(advance or 0.0),
            "net": net,
            "progress": progress,
            "items": len(rows),
            "over_claims": len(over),
        },
        "month": month,
        "approved": len(over) == 0 and len(missing) == 0,
    }


def contract_vs_executed(items, tolerance_pct=0.0):
    """التعاقدي مقابل المنفذ: صف لكل بند + إجماليات + فروق."""
    rows, over, under = [], [], []
    tc = te = 0.0
    for it in items:
        qc = float(it.get("contract_qty") or 0.0)
        rate = float(it.get("rate") or 0.0)
        ex = _executed(it)
        ex = 0.0 if ex is None else ex
        diff = ex - qc
        pct = (ex / qc * 100.0) if qc else None
        rows.append({"item": it.get("item"), "unit": it.get("unit"),
                     "contract_qty": qc, "executed": ex, "diff": diff, "pct": pct,
                     "contract_value": qc * rate, "executed_value": ex * rate,
                     "status": (u"زيادة" if diff > 1e-9 else (u"ناقص" if diff < -1e-9 else u"مطابق"))})
        tc += qc * rate
        te += ex * rate
        if qc and pct is not None:
            if pct > 100.0 + tolerance_pct:
                over.append(rows[-1])
            elif pct < 100.0 - tolerance_pct:
                under.append(rows[-1])
    return {"rows": rows, "over": over, "under": under,
            "totals": {"contract_value": tc, "executed_value": te,
                       "diff_value": te - tc,
                       "progress": (te / tc * 100.0) if tc else None,
                       "items": len(rows)}}


def subcontractor_summary(items, retention_pct=5.0):
    """تجميع لكل مقاول باطن: قيمة تعاقدية، منفذ، خصومات، محتجز، مدفوع سابق، صافي مستحق."""
    groups = {}
    for it in items:
        sub = (it.get("subcontractor") or u"").strip() or u"غير محدد"
        g = groups.setdefault(sub, {"subcontractor": sub, "items": 0,
                                    "contract_value": 0.0, "executed_value": 0.0,
                                    "deductions": 0.0, "retention": 0.0,
                                    "previous_value": 0.0, "net": 0.0})
        qc = float(it.get("contract_qty") or 0.0)
        rate = float(it.get("rate") or 0.0)
        ex = _executed(it) or 0.0
        prev = float(it.get("previous_qty") or 0.0)
        g["items"] += 1
        g["contract_value"] += qc * rate
        g["executed_value"] += ex * rate
        g["deductions"] += float(it.get("deductions") or 0.0)
        g["previous_value"] += prev * rate
    for g in groups.values():
        g["retention"] = g["executed_value"] * float(retention_pct or 0.0) / 100.0
        g["net"] = g["executed_value"] - g["deductions"] - g["retention"] - g["previous_value"]
    rows = sorted(groups.values(), key=lambda x: -x["executed_value"])
    totals = {"contract_value": sum(g["contract_value"] for g in rows),
              "executed_value": sum(g["executed_value"] for g in rows),
              "deductions": sum(g["deductions"] for g in rows),
              "retention": sum(g["retention"] for g in rows),
              "previous_value": sum(g["previous_value"] for g in rows),
              "net": sum(g["net"] for g in rows)}
    return {"rows": rows, "totals": totals}


def company_summary(projects):
    """مستوى الشركة: كل مشروع في صف (البيانات جاية من ملفات المشاريع المصدّرة)."""
    rows = []
    for p in projects:
        rows.append({
            "project": p.get("project") or u"غير مسمى",
            "certificates": p.get("certificates") or 0,
            "contract_value": float(p.get("contract_value") or 0.0),
            "executed_value": float(p.get("executed_value") or 0.0),
            "retention": float(p.get("retention") or 0.0),
            "net": float(p.get("net") or 0.0),
            "subcontractors": p.get("subcontractors") or 0,
            "progress": p.get("progress"),
        })
    rows.sort(key=lambda r: -r["executed_value"])
    totals = {}
    for k in ("contract_value", "executed_value", "retention", "net"):
        totals[k] = sum(r[k] for r in rows)
    totals["projects"] = len(rows)
    totals["progress"] = (totals["executed_value"] / totals["contract_value"] * 100.0) \
        if totals["contract_value"] else None
    return {"rows": rows, "totals": totals}


def money(v, digits=0):
    """رقم بفاصلة آلاف (1,246,800)."""
    try:
        return format(float(v), u",." + str(int(digits)) + u"f")
    except Exception:
        try:
            return u"%.2f" % float(v)
        except Exception:
            return u"?"


def qty(v, digits=2):
    if v is None:
        return u"—"
    try:
        s = (u"%." + str(int(digits)) + u"f") % float(v)
        if u"." in s:
            s = s.rstrip(u"0").rstrip(u".")
        return s
    except Exception:
        return u"?"
