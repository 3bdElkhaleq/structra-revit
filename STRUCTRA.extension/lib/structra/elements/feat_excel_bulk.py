# -*- coding: utf-8 -*-
"""تعديل جماعي من إكسل: معاينة الفرق، تأكيد، وبعدين كتابة الكل أو ولا حاجة."""
from structra.elements._common import ok, info, warn, err
from structra import excel, excel_bulk, params
from structra.revit_compat import element_id_int


def _current(doc, els):
    """الحالة الحالية للعناصر اللي في الملف: {id: {param: value}}.

    بيرجّع (out, skipped): أي عنصر رقمه مش مقروء بيتسجل في skipped وبان في التقرير،
    بدل ما يتخطى في صمت.
    """
    out, skipped = {}, []
    for el in els or []:
        try:
            k = u"%s" % (element_id_int(el.Id),)
        except Exception as ex:
            skipped.append(u"%s: %s" % (_el_label(el), ex))
            continue
        row = {"id": k}
        for name, _kind in params.FIELDS:
            try:
                p = el.LookupParameter(name)
                if p is None:
                    continue
                row[name] = p.AsString() if p.StorageType is not None and p.AsString() else p.AsValueString()
            except Exception:
                #  البارامتر موجود بس قيمته مش مقروءة: يتسجل كـ«مش معروف» مش كفراغ
                row[name] = None
                row.setdefault("_unreadable", []).append(name)
        out[k] = row
    return out, skipped


def _el_label(el):
    """وصف قصير للعنصر للتقرير لو رقمه مش مقروء."""
    try:
        return u"%s [%s]" % (el.Name, el.Category.Name)
    except Exception:
        try:
            return u"%s" % (el.Name,)
        except Exception:
            return u"عنصر بدون اسم"


def _confirm(text, title):
    """تأكيد المستخدم قبل أي كتابة."""
    try:
        from System.Windows.Forms import MessageBox, MessageBoxButtons, MessageBoxIcon, DialogResult
        r = MessageBox.Show(text, title, MessageBoxButtons.YesNo, MessageBoxIcon.Warning)
        return r == DialogResult.Yes
    except Exception:
        return False


def run(doc, uidoc, ov):
    ov = ov or {}
    path = (ov.get("path") or u"").strip()
    lines = [u"# تعديل جماعي من إكسل", u""]
    if not path:
        lines.append(u"مفيش ملف محدد — اكتب مسار ملف xlsx/csv في الفورم.")
        warn(u"تعديل إكسل: مفيش ملف")
        return u"\n".join(lines)
    try:
        headers, rows = excel.read_table(path)
    except Exception as ex:
        lines.append(u"مش قادر أقرا الملف: %s" % (ex,))
        err(u"تعديل إكسل: قراءة الملف فشلت")
        return u"\n".join(lines)
    if not rows:
        lines.append(u"الملف فاضي (مفيش صفوف بعد العناوين).")
        return u"\n".join(lines)
    lines.append(u"الملف: %s   |   صفوف: %d   |   أعمدة: %d" % (path, len(rows), len(headers)))
    #  العناصر كلها من الموديل، والمفتاح هو رقم العنصر
    from Autodesk.Revit.DB import FilteredElementCollector
    els = list(FilteredElementCollector(doc).WhereElementIsNotElementType().ToElements())
    cur, skipped = _current(doc, els)
    unreadable = [k for k, r in cur.items() if r.get("_unreadable")]
    if skipped:
        lines.append(u"")
        lines.append(u"## عناصر رقمها مش مقروء (اتخطّت)")
        for s in skipped[:20]:
            lines.append(u"- %s" % (s,))
        lines.append(u"اتخطّى: %d عنصر." % (len(skipped),))
    if unreadable:
        lines.append(u"")
        lines.append(u"## عناصر فيها قيم مش مقروءة (المقارنة عليها مش مضمونة): %d" % (len(unreadable),))
        for k in unreadable[:10]:
            lines.append(u"- %s: %s" % (k, u"، ".join(cur[k].get("_unreadable") or [])))
    incoming = []
    key_cols = (u"ElementId", u"element_id", u"Id", u"id")
    for r in rows:
        #  excel.read_csv/read_xlsx بيرجّعوا dict لكل صف؛ أي شكل تاني (قايمة) بيتحوّل بالعناوين
        d = dict(r) if isinstance(r, dict) else dict(zip(headers, r))
        key = None
        for kc in key_cols:
            if d.get(kc) not in (None, u""):
                key = d.get(kc)
                break
        if key in (None, u""):
            continue
        incoming.append({"id": u"%s" % (key,),
                         **dict((k, v) for k, v in d.items()
                                if k not in key_cols
                                and not (u"%s" % (k,)).startswith(u"__"))})
    diff = excel_bulk.diff_preview(list(cur.values()), incoming)
    n_change = len(diff["change"])
    lines.append(u"")
    lines.append(u"هيتغير: %d   |   زي ما هو: %d   |   مش موجود في الموديل: %d   |   أخطاء: %d"
                 % (n_change, len(diff["same"]), len(diff["missing"]), len(diff["errors"])))
    if diff["errors"]:
        lines.append(u"")
        lines.append(u"## أخطاء في الملف (الصفوف دي هتتخطى)")
        for e in diff["errors"][:20]:
            lines.append(u"- %s" % (e["text"],))
    if diff["missing"]:
        lines.append(u"")
        lines.append(u"## أرقام عناصر مش موجودة في الموديل")
        for m in diff["missing"][:20]:
            lines.append(u"- %s" % (m["key"],))
    if n_change:
        lines.append(u"")
        lines.append(u"## معاينة الفرق (أول ٤٠)")
        lines.append(u"| العنصر | البارامتر | قبل | بعد |")
        lines.append(u"|---|---|---|---|")
        shown = 0
        for c in diff["change"]:
            for col, (old, new) in c["changes"].items():
                if shown >= 40:
                    break
                lines.append(u"| %s | %s | %s | %s |" % (c["key"], col, old if old not in (None, u"") else u"—", new))
                shown += 1
            if shown >= 40:
                lines.append(u"| … | | | |")
                break
    if not n_change:
        lines.append(u"")
        lines.append(u"مافيش أي تغيير — مفيش حاجة هتتكتب.")
        return u"\n".join(lines)

    preview = u"\n".join(lines)
    if not _confirm(u"هيتم تعديل %d عنصر.\nراجع المعاينة في التقرير الأول.\n\nأكمّل؟" % (n_change,),
                    u"STRUCTRA — تعديل جماعي"):
        lines.append(u"")
        lines.append(u"**اتلغى: مفيش أي كتابة اتعملت.**")
        info(u"تعديل إكسل: المستخدم لغى")
        return u"\n".join(lines)

    from Autodesk.Revit.DB import Transaction
    tr = Transaction(doc, u"STRUCTRA — تعديل جماعي")
    tr.Start()
    try:
        by_id, unindexed = {}, 0
        for el in els:
            try:
                by_id[u"%s" % (element_id_int(el.Id),)] = el
            except Exception:
                unindexed += 1

        def apply_one(change, revert=False):
            el = by_id.get(change["key"])
            if el is None:
                raise RuntimeError(u"العنصر %s مش موجود في الموديل" % (change["key"],))
            for col, (old, new) in change["changes"].items():
                p = el.LookupParameter(col)
                if p is None:
                    raise RuntimeError(u"البارامتر %s مش موجود على العنصر %s" % (col, change["key"]))
                val = old if revert else new
                try:
                    if isinstance(val, (int, float)):
                        p.Set(float(val))
                    else:
                        p.Set(u"%s" % (val if val is not None else u"",))
                except Exception as ex:
                    #  السبب الحقيقي يوصل للتقرير، مش «الكتابة رفضت» بس
                    raise RuntimeError(u"كتابة %s = %r على العنصر %s اترفضت: %s"
                                       % (col, val, change["key"], ex))
            return True

        res = excel_bulk.apply_changes(diff["change"], apply_one)
        if not res["ok"]:
            tr.RollBack()
            lines.append(u"")
            lines.append(u"## فشل — اترجع كل حاجة")
            lines.append(u"العنصر اللي فشل: %s   |   السبب: %s" % (res["failed_key"], res["reason"]))
            lines.append(u"اترجّع: %d تغيير. مفيش أي كتابة باقية." % (res["rolled_back"],))
            warn(u"تعديل إكسل: فشل واترجّع")
            return u"\n".join(lines)
        tr.Commit()
        lines.append(u"")
        lines.append(u"**اتكتب %d تغيير واتأكد.**" % (res["written"],))
        if unindexed:
            lines.append(u"عناصر رقمها مش مقروء واتخطّت قبل الكتابة: %d" % (unindexed,))
        ok(u"تعديل إكسل: %d تغيير" % (res["written"],))
    except Exception as ex:
        try:
            if tr.HasStarted():
                tr.RollBack()
        except Exception:
            pass
        lines.append(u"")
        lines.append(u"## خطأ — اترجع كل حاجة: %s" % (ex,))
        err(u"تعديل إكسل: خطأ")
    return u"\n".join(lines)
