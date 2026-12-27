# -*- coding: utf-8 -*-
"""قواعد التحقق المشتركة بين الفورم وملف المواصفات.

الفورم وملف الـJSON بيمروا على نفس الدوال دي، فأي مواصفة غلط من أي وكيل AI
بتفشل بنفس رسالة الفورم.
"""
from structra import rebar

MIN_DIA = 6.0
MAX_DIA = 40.0
MIN_FCU = 15.0
MAX_FCU = 80.0
MIN_COVER_CM = 1.5
MAX_COVER_CM = 10.0
MAX_SPACING_MM = 600.0


def bars(text, label, required=True):
    """نص تسليح -> (spec, أخطاء)."""
    raw = u"%s" % (text if text is not None else u"",)
    if not raw.strip():
        return None, ([] if not required else [u"%s مطلوب" % (label,)])
    sp = rebar.parse(raw)
    if not sp.get("ok") or not sp.get("dia_mm"):
        return None, [u"%s: «%s» مش مفهوم — اكتب زي 5 فاي 16 أو فاي 12 كل 15 سم"
                      % (label, raw)]
    errs = []
    d = float(sp["dia_mm"])
    if d < MIN_DIA or d > MAX_DIA:
        errs.append(u"%s: القطر %s مم بره المدى %s–%s مم"
                    % (label, _n(d), _n(MIN_DIA), _n(MAX_DIA)))
    if sp.get("count") is not None and int(sp["count"]) < 1:
        errs.append(u"%s: العدد لازم 1 على الأقل" % (label,))
    if sp.get("spacing_mm") is not None and float(sp["spacing_mm"]) > MAX_SPACING_MM:
        errs.append(u"%s: المسافة %s مم أكبر من %s مم"
                    % (label, _n(sp["spacing_mm"]), _n(MAX_SPACING_MM)))
    return sp, errs


def ties(dia, spacing_cm, label=u"الكانات"):
    """قطر ومسافة الكانة -> (نص قياسي, أخطاء)."""
    errs = []
    has_d = dia not in (None, u"", 0)
    has_s = spacing_cm not in (None, u"", 0)
    if not has_d and not has_s:
        return u"", []
    if has_d != has_s:
        return u"", [u"%s: القطر والمسافة لازم الاتنين مع بعض" % (label,)]
    try:
        d = float(dia)
        s = float(spacing_cm)
    except Exception:
        return u"", [u"%s: أرقام مش مفهومة" % (label,)]
    if d < MIN_DIA or d > MAX_DIA:
        errs.append(u"%s: قطر الكانة %s مم بره المدى" % (label, _n(d)))
    if s <= 0 or s * 10.0 > MAX_SPACING_MM:
        errs.append(u"%s: مسافة الكانة %s سم مش منطقية" % (label, _n(s)))
    return u"T%d@%d" % (int(round(d)), int(round(s * 10.0))), errs


def fcu(v):
    if v in (None, u""):
        return None, []
    try:
        f = float(v)
    except Exception:
        return None, [u"fcu: رقم مش مفهوم"]
    if f < MIN_FCU or f > MAX_FCU:
        return f, [u"fcu: %s بره المدى %s–%s" % (_n(f), _n(MIN_FCU), _n(MAX_FCU))]
    return f, []


def cover_cm(v):
    if v in (None, u""):
        return None, []
    try:
        c = float(v)
    except Exception:
        return None, [u"الغطاء: رقم مش مفهوم"]
    if c < MIN_COVER_CM or c > MAX_COVER_CM:
        return c, [u"الغطاء: %s سم بره المدى %s–%s سم"
                   % (_n(c), _n(MIN_COVER_CM), _n(MAX_COVER_CM))]
    return c, []


def _n(v):
    try:
        v = float(v)
    except Exception:
        return u"%s" % (v,)
    return (u"%d" % int(round(v))) if abs(v - round(v)) < 0.01 else (u"%.2f" % (v,))
