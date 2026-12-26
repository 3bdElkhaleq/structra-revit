# -*- coding: utf-8 -*-
"""طول التماسك Ld — معادلة الكود المصري (56-4) من صفحات مرجع صاحب الشغل.

Ld = α · β · η · (Fy / γs) / (4 · Fbu) · φ

  γs = 1.15  (معامل أمان الصلب)
  η  = 1.3   للأسياخ العلوية اللي تحتها خرسانة أكثر من 300 مم، وغير كده 1.0
  α  = حسب حالة نهاية السيخ (من جدول الكود) — مش معطى في الصفحات → None
  β  = حسب حالة السطح (نتوءات/ملساء) — من جدول الكود → None
  Fbu = إجهاد التماسك التصميمي
  φ  = قطر السيخ

لو α أو β أو Fbu مش متحددين: الدالة بترجع None ومعاها سبب النقص —
مفيش رقم مخترع، والاستخدام بيفضل متوقف لحد ما تتحدد.
المصدر: صفحات مرجع صاحب الشغل (مش نص الكود الرسمي).
"""

GAMMA_S = 1.15
ETA_TOP = 1.3
ETA_NORMAL = 1.0


def eta(top_bar, cover_below_mm):
    """η حسب موضع السيخ."""
    if top_bar and cover_below_mm is not None and float(cover_below_mm) > 300.0:
        return ETA_TOP
    return ETA_NORMAL


def compute_ld(phi_mm, fy, fbu, alpha=None, beta=None, top_bar=False,
               cover_below_mm=None, gamma_s=GAMMA_S):
    """يرجع (Ld بالمليمتر أو None, سبب النقص أو None)."""
    missing = []
    if alpha is None:
        missing.append(u"α (حالة نهاية السيخ)")
    if beta is None:
        missing.append(u"β (حالة سطح السيخ)")
    if fbu in (None, 0):
        missing.append(u"Fbu (إجهاد التماسك)")
    if phi_mm in (None, 0):
        missing.append(u"φ (قطر السيخ)")
    if fy in (None, 0):
        missing.append(u"Fy (إجهاد خضوع الصلب)")
    if missing:
        return None, u"ناقص: " + u"، ".join(missing)
    e = eta(top_bar, cover_below_mm)
    ld = float(alpha) * float(beta) * e * (float(fy) / float(gamma_s)) / (4.0 * float(fbu)) * float(phi_mm)
    return ld, None


def bar_weight_kg_per_m(dia_mm):
    """وزن المتر: W = D² / 162 (من صفحات المرجع)."""
    try:
        return (float(dia_mm) ** 2) / 162.0
    except Exception:
        return None


def bars_per_tonne(dia_mm):
    w = bar_weight_kg_per_m(dia_mm)
    if not w:
        return None
    return 1000.0 / w
