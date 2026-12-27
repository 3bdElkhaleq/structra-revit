# -*- coding: utf-8 -*-
"""توافق بين إصدارات ريفيت: ElementId.Value (2024+) مقابل IntegerValue (2023 وأقدم)."""


def element_id_int(eid):
    """يرجّع رقم الـElementId كـ int. لو eid None يرجّع None."""
    if eid is None:
        return None
    try:
        return int(eid.Value)
    except AttributeError:
        return int(eid.IntegerValue)


def make_element_id(n):
    """ElementId من رقم صحيح. ريفيت 2026 شالت ctor الـInt32 وخلّت الـInt64 هو الموجود،
    فبنجرب Int64 الأول، ولو مش موجود (2023) بنرجع للـint."""
    from Autodesk.Revit.DB import ElementId
    try:
        from System import Int64
        return ElementId(Int64(int(n)))
    except Exception:
        return ElementId(int(n))
