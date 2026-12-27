# -*- coding: utf-8 -*-
"""مستخلص قابل للطباعة: بنود + خصم إضافي + خانات توقيع، ويطلع ملف HTML عربي."""
import os

from structra.elements._common import ok, info, warn, err
from structra.elements import feat_model_check
from structra import extract, takeoff


def _items(doc, uidoc):
    from structra import bridge
    els = bridge.selection(uidoc)
    rows = []
    for el in els:
        try:
            r = takeoff.element_row(doc, el)
        except Exception:
            continue
        desc = r.get("mark") or r.get("kind") or u"بند"
        qty = r.get("vol_m3") or r.get("area_m2") or 0
        unit = u"م³" if r.get("vol_m3") else u"م²"
        rows.append({"description": u"%s" % (desc,), "unit": unit, "qty": qty,
                     "rate": 0.0, "_needs_rate": True})
    return rows


def run(doc, uidoc, ov):
    ov = ov or {}
    lines = [u"# مستخلص أعمال", u""]
    items = _items(doc, uidoc)
    if not items:
        lines.append(u"اختار العناصر اللي عايز مستخلصها (أو استخدم زر المستخلص الشهري للبنود الكاملة).")
        warn(u"مستخلص: مفيش عناصر محددة")
        return u"\n".join(lines)
    total_qty = sum(float(i.get("qty") or 0) for i in items)
    if total_qty <= 0:
        lines.append(u"العناصر المحددة مالهاش كميات مقروءة من الموديل "
                     u"(مساحة/حجم) — مفيش مستخلص يتعمل بأرقام صفر.")
        lines.append(u"راجع إن العناصر ليها هندسة مقروءة، أو استخدم زر المستخلص الشهري.")
        warn(u"مستخلص: مفيش كميات")
        return u"\n".join(lines)
    missing_rate = sum(1 for i in items if i["_needs_rate"])
    for i in items:
        i.pop("_needs_rate", None)
    ded = []
    label = ov.get("discount_label") or u"خصم إضافي"
    try:
        amt = float(ov.get("discount_amount") or 0)
    except Exception:
        amt = 0.0
    if amt:
        ded.append({"label": label, "amount": amt})
    totals = extract.compute_totals(items, ded)
    sig_roles = (ov.get("signatures") or u"المقاول,الاستشاري,المالك").split(u",")
    sigs = [{"role": r.strip(), "name": u""} for r in sig_roles if r.strip()]
    html = extract.render_html(doc, totals, company=ov.get("company") or u"",
                               project=ov.get("project") or u"", period=ov.get("period") or u"",
                               signatures=sigs)
    #  بوابة الإصدار قبل كتابة المستخلص المطبوع: قاعدة خطأ مفتوحة = الملف ماينكتبش (إلا بتجاوز مسجّل)
    from structra.elements.feat_register import _flag
    g = feat_model_check.export_gate(doc, u"مستخلص مطبوع", _flag(ov.get("override")))
    if g["blocked"]:
        lines.append(g["message"])
        lines.extend(g["summary"])
        err(u"مستخلص: البوابة وقفت الملف")
        return u"\n".join(lines)
    if g["message"]:
        lines.append(g["message"])
        lines.append(u"")
    out_dir = ov.get("folder") or os.path.join(os.path.expanduser("~"), "Documents", "STRUCTRA")
    try:
        os.makedirs(out_dir, exist_ok=True)
    except Exception:
        out_dir = os.path.expanduser("~")
    path = os.path.join(out_dir, u"مستخلص.html")
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
    except Exception as ex:
        lines.append(u"مش قادر أكتب الملف: %s" % (ex,))
        err(u"مستخلص: كتابة الملف فشلت")
        return u"\n".join(lines)
    lines.append(u"البنود: %d   |   الإجمالي: %.2f   |   الخصم: %.2f   |   الصافي: %.2f"
                 % (len(totals["lines"]), totals["subtotal"], totals["total_deductions"], totals["net"]))
    lines.append(u"")
    lines.append(u"| البند | الوحدة | الكمية | الفئة | القيمة |")
    lines.append(u"|---|---|---|---|---|")
    for l in totals["lines"][:50]:
        lines.append(u"| %s | %s | %s | %s | %.2f |" % (l.get("description"), l.get("unit"),
                                                        l.get("qty"), l.get("rate"), l["amount"]))
    if missing_rate:
        lines.append(u"")
        lines.append(u"**%d بند فئته صفر** — الأسعار مش في الموديل، اكتبها في الفورم أو من جدول الأسعار. "
                     u"الأرقام فوق بالكميات بس." % (missing_rate,))
    lines.append(u"")
    lines.append(u"الملف: %s" % (path,))
    lines.append(u"افتحه واطبع أو حوّله PDF من المتصفح.")
    ok(u"مستخلص: %d بند" % (len(totals["lines"]),))
    return u"\n".join(lines)
