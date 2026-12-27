# -*- coding: utf-8 -*-
"""المستخلص (مستخلص أعمال): حسابات + صفحة HTML جاهزة للطباعة/PDF. منطق بايثون بحت.

كل الأرقام مدخلة من المستخدم أو من الحصر — مفيش نسبة أو خصم مفترض.
"""
import html


def compute_totals(items, extra_deductions=None):
    """items: [{"description","unit","qty","rate"}]. extra_deductions: [{"label","amount"}]."""
    lines = []
    subtotal = 0.0
    for it in items or []:
        qty = float(it.get("qty") or 0)
        rate = float(it.get("rate") or 0)
        amt = round(qty * rate, 2)
        subtotal += amt
        lines.append(dict(it, amount=amt))
    ded = [{"label": d.get("label", u""), "amount": round(float(d.get("amount") or 0), 2)}
           for d in extra_deductions or []]
    total_ded = round(sum(d["amount"] for d in ded), 2)
    subtotal = round(subtotal, 2)
    return {"lines": lines, "subtotal": subtotal, "extra_deductions": ded,
            "total_deductions": total_ded, "net": round(subtotal - total_ded, 2)}


def render_html(doc, totals, company=u"", project=u"", period=u"", signatures=None):
    """صفحة HTML عربية RTL للطباعة. كل النصوص بتتهرّب (escape)."""
    e = lambda v: html.escape(u"%s" % (v if v is not None else u""))
    rows = []
    for i, l in enumerate(totals["lines"], 1):
        rows.append(u"<tr><td>%d</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
            i, e(l.get("description")), e(l.get("unit")), e(l.get("qty")),
            e(l.get("rate")), e(u"{:,.2f}".format(l["amount"]))))
    ded = [u"<tr><td colspan='5'>%s</td><td>- %s</td></tr>" % (e(d["label"]), e(u"{:,.2f}".format(d["amount"])))
           for d in totals["extra_deductions"]]
    sig = []
    for s in signatures or []:
        sig.append(u"<div class='sig'><div class='role'>%s</div><div class='name'>%s</div><div class='line'></div>"
                   u"<div>التوقيع</div><div>التاريخ: ____________</div></div>" % (e(s.get("role")), e(s.get("name"))))
    return u"""<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<title>%(doc)s</title><style>
body{font-family:Tahoma,Arial;direction:rtl;margin:24px;color:#000}
h1{text-align:center;margin:0 0 4px} .meta{text-align:center;margin-bottom:12px}
table{width:100%%;border-collapse:collapse} td,th{border:1px solid #444;padding:4px;font-size:12px}
th{background:#eee} .tot td{font-weight:bold} .sigs{display:flex;justify-content:space-around;margin-top:40px}
.sig{width:30%%;text-align:center} .line{border-bottom:1px solid #000;height:40px;margin:8px 0}
@media print{body{margin:10mm}}
</style></head><body>
<h1>%(doc)s</h1><div class="meta">%(company)s<br>%(project)s<br>%(period)s</div>
<table><tr><th>م</th><th>البند</th><th>الوحدة</th><th>الكمية</th><th>السعر</th><th>الإجمالي</th></tr>
%(rows)s
<tr class="tot"><td colspan="5">إجمالي الأعمال</td><td>%(subtotal)s</td></tr>
%(ded)s
<tr class="tot"><td colspan="5">صافي المستحق</td><td>%(net)s</td></tr>
</table><div class="sigs">%(sig)s</div></body></html>""" % {
        "doc": e(doc), "company": e(company), "project": e(project), "period": e(period),
        "rows": u"".join(rows), "subtotal": e(u"{:,.2f}".format(totals["subtotal"])),
        "ded": u"".join(ded), "net": e(u"{:,.2f}".format(totals["net"])), "sig": u"".join(sig)}
