# -*- coding: utf-8 -*-
"""الخرسانة: عدد عربيات الخلطة وأمر التوريد. منطق بايثون بحت.

كل المعاملات (سعة العربية، نسبة الهالك، وقت الرحلة) مدخلات من المستخدم — مفيش قيمة مفترضة مخترعة.
"""
import math


def trips_needed(volume_m3, truck_capacity_m3, waste_pct=0.0):
    """عدد الرحلات = أعلى عدد صحيح من (الحجم × (1 + الهالك%)) ÷ السعة."""
    if not truck_capacity_m3 or float(truck_capacity_m3) <= 0:
        raise ValueError(u"سعة العربية لازم تكون أكبر من صفر")
    if volume_m3 is None or float(volume_m3) < 0:
        raise ValueError(u"الحجم لازم يكون صفر أو أكبر")
    total = float(volume_m3) * (1.0 + float(waste_pct or 0.0) / 100.0)
    return int(math.ceil(total / float(truck_capacity_m3) - 1e-9)) if total > 0 else 0


def trip_schedule(volume_m3, truck_capacity_m3, waste_pct=0.0, start_hour=None,
                  minutes_between=None):
    """جدول الرحلات: حجم كل رحلة (آخر رحلة ممكن تكون أصغر)، وأوقات لو اتحددت بداية وفاصل."""
    n = trips_needed(volume_m3, truck_capacity_m3, waste_pct)
    total = float(volume_m3) * (1.0 + float(waste_pct or 0.0) / 100.0)
    rows = []
    left = total
    for i in range(n):
        load = min(float(truck_capacity_m3), left)
        left -= load
        row = {"trip": i + 1, "load_m3": round(load, 2)}
        if start_hour is not None and minutes_between is not None:
            mins = int(start_hour * 60 + i * minutes_between)
            row["time"] = u"%02d:%02d" % ((mins // 60) % 24, mins % 60)
        rows.append(row)
    return rows


def order_sheet(element_rows, truck_capacity_m3, waste_pct=0.0, mix_label=u"", project=u""):
    """أمر التوريد: element_rows = [{"element", "volume_m3"}]. بيرجّع dict جاهز للعرض."""
    total = sum(float(r.get("volume_m3") or 0) for r in element_rows)
    return {
        "project": project,
        "mix": mix_label,
        "net_volume_m3": round(total, 3),
        "waste_pct": float(waste_pct or 0),
        "order_volume_m3": round(total * (1.0 + float(waste_pct or 0) / 100.0), 3),
        "truck_capacity_m3": float(truck_capacity_m3),
        "trips": trips_needed(total, truck_capacity_m3, waste_pct),
        "lines": [{"element": r.get("element", u""), "volume_m3": round(float(r.get("volume_m3") or 0), 3)}
                  for r in element_rows],
    }
