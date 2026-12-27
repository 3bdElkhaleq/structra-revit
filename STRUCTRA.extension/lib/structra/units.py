# -*- coding: utf-8 -*-
"""الوحدات: كل الواجهة بالمتر/السم/الملي، والتحويل جوه الكود بس.

ريفيت بيتعامل بالقدم جوّه، فمفيش أي قدم أو بوصة بتظهر للمستخدم في أي مكان.
"""
try:
    from Autodesk.Revit.DB import UnitUtils, UnitTypeId
    _HAVE_UNITS = True
except Exception:
    UnitUtils = None
    UnitTypeId = None
    _HAVE_UNITS = False

MM_PER_FT = 304.8


def mm_to_internal(value_mm):
    """مليمتر -> وحدة ريفيت الداخلية (UnitUtils، ومعاه fallback)."""
    if _HAVE_UNITS:
        try:
            return UnitUtils.ConvertToInternalUnits(float(value_mm), UnitTypeId.Millimeters)
        except Exception:
            pass
    return float(value_mm) / MM_PER_FT


def internal_to_mm(value):
    """وحدة ريفيت الداخلية -> مليمتر."""
    if _HAVE_UNITS:
        try:
            return UnitUtils.ConvertFromInternalUnits(float(value), UnitTypeId.Millimeters)
        except Exception:
            pass
    return float(value) * MM_PER_FT


UNITS = {"mm": 1.0, "cm": 10.0, "m": 1000.0}


def to_mm(value, unit):
    """قيمة بوحدة المستخدم -> مليمتر."""
    try:
        return float(value) * UNITS.get((unit or "mm").strip().lower(), 1.0)
    except Exception:
        return None


def from_mm(value_mm, unit):
    try:
        return float(value_mm) / UNITS.get((unit or "mm").strip().lower(), 1.0)
    except Exception:
        return None


def show_len(value_mm, unit="mm", digits=0):
    """نص للعرض بالمتر/السم/الملي (مفيش قدم ولا بوصة)."""
    v = from_mm(value_mm, unit)
    if v is None:
        return u"?"
    return (u"%." + str(int(digits)) + u"f") % v + u" " + unit


SQ_FT_PER_M2 = 10.763910416709722


def m2_to_internal(value_m2):
    """متر مربع -> وحدة ريفيت الداخلية للمساحة (قدم²).

    بارامتر المساحة في ريفيت وحدته قدم²، فكتابة م² مباشرة غلط بمعامل 10.76.
    """
    if _HAVE_UNITS:
        try:
            return UnitUtils.ConvertToInternalUnits(float(value_m2), UnitTypeId.SquareMeters)
        except Exception:
            pass
    return float(value_m2) * SQ_FT_PER_M2


def internal_to_m2(value):
    """وحدة ريفيت الداخلية للمساحة -> متر مربع."""
    if _HAVE_UNITS:
        try:
            return UnitUtils.ConvertFromInternalUnits(float(value), UnitTypeId.SquareMeters)
        except Exception:
            pass
    return float(value) / SQ_FT_PER_M2
