# -*- coding: utf-8 -*-
"""مصدر بيانات المقايسة: ملف إكسل بتاعه، أو العناصر نفسها في الموديل.

الاتنين بيرجعوا نفس الشكل (بنود) عشان محرك المستخلص والتعاقدي/المنفذ ومقاول
الباطن يشتغلوا على أي مصدر. مفيش أرقام بتتخترع: أي خانة ناقصة بتترجع في الأخطاء.
"""
from structra.revit_compat import element_id_int
import os

from structra import boq, mapping, sheet_out


def from_excel(path, cfg=None):
    """(items, errors, headers) من ملف إكسل/CSV."""
    from structra import excel
    if not path:
        return ([], [u"مفيش مسار ملف إكسل"], [])
    if not os.path.exists(path):
        return ([], [u"الملف مش موجود: %s" % (path,)], [])
    try:
        headers, rows = excel.read_table(path)
    except Exception as ex:
        return ([], [u"مش قادر أقرا الملف: %s" % (ex,)], [])
    if not headers:
        return ([], [u"الملف فاضي أو مفيش صف عناوين"], [])
    items, errors = boq.parse_rows(headers, rows, cfg)
    return (items, errors, headers)


def from_model(doc):
    """البنود من العناصر اللي عليها STRUCTRA_BOQ_Item."""
    from Autodesk.Revit.DB import FilteredElementCollector
    items, errors = [], []
    try:
        els = FilteredElementCollector(doc).WhereElementIsNotElementType().ToElements()
    except Exception as ex:
        return ([], [u"مش قادر أقرا العناصر: %s" % (ex,)])
    for el in els:
        item = sheet_out.get_txt(el, [u"STRUCTRA_BOQ_Item"], u"").strip()
        if not item:
            continue
        unit = sheet_out.get_txt(el, [u"STRUCTRA_BOQ_Unit"], u"").strip()
        cq = sheet_out.get_num(el, [u"STRUCTRA_Contract_Qty"], None)
        rate = sheet_out.get_num(el, [u"STRUCTRA_Rate"], None)
        ex_q = sheet_out.get_num(el, [u"STRUCTRA_Executed_Qty"], None)
        prev = sheet_out.get_num(el, [u"STRUCTRA_Previous_Qty"], None)
        ded = sheet_out.get_num(el, [u"STRUCTRA_Deductions"], None)
        ret = sheet_out.get_num(el, [u"STRUCTRA_Retention"], None)
        sub = sheet_out.get_txt(el, [u"STRUCTRA_Subcontractor"], u"").strip()
        if cq is None or rate is None:
            errors.append(u"العنصر %s: الكمية المتعاقد أو الفئة مش مكتوبة عليه" % (element_id_int(el.Id),))
            continue
        items.append({"item": item, "unit": unit or u"—", "contract_qty": cq, "rate": rate,
                      "executed_qty": ex_q, "previous_qty": prev, "month_qty": None,
                      "deductions": ded, "retention": ret, "subcontractor": sub,
                      "notes": u"", "row": element_id_int(el.Id)})
    return (items, errors)


def read(doc, excel_path=None, cfg=None):
    """بيقرا من الإكسل لو فيه مسار، وإلا من الموديل."""
    if excel_path:
        items, errors, headers = from_excel(excel_path, cfg)
        return (items, errors, u"إكسل: %s" % (os.path.basename(excel_path),), headers)
    items, errors = from_model(doc)
    return (items, errors, u"الموديل", [])
