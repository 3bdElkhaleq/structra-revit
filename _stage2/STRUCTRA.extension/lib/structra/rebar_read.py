# -*- coding: utf-8 -*-
"""قراءة الحديد من الموديل بشكل موحّد (BBS وخطة القص بيستخدموها)."""
from structra import sheet_out

MARK_NAMES = [u"Mark", u"العلامة", u"STRUCTRA_Bar_Mark", u"Rebar Number", u"Schedule Mark"]
HOST_NAMES = [u"Host Mark", u"علامة العنصر", u"Host"]
DIA_NAMES = [u"Bar Diameter", u"القطر", u"Rebar Bar Diameter"]
LEN_NAMES = [u"Bar Length", u"طول السيخ", u"Cut Length", u"STRUCTRA_Cut_Length"]
QTY_NAMES = [u"Quantity", u"العدد"]
SHAPE_NAMES = [u"Shape", u"الشكل", u"STRUCTRA_Shape_Code", u"Rebar Shape"]


def collect(doc, only_structra=True):
    """[{mark, host, dia_mm, length_mm, qty, shape, a_mm, b_mm, c_mm, _el}]"""
    from Autodesk.Revit.DB import BuiltInCategory, FilteredElementCollector
    out = []
    try:
        rebars = FilteredElementCollector(doc).OfCategory(
            BuiltInCategory.OST_Rebar).WhereElementIsNotElementType().ToElements()
    except Exception:
        return out
    for rb in rebars:
        mark = (sheet_out.get_txt(rb, MARK_NAMES, u"") or u"").strip()
        comments = (sheet_out.get_txt(rb, [u"Comments"], u"") or u"")
        if only_structra and not comments.startswith(u"STRUCTRA-") \
                and not (sheet_out.get_txt(rb, [u"STRUCTRA_Bar_Mark"], u"") or u"").strip():
            continue
        out.append({
            "mark": mark or u"(بدون علامة)",
            "host": (sheet_out.get_txt(rb, HOST_NAMES, u"") or u"").strip(),
            "dia_mm": sheet_out.get_len_mm(rb, DIA_NAMES, None),
            "length_mm": sheet_out.get_len_mm(rb, LEN_NAMES, None),
            "qty": int(sheet_out.get_num(rb, QTY_NAMES, 1) or 1),
            "shape": (sheet_out.get_txt(rb, SHAPE_NAMES, u"") or u"").strip(),
            "a_mm": sheet_out.get_len_mm(rb, [u"STRUCTRA_Dim_A", u"A"], None),
            "b_mm": sheet_out.get_len_mm(rb, [u"STRUCTRA_Dim_B", u"B"], None),
            "c_mm": sheet_out.get_len_mm(rb, [u"STRUCTRA_Dim_C", u"C"], None),
            "_el": rb,
        })
    return out
