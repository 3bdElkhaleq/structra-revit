# -*- coding: utf-8 -*-
"""طول التماسك Ld — معادلة الكود المصري (56-4) من صفحات مرجع صاحب الشغل.

Ld = α · β · η · (Fy / γs) / (4 · Fbu) · φ

  γs = 1.15  (معامل أمان الصلب) — متحقق من الصفحات
  η  = 1.3   للأسياخ العلوية اللي تحتها خرسانة أكثر من 300 مم، وغير كده 1.0 — متحقق من الصفحات
  α  = حسب حالة نهاية السيخ — مصدر ثانوي
  β  = حسب حالة السطح ووضع السيخ — مصدر ثانوي
  Fbu = 0.30 · √(fcu/γc) — مصدر ثانوي
  φ  = قطر السيخ

الثوابت المصدر الثانوي موجودة في STRUCTRA_ecp203.json بحالة (status).
لو قيمة مش متحددة الدالة بترجع None ومعاها سبب النقص — مفيش رقم مخترع.
ld_detail() بيرجّع الرقم مع قائمة اللي «مش متأكد» عشان التقرير يكتبها.
"""

GAMMA_S = 1.15
GAMMA_C = 1.5
ETA_TOP = 1.3
ETA_NORMAL = 1.0
TOP_COVER_LIMIT_MM = 300.0


def eta(top_bar, cover_below_mm):
    """η حسب موضع السيخ."""
    if top_bar and cover_below_mm is not None and float(cover_below_mm) > TOP_COVER_LIMIT_MM:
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


def fbu_from_fcu(fcu, gamma_c=GAMMA_C):
    """Fbu = 0.30 · √(fcu / γc) — مصدر ثانوي."""
    if not fcu or float(fcu) <= 0:
        return None
    return 0.30 * (float(fcu) / float(gamma_c)) ** 0.5


def beta_for(deformed=True, compression=False):
    """β حسب نوع السيخ ووضعه — مصدر ثانوي. None لو الحالة مش معروفة."""
    if compression:
        return 0.45 if deformed else None
    return 0.75 if deformed else 1.0


def min_ld_mm(phi_mm):
    """أقل Ld = max(40φ, 300 مم) — مصدر ثانوي."""
    return max(40.0 * float(phi_mm), 300.0)


#  المصادر الثانوية اللي لازم تتراجع مع نص الكود قبل الاعتماد
UNVERIFIED_ITEMS = ["Fbu", "beta", "alpha", "min_ld"]


def ld_detail(phi_mm, fy, fcu, deformed=True, compression=False, alpha=1.0,
              top_bar=False, cover_below_mm=None, gamma_s=GAMMA_S, gamma_c=GAMMA_C):
    """Ld كامل مع التفاصيل. بيرجّع dict:
    ld_mm (المعادلة)، min_ld_mm، ld_used_mm (الأكبر من المعادلة والحد الأدنى)،
    factors، unverified (قائمة اللي مصدرها ثانوي)، error (لو فيه ناقص)."""
    out = {"ld_mm": None, "min_ld_mm": None, "ld_used_mm": None,
           "factors": {}, "unverified": [], "error": None}
    fbu = fbu_from_fcu(fcu, gamma_c)
    beta = beta_for(deformed, compression)
    if not phi_mm or not fy or fbu is None or beta is None or alpha is None:
        out["error"] = u"ناقص: قطر السيخ أو Fy أو fcu أو حالة السيخ"
        return out
    ld, _ = compute_ld(phi_mm, fy, fbu, alpha=alpha, beta=beta, top_bar=top_bar,
                       cover_below_mm=cover_below_mm, gamma_s=gamma_s)
    mn = min_ld_mm(phi_mm)
    out["ld_mm"] = ld
    out["min_ld_mm"] = mn
    out["ld_used_mm"] = max(ld, mn)
    out["factors"] = {"alpha": alpha, "beta": beta,
                      "eta": eta(top_bar, cover_below_mm), "gamma_s": gamma_s,
                      "fbu": round(fbu, 4), "gamma_c": gamma_c}
    out["unverified"] = list(UNVERIFIED_ITEMS)
    return out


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
