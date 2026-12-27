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
