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
