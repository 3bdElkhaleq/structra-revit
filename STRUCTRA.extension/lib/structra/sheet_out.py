# -*- coding: utf-8 -*-
"""كتابة تقرير جدولي على شيت ريفيت + قراءة قيم من العناصر.

كل تقرير بيتعمل في Drafting View باسم ثابت: لو موجود بيتشال ويتعمل من جديد،
فالتشغيل التاني بيدي نفس النتيجة (مفيش جدولين ولا نصوص متراكمة).
"""
from structra.logs import swallowed
from structra.units import MM_PER_FT
from structra.revit_compat import make_element_id
import os

from Autodesk.Revit.DB import (FilteredElementCollector, Transaction, ViewDrafting, XYZ,
                               ElementId, PDFExportOptions, ViewSheet, View, Viewport,
                               ViewFamilyType)

try:
    from System.Collections.Generic import List
except Exception:
    List = list


def get_num(el, names, default=None):
    """يقرا رقم من أول بارامتر موجود (AsDouble)."""
    try:
        from structra.elements import _common
        p = _common.get_param(el, names)
        if p is None:
            return default
        try:
            if not p.HasValue():
                return default
        except Exception as _ex:
            swallowed(u"sheet_out.py:30", _ex)
        try:
            return float(p.AsDouble())
        except Exception:
            try:
                return float(p.AsInteger())
            except Exception:
                return default
    except Exception:
        return default


def get_len_mm(el, names, default=None):
    """يقرا طول من العنصر ويرجعه بالمليمتر (مهما كانت وحدة ريفيت الداخلية)."""
    v = get_num(el, names, None)
    if v is None:
        return default
    return v * MM_PER_FT


def get_txt(el, names, default=u""):
    try:
        from structra.elements import _common
        p = _common.get_param(el, names)
        if p is None:
            return default
        try:
            if not p.HasValue():
                return default
        except Exception as _ex:
            swallowed(u"sheet_out.py:60", _ex)
        try:
            s = p.AsString()
            if s:
                return s
        except Exception as _ex:
            swallowed(u"sheet_out.py:66", _ex)
        try:
            return p.AsValueString() or default
        except Exception:
            return default
    except Exception:
        return default


def drafting_view(doc, name):
    """Drafting View باسم ثابت: يشيل القديم ويعمل جديد. بيرجع العرض أو None."""
    try:
        for v in FilteredElementCollector(doc).OfClass(ViewDrafting).ToElements():
            try:
                if (v.Name or u"").strip() == name.strip():
                    doc.Delete(v.Id)
            except Exception as _ex:
                swallowed(u"sheet_out.py:83", _ex)
    except Exception as _ex:
        swallowed(u"sheet_out.py:85", _ex)
    try:
        vft = None
        for t in FilteredElementCollector(doc).OfClass(ViewFamilyType).ToElements():
            try:
                if u"drafting" in (t.ViewFamily.ToString() or u"").lower():
                    vft = t
                    break
            except Exception as _ex:
                swallowed(u"sheet_out.py:94", _ex)
        if vft is None:
            return None
        v = ViewDrafting.Create(doc, vft.Id)
        try:
            v.Name = name
        except Exception as _ex:
            swallowed(u"sheet_out.py:101", _ex)
        return v
    except Exception:
        return None


def sheet_for(doc, number, name):
    """شيت برقم ثابت: موجود → يرجعه، مش موجود → يعمله بتايتل بلوك A1."""
    from structra.elements import _common
    sh = _common.sheet_by_number(number)
    if sh is not None:
        return sh
    sym = _common.titleblock_symbol([u"A1", u"A1 metric", u"مترية"])
    if sym is None:
        return None
    sh = ViewSheet.Create(doc, sym.Id)
    try:
        sh.SheetNumber = number
        sh.SheetName = name
    except Exception as _ex:
        swallowed(u"sheet_out.py:121", _ex)
    return sh


def place(doc, sheet, view, x_mm=20.0, y_mm=20.0):
    try:
        return Viewport.Create(doc, sheet.Id, view.Id, XYZ(x_mm / MM_PER_FT, y_mm / MM_PER_FT, 0.0))
    except Exception:
        return None


def write_table(doc, name, title, rows, headers, col_w, row_h=8.0, x0=20.0, y_top=270.0,
                notes=None, sheet_number=None, sheet_name=None):
    """يرسم تقرير جدولي في Drafting View ويحطه على شيت. بيرجع dict بالنتيجة."""
    from structra.elements import _common
    out = {"view": None, "sheet": None, "rows": 0}
    v = drafting_view(doc, name)
    if v is None:
        out["error"] = u"مفيش View Family Type للـ Drafting — اعمل Drafting View مرة في المشروع."
        return out
    table_rows = [list(headers)] + [[u"%s" % (c,) for c in r] for r in (rows or [])]
    if notes:
        table_rows.append([])
        for n in notes:
            table_rows.append([u"%s" % (n,)])
    _common.draw_table(v, x0, y_top, col_w, row_h, table_rows, header_rows=1)
    out["view"] = v
    out["rows"] = len(rows or [])
    if sheet_number:
        sh = sheet_for(doc, sheet_number, sheet_name or title)
        if sh is not None:
            place(doc, sh, v, 20.0, 20.0)
            out["sheet"] = sh
    return out


def export_pdf(doc, folder, sheet_ids, name=u""):
    """تصدير شيتات PDF. بيرجع (تم؟, مسار/رسالة)."""
    if not folder:
        return (False, u"مفيش مجلد تصدير متحدد")
    try:
        if not os.path.isdir(folder):
            os.makedirs(folder)
    except Exception as ex:
        return (False, u"مش قادر أعمل المجلد: %s" % (ex,))
    try:
        opts = PDFExportOptions()
        try:
            opts.FileName = name or u"STRUCTRA"
            opts.Combine = False
        except Exception as _ex:
            swallowed(u"sheet_out.py:172", _ex)
        doc.Export(folder, List([make_element_id(i) for i in sheet_ids]), opts)
        return (True, folder)
    except Exception as ex:
        return (False, u"تصدير PDF فشل: %s" % (ex,))


def export_csv(path, headers, rows):
    """تصدير CSV بترميز UTF-8 مع BOM (يفتح عربي في إكسل)."""
    import io
    try:
        d = os.path.dirname(path)
        if d and not os.path.isdir(d):
            os.makedirs(d)
        with io.open(path, "w", encoding="utf-8-sig", newline="") as f:
            f.write(u",".join([u'"%s"' % (h,) for h in headers]) + u"\n")
            for r in rows:
                f.write(u",".join([u'"%s"' % (c if c is not None else u"",) for c in r]) + u"\n")
        return path
    except Exception:
        return None
