# -*- coding: utf-8 -*-
"""تخطيط لوحة A1 زي مكتب فني مصري: برواز، مناطق، تايتل بلوك، جدول BBS، عمود ملاحظات.

كله حسابات بالمليمتر ومن غير ريفيت — عشان يتختبر ويتعاين قبل ما يتنفّذ.
"""

#  مقاسات قياسية للوحة A1
A1 = (841.0, 594.0)
INSET = 10.0            #  البرواز جوه الحد بـ10 مم
TB_W, TB_H = 180.0, 60.0     #  التايتل بلوك (تحت يمين)
BBS_W, BBS_H = 400.0, 60.0   #  جدول BBS (شمال التايتل بلوك)
NOTES_W = 150.0              #  عمود الملاحظات (شمال، من فوق)
ZONE_COLS, ZONE_ROWS = 8, 6  #  1-8 أفقي، A-F رأسي
ZONE_STRIP = 6.0             #  شريط المناطق جوه البرواز

#  مقاييس الرسم القياسية المسموح بيها
SCALES = [5, 10, 15, 20, 25, 50, 100]

#  أحجام النص على الشيت بالمليمتر (مفيش أصغر من ٢.٥)
TXT_NOTE = 2.5
TXT_DIM = 2.5
TXT_TITLE = 5.0
TXT_TABLE = 2.5


def frame(width=A1[0], height=A1[1], inset=INSET):
    """مستطيلات اللوحة: البرواز، التايتل بلوك، BBS، الملاحظات، مساحة الرسم.

    المقاسات نسبية من مقاس الشيت عشان A1 و A3 يشتغلوا بنفس الكود.
    """
    #  البرواز على الحد، وشريط المناطق (٦ مم) جواه: كل الأجزاء بتبدأ بعده
    bx0, by0 = inset, inset
    bx1, by1 = width - inset, height - inset
    x0, y0 = bx0 + ZONE_STRIP, by0 + ZONE_STRIP
    x1, y1 = bx1 - ZONE_STRIP, by1 - ZONE_STRIP
    tb_w = round(width * 0.235)
    tb_h = round(height * 0.125)
    bbs_w = round(width * 0.48)
    bbs_h = tb_h
    tb = (x1 - tb_w, y0, x1, y0 + tb_h)
    bbs = (tb[0] - bbs_w, y0, tb[0], y0 + bbs_h)
    #  عمود الملاحظات: ١٥٠ مم على A1 و٩٠ مم على A3 (عشان مساحة الرسم تكفي عرضين)
    notes_w = NOTES_W if width >= 600 else 90.0
    notes = (x0 + ZONE_STRIP, bbs[3] + 8.0, x0 + ZONE_STRIP + notes_w, y1 - ZONE_STRIP)
    drawing = (notes[2] + 10.0, bbs[3] + 8.0, x1 - ZONE_STRIP, y1 - ZONE_STRIP)
    return {
        "size": (width, height),
        "border": (bx0, by0, bx1, by1),
        "title_block": tb,
        "bbs": bbs,
        "notes": notes,
        "drawing": drawing,
    }


def zone_marks(width=A1[0], height=A1[1], inset=INSET):
    """شرطات وأرقام المناطق على البرواز: 1-8 فوق وتحت، A-F يمين وشمال."""
    out = []
    x0, y0, x1, y1 = inset, inset, width - inset, height - inset
    for i in range(ZONE_COLS):
        a = x0 + (x1 - x0) * i / float(ZONE_COLS)
        b = x0 + (x1 - x0) * (i + 1) / float(ZONE_COLS)
        mid = (a + b) / 2.0
        if i:
            out.append(("line", (a, y0), (a, y0 + ZONE_STRIP)))
            out.append(("line", (a, y1 - ZONE_STRIP), (a, y1)))
        label = u"%d" % (i + 1,)
        out.append(("text", (mid, y0 + ZONE_STRIP / 2.0), label))
        out.append(("text", (mid, y1 - ZONE_STRIP / 2.0), label))
    for i in range(ZONE_ROWS):
        a = y0 + (y1 - y0) * i / float(ZONE_ROWS)
        b = y0 + (y1 - y0) * (i + 1) / float(ZONE_ROWS)
        mid = (a + b) / 2.0
        if i:
            out.append(("line", (x0, a), (x0 + ZONE_STRIP, a)))
            out.append(("line", (x1 - ZONE_STRIP, a), (x1, a)))
        label = u"%s" % (chr(ord("A") + i),)
        out.append(("text", (x0 + ZONE_STRIP / 2.0, mid), label))
        out.append(("text", (x1 - ZONE_STRIP / 2.0, mid), label))
    return out


#  صفوف التايتل بلوك: (المفتاح, العنوان العربي)
TB_FIELDS = [
    ("project", u"المشروع"),
    ("element", u"العنصر"),
    ("scale", u"المقياس"),
    ("date", u"التاريخ"),
    ("revision", u"المراجعة"),
    ("sheet_no", u"رقم اللوحة"),
    ("drawn", u"رسم"),
    ("checked", u"راجع"),
]


def title_block(rect, values):
    """خلايا التايتل بلوك: عمودين × ٤ صفوف، حشو ٣ مم من كل حد.

    كل خلية: عنوان صغير فوق، وقيمة تحته — مفيش نص على خط التقسيم.
    """
    x0, y0, x1, y1 = rect
    pad = 3.0
    rows, cols = 4, 2
    cw = (x1 - x0) / float(cols)
    rh = (y1 - y0) / float(rows)
    lines = [((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)),
             ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))]
    for r in range(1, rows):
        lines.append(((x0, y0 + rh * r), (x1, y0 + rh * r)))
    lines.append(((x0 + cw, y0), (x0 + cw, y1)))
    cells = []
    for idx, (key, label) in enumerate(TB_FIELDS):
        col = idx % cols
        row = idx // cols
        cx0 = x0 + cw * col
        cy0 = y1 - rh * (row + 1)
        #  سطر واحد لكل خلية: «العنوان: القيمة» — مفيش تراكب
        _maxch = max(6, min(20, int((cw - 2 * pad) / 2.0)))
        _val = u"%s" % (values.get(key, u"") or u"—")
        _line = u"%s: %s" % (label, _val)
        if len(_line) > _maxch:
            _line = _line[:_maxch - 1] + u"…"
        cells.append({"key": key, "label": label, "value": _val, "line": _line,
                      "xy": (cx0 + cw - pad, cy0 + rh / 2.0 - 1.0)})
    return cells, lines


#  أعمدة جدول BBS: (المفتاح, العنوان, العرض مم)
BBS_COLS = [
    ("mark", u"العلامة", 46.0),
    ("dia", u"القطر", 40.0),
    ("shape", u"الشكل", 44.0),
    ("a", u"A", 38.0),
    ("b", u"B", 38.0),
    ("c", u"C", 38.0),
    ("length", u"الطول", 44.0),
    ("count", u"العدد", 36.0),
    ("total", u"الطول الكلي", 46.0),
    ("weight", u"الوزن كجم", 30.0),
]


BBS_COLS_NARROW = [
    ("mark", u"العلامة", 46.0),
    ("dia", u"القطر", 34.0),
    ("length", u"الطول", 34.0),
    ("count", u"العدد", 28.0),
    ("total", u"كلي م", 30.0),
    ("weight", u"كجم", 26.0),
]


def diameter_totals(rows):
    """إجماليات لكل قطر + إجمالي عام، محسوبة من نفس صفوف العلامات.

    مفيش حساب تاني: بنجمع الطول والعدد والوزن اللي في الصفوف نفسها،
    فالرقمين مستحيل يختلفوا.
    """
    per = {}
    tot_len = tot_cnt = tot_kg = 0.0
    for r in rows or []:
        try:
            dia = u"%s" % (r.get("dia") or u"")
            L = float(r.get("length") or 0)
            n = float(r.get("count") or 0)
            w = float(r.get("weight") or 0)
        except Exception:
            continue
        if not dia or L <= 0 or n <= 0:
            continue
        #  بنجمع الأرقام المطبوعة نفسها (الطول الكلي والوزن) مش بنعيد حسابها،
        #  عشان الإجمالي مايختلفش أبداً عن مجموع العلامات بسبب التقريب.
        try:
            printed_m = float(r.get("total"))
        except Exception:
            printed_m = L * n / 1000.0
        d = per.setdefault(dia, {"dia": dia, "length_m": 0.0, "count": 0, "weight_kg": 0.0})
        d["length_m"] += printed_m
        d["count"] += int(n)
        d["weight_kg"] += w
        tot_len += printed_m
        tot_cnt += int(n)
        tot_kg += w
    out = [per[k] for k in sorted(per.keys())]
    return out, {"length_m": tot_len, "count": int(tot_cnt), "weight_kg": tot_kg}


def totals_rows(rows):
    """صفوف جدول الإجماليات جاهزة للرسم/التقرير (نفس شكل صفوف العلامات)."""
    per, grand = diameter_totals(rows)
    out = []
    for d in per:
        out.append({"mark": u"إجمالي %s" % (d["dia"],), "dia": d["dia"], "length": u"—",
                    "count": u"%d" % (d["count"],), "total": u"%.1f" % (d["length_m"],),
                    "weight": u"%.1f" % (d["weight_kg"],)})
    out.append({"mark": u"الإجمالي العام", "dia": u"—", "length": u"—",
                "count": u"%d" % (grand["count"],), "total": u"%.1f" % (grand["length_m"],),
                "weight": u"%.1f" % (grand["weight_kg"],)})
    return out, grand


def bbs_table(rect, rows):
    """جدول BBS: عنوان + صفوف، والعرض الكلي = عرض المستطيل.

    على الشيتات الضيقة (A3) بنستخدم أعمدة أقل عشان النص مايتزاحمش.
    """
    x0, y0, x1, y1 = rect
    cols = BBS_COLS if (x1 - x0) >= 260.0 else BBS_COLS_NARROW
    total_w = sum(c[2] for c in cols)
    k = (x1 - x0) / total_w
    widths = [c[2] * k for c in cols]
    head_h = 7.0
    row_h = min(6.0, max(3.5, (y1 - y0 - head_h) / float(max(1, len(rows) + 1))))
    out = {"cols": cols, "header": [c[1] for c in cols], "widths": widths,
           "x0": x0, "y_head": y1 - head_h, "row_h": row_h,
           "rows": [], "title": u"جدول حصر الحديد"}
    for r in rows:
        out["rows"].append([r.get(c[0], u"") for c in cols])
    return out


def bar_weight_kg(dia_mm, length_mm, count=1):
    """وزن السيخ: القطر²/162 كجم لكل متر (المعادلة المتعارف عليها للحديد)."""
    if not dia_mm or not length_mm:
        return 0.0
    per_m = (float(dia_mm) ** 2) / 162.0
    return per_m * (float(length_mm) / 1000.0) * int(count or 1)


def auto_scale(max_dim_mm, area_w, area_h, fill=0.78):
    """أكبر مقياس قياسي يخلي العنصر يملأ مساحة الرسم (مش أصغر من اللازم)."""
    if not max_dim_mm or max_dim_mm <= 0:
        return 50
    avail = max(1.0, min(area_w, area_h) * fill)
    for sc in SCALES:
        if max_dim_mm / float(sc) <= avail:
            return sc
    return SCALES[-1]


def fits_readable(max_dim_mm, area_w, area_h, fill=0.78):
    """هل العنصر يملأ المساحة بمقياس مقروء (١:١٠٠ أقصى)؟"""
    return max_dim_mm / float(SCALES[-1]) <= max(1.0, min(area_w, area_h) * fill)


def view_slots(drawing_rect, count=2, gap=12.0, side_by_side=None):
    """أماكن العروض: جنب بعض لو المساحة أعرض من ارتفاعها، وإلا فوق بعض."""
    x0, y0, x1, y1 = drawing_rect
    w, h = x1 - x0, y1 - y0
    if side_by_side is None:
        side_by_side = w >= h * 1.15
    out = []
    if side_by_side:
        cw = (w - gap * (count - 1)) / float(max(1, count))
        for i in range(count):
            left = x0 + i * (cw + gap)
            out.append((left, y0, left + cw, y1))
    else:
        ch = (h - gap * (count - 1)) / float(max(1, count))
        for i in range(count):
            top = y1 - i * (ch + gap)
            out.append((x0, top - ch, x1, top))
    return out


def _split_ar_latin(txt):
    """يفصل النص العربي عن القيم اللاتينية/الأرقام في سطرين منفصلين.

    النص المختلط (عربي + لاتيني) بيتراكب في الرسم، فبنفصله.
    """
    import re as _re
    parts = _re.findall(r"[\u0600-\u06ff\s:،؛.\-]+|[A-Za-z0-9@=×./%\s.\-]+", txt or u"")
    ar = u"".join(p for p in parts if _re.search(r"[\u0600-\u06ff]", p)).strip()
    la = u"".join(p for p in parts if not _re.search(r"[\u0600-\u06ff]", p)).strip()
    return ar, la


def notes_block(rect, notes, line_mm=5.2):
    """عمود الملاحظات: عنوان + بنود مرقّمة، العربي في سطر والقيم في سطر تحته."""
    x0, y0, x1, y1 = rect
    out = [{"text": u"ملاحظات / NOTES", "xy": (x1 - 2.0, y1 - 6.0), "bold": True}]
    y = y1 - 15.0
    for i, n in enumerate(notes):
        ar, la = _split_ar_latin(n)
        num = u"\u200f%d." % (i + 1,)
        lines = []
        if ar:
            lines.append(u"%s %s" % (num, ar))
        elif la:
            lines.append(u"%s %s" % (num, la))
        if la and ar:
            lines.append(u"\u200f   %s" % (la,))
        elif la and not ar:
            pass
        for ln in lines:
            if y < y0 + 4.0:
                return out
            out.append({"text": ln, "xy": (x1 - 4.0, y), "bold": False})
            y -= line_mm
    return out


def level_marker(xy, name, elev_m, size=6.0):
    """علامة منسوب: مثلث + اسم المنسوب + القيمة."""
    x, y = xy
    tri = [("line", (x - size, y), (x, y + size)),
           ("line", (x, y + size), (x + size, y)),
           ("line", (x + size, y), (x - size, y))]
    txt = u"%s" % (name or u"",)
    val = u"—" if elev_m is None else u"%.2f" % (elev_m,)
    return tri + [("text", (x, y + size + 3.0), txt), ("text", (x, y - 4.0), val)]


def bar_shape_sketch(rect, a_mm=None, b_mm=None, c_mm=None):
    """رسم مبسّط لشكل السيخ (مستقيم/بكوع/بخطافين) جوه مستطيل صغير.

    بيرجع خطوط بالمليمتر. الشكل من الأبعاد اللي على السيخ مش من التخمين.
    """
    x0, y0, x1, y1 = rect
    w, h = x1 - x0, y1 - y0
    pad = 1.5
    y_mid = y0 + h / 2.0
    if b_mm and c_mm:
        #  خطافين: U
        return [((x0 + pad, y1 - pad), (x0 + pad, y0 + pad)),
                ((x0 + pad, y0 + pad), (x1 - pad, y0 + pad)),
                ((x1 - pad, y0 + pad), (x1 - pad, y1 - pad))]
    if b_mm:
        #  كوع L
        return [((x0 + pad, y1 - pad), (x0 + pad, y0 + pad)),
                ((x0 + pad, y0 + pad), (x1 - pad, y0 + pad))]
    return [((x0 + pad, y_mid), (x1 - pad, y_mid))]


def sheet_choice(drawing_rect, max_dim_mm, sizes=None):
    """مقاس الشيت: A1 لو العنصر بيملاها بمقياس مقروء، وإلا A3 مع السبب."""
    sizes = sizes or {"A1": (841.0, 594.0), "A3": (420.0, 297.0)}
    w = drawing_rect[2] - drawing_rect[0]
    h = drawing_rect[3] - drawing_rect[1]
    for name in ("A1", "A3"):
        sw, sh = sizes[name]
        f = frame(sw, sh)
        dr = f["drawing"]
        dw = dr[2] - dr[0]
        dh = dr[3] - dr[1]
        #  عرضين جنب بعض: كل عرض بياخد نص العرض المتاح
        slot_w = (dw - 12.0) / 2.0 if dw >= dh * 1.15 else dw
        slot_h = dh if dw >= dh * 1.15 else (dh - 12.0) / 2.0
        sc = auto_scale(max_dim_mm, slot_w, slot_h)
        side = max_dim_mm / float(sc)
        used = (side * side) / max(1.0, slot_w * slot_h)
        if used >= 0.35:
            return name, sc, u"%s: العنصر بيملا %.0f%% من خانته عند 1:%d" % (name, used * 100, sc)
    f3 = frame(sizes["A3"][0], sizes["A3"][1])["drawing"]
    w3 = (f3[2] - f3[0] - 12.0) / 2.0
    h3 = f3[3] - f3[1]
    return ("A3", auto_scale(max_dim_mm, w3, h3),
            u"العنصر صغير على A1 بمقياس مقروء (أقل من ٣٥٪ من خانته) — نزلنا A3")


def bar_bending_detail(rect, mark=u"", dia_mm=16, a_mm=None, b_mm=None, c_mm=None):
    """تفصيلة شكل السيخ: رسم + الأطوال + العلامة (زي جدول الأشكال في الشوب دروينج)."""
    x0, y0, x1, y1 = rect
    out = {"lines": [], "texts": []}
    pad = 6.0
    head = 8.0
    box = (x0 + pad, y0 + pad, x1 - pad, y1 - head - pad)
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)),
                 ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        out["lines"].append((a, b))
    #  الشكل نفسه: مستقيم / L / U حسب الأبعاد المتاحة
    bw, bh = box[2] - box[0], box[3] - box[1]
    if b_mm and c_mm:
        #  U بخطافين: الأرجل على الجانبين بطول B و C
        _leg = min(bh * 0.55, 12.0)
        pts = [(box[0] + 5, box[3] - 3), (box[0] + 5, box[1] + 3 + _leg),
               (box[2] - 5, box[1] + 3 + _leg), (box[2] - 5, box[3] - 3)]
        out["texts"].append((u"%d" % (int(b_mm),), (box[0] + 5, box[1] + 1)))
        out["texts"].append((u"%d" % (int(c_mm),), (box[2] - 5, box[1] + 1)))
    elif b_mm:
        pts = [(box[0] + 5, box[3] - 3), (box[0] + 5, box[1] + 3),
               (box[2] - 5, box[1] + 3)]
    else:
        pts = [(box[0] + 5, (box[1] + box[3]) / 2.0), (box[2] - 5, (box[1] + box[3]) / 2.0)]
    for i in range(len(pts) - 1):
        out["lines"].append((pts[i], pts[i + 1]))
    out["texts"].append((u"%s — T%d" % (mark or u"", dia_mm), ((x0 + x1) / 2.0, y1 - 5.0)))
    dims = []
    if a_mm:
        dims.append(u"A=%d" % (a_mm,))
    if b_mm:
        dims.append(u"B=%d" % (b_mm,))
    if c_mm:
        dims.append(u"C=%d" % (c_mm,))
    if dims:
        out["texts"].append((u" · ".join(dims), ((x0 + x1) / 2.0, y0 + 2.0)))
    return out
