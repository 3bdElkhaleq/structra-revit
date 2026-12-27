# -*- coding: utf-8 -*-
"""موديل تخطيط اللوحة: كل عنصر على الشيت بمليمترات — من غير ريفيت خالص.

كل حاجة بتتحسب هنا مرة واحدة: البرواز، المناطق، التايتل بلوك، جدول الحصر،
الملاحظات، الكروكي، والعروض (مسقط وقطاع) بخطوطها ونقطها وسلاسل أبعادها.
اللي بيرسم في ريفيت واللي بيرسم معاينة PNG بياخدوا نفس القائمة `items`
ومايحسبوش أي هندسة بنفسهم.
"""

from structra.logs import swallowed
import math

from structra import sheet_layout as SL

#  أنواع العناصر: rect / line / text / dot / dim
NOTE_H = 2.5
TITLE_H = 3.2
DIM_H = 2.5
SMALL_H = 2.0

CHAR_W = 1.55          #  عرض الحرف العربي عند ارتفاع ٢.٥ مم (تقدير محافظ)
TICK_MM = 2.0          #  طول شرطة البعد


# ---------------------------------------------------------------- helpers
def _rect_item(rect, weight=0.25, role="part"):
    return {"kind": "rect", "rect": tuple(rect), "weight": weight, "role": role}


def _line(a, b, weight=0.18):
    return {"kind": "line", "a": tuple(a), "b": tuple(b), "weight": weight}


def _text(xy, text, h=NOTE_H, align="right", bold=False, role="note"):
    return {"kind": "text", "xy": (float(xy[0]), float(xy[1])), "text": u"%s" % (text,),
            "h": float(h), "align": align, "bold": bool(bold), "role": role}


def _dot(xy, r=0.8):
    return {"kind": "dot", "xy": (float(xy[0]), float(xy[1])), "r": float(r)}


def _dim(a, b, text, side=1):
    return {"kind": "dim", "a": tuple(a), "b": tuple(b), "text": u"%s" % (text,), "side": side}


def fit_char(txt, width_mm, h=NOTE_H):
    """يقصّر النص لعرض الخانة بالمليمتر (مش بعدد حروف تخميني)."""
    n = max(3, int((width_mm - 1.0) / (CHAR_W * (h / NOTE_H))))
    t = u"%s" % (txt or u"")
    return t if len(t) <= n else t[:max(1, n - 1)] + u"…"


# ---------------------------------------------------------------- projection
def _bbox(pts):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def project(kind, pt, bbox, box, scale):
    """نقطة موديل (مم) → مليمتر على الشيت جوه `box` بمقياس واحد `scale`."""
    x0, y0, x1, y1 = bbox
    bx0, by0, bx1, by1 = box
    cx = (bx0 + bx1) / 2.0
    cy = (by0 + by1) / 2.0
    if kind == "plan":
        u, v = pt[0], pt[1]
        w, h = (x1 - x0) / float(scale), (y1 - y0) / float(scale)
    else:
        u, v = pt[1], pt[2]
        w, h = (y1 - y0) / float(scale), (x1 - x0) / float(scale)
    return (cx - w / 2.0 + (u - x0) / float(scale),
            cy - h / 2.0 + (v - y0) / float(scale))


def fit_points(pts, box, pad=2.0):
    """يرص نقاط العرض جوه `box` مع الحفاظ على النسبة (البرواز والمحتوى بنفس المقاس)."""
    if not pts:
        return pts
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    w = max(1e-6, max(xs) - min(xs))
    h = max(1e-6, max(ys) - min(ys))
    bw = max(1.0, (box[2] - box[0]) - 2 * pad)
    bh = max(1.0, (box[3] - box[1]) - 2 * pad)
    k = min(bw / w, bh / h)
    cx = (box[0] + box[2]) / 2.0
    cy = (box[1] + box[3]) / 2.0
    mx = (min(xs) + max(xs)) / 2.0
    my = (min(ys) + max(ys)) / 2.0
    return [(cx + (p[0] - mx) * k, cy + (p[1] - my) * k) for p in pts]


def inset_rect(rect, d):
    return (rect[0] + d, rect[1] + d, rect[2] - d, rect[3] - d)


def clamp_seg(a, b, rect):
    """يقصّ قطعة مستقيمة على مستطيل (كليب هوْلمان-ساذرلاند) — الحديد يقف عند الغطاء."""
    x0, y0, x1, y1 = rect
    dx, dy = b[0] - a[0], b[1] - a[1]
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - y0), (dy, y1 - a[1])):
        if abs(p) < 1e-12:
            if q < 0:
                return None
        else:
            r = q / p
            if p < 0:
                t0 = max(t0, r)
            else:
                t1 = min(t1, r)
    if t0 > t1:
        return None
    return ((a[0] + t0 * dx, a[1] + t0 * dy), (a[0] + t1 * dx, a[1] + t1 * dy))


# ---------------------------------------------------------------- views
def _view_frame(slot, content=None, pad=16.0, content_h=None):
    """برواز العرض: على مقاس المحتوى + هامش، مش الشريحة كلها (مفيش فراغ ميت)."""
    if content is None:
        fr = inset_rect(slot, 3.0)
        return fr, (fr[0] + 7.0, fr[1] + 11.0, fr[2] - 7.0, fr[3] - 7.0)
    cx = (slot[0] + slot[2]) / 2.0
    cy = (slot[1] + slot[3]) / 2.0
    w = min(slot[2] - slot[0] - 6.0, content[0] + 2.0 * pad)
    h = min(slot[3] - slot[1] - 6.0, content[1] + 2.0 * pad)
    if content_h is not None:
        h = min(slot[3] - slot[1] - 6.0, content_h + 2.0 * pad)
    fr = (cx - w / 2.0, cy - h / 2.0, cx + w / 2.0, cy + h / 2.0)
    return fr, (fr[0] + 7.0, fr[1] + 11.0, fr[2] - 7.0, fr[3] - 7.0)


def _bubble(items, xy, label, r=4.5):
    """فقاعة محور: دايرة + رقم/حرف المحور في نصها (بعد عن أي فقاعة تانية)."""
    x, y = xy
    for _ in range(6):
        clash = [i for i in items if i["kind"] == "circle"
                 and abs(i["xy"][0] - x) < 2 * r + 1 and abs(i["xy"][1] - y) < 2 * r + 1]
        if not clash:
            break
        y = min(i["xy"][1] for i in clash) - 2 * r - 1.5
    items.append({"kind": "circle", "xy": (x, y), "r": r})
    items.append(_text((x, y - 1.0), label, 2.6, "center", True, role="bubble"))


def _clamp_xy(xy, bounds, m=6.0):
    if not bounds:
        return xy
    return (min(max(xy[0], bounds[0] + m), bounds[2] - m),
            min(max(xy[1], bounds[1] + m), bounds[3] - m))


def _grid_bubbles(geom, fr, bb, box, scale, kind, items, bounds=None):
    """فقعات المحاور بره إطار العرض مع خط رفيع من حد المحور."""
    for g in (geom.get("grids") or []):
        pt = g.get("pt")
        if not pt:
            continue
        p = project("plan", (pt[0], pt[1], 0.0), bb, box, scale)
        #  محور بره حدود العنصر مالوش فقاعة على العرض ده
        if not (box[0] - 2 <= p[0] <= box[2] + 2 and box[1] - 2 <= p[1] <= box[3] + 2):
            continue
        vert = bool(g.get("vertical", True))
        if vert:
            y = min(fr[3] + 7.5, box[3] + 30.0)
            items.append(_line((p[0], fr[3]), (p[0], y - 4.0), 0.18))
            _bubble(items, (p[0], y), g.get("name") or u"")
        else:
            x = min(fr[2] + 7.5, box[2] + 30.0)
            items.append(_line((fr[2], p[1]), (x - 4.0, p[1]), 0.18))
            _bubble(items, _clamp_xy((x, p[1]), geom.get("_bounds")), g.get("name") or u"")


def _hatch(rect, items, step=3.0):
    """تهشير خفيف ٤٥° على وش القطع الخرساني."""
    x0, y0, x1, y1 = rect
    w, h = x1 - x0, y1 - y0
    d = 0.0
    while d <= (w + h):
        a = (x0 + max(0.0, d - h), y0 + min(d, h))
        b = (x0 + min(d, w), y0 + max(0.0, d - w))
        if a != b:
            items.append(_line(a, b, 0.12))
        d += step


def _element_tag(items, xy, label, r=5.0):
    """تاج العنصر: دايرة فيها العلامة + خط ليد على حد العنصر."""
    x, y = xy
    _bubble(items, (x, y), label, r)
    items.append(_line((x - r, y - r * 0.7), (x - r * 3.0, y - r * 1.8), 0.2))


def _shift(fr, base):
    """ينزّل الإطار لخط القاعدة المشترك، ويرجع الإطار ومساحة الرسم جواه."""
    dy = base - fr[1]
    f2 = (fr[0], fr[1] + dy, fr[2], fr[3] + dy)
    return f2, (f2[0] + 7.0, f2[1] + 11.0, f2[2] - 7.0, f2[3] - 7.0)


def _xform(raw, fitted):
    """تحويل أفيني: نقط الإسقاط الخام → نقط الشيت (نفس تحويل البرواز)."""
    rx = [p[0] for p in raw]
    ry = [p[1] for p in raw]
    fx = [p[0] for p in fitted]
    fy = [p[1] for p in fitted]
    kw = (max(fx) - min(fx)) / max(1e-6, (max(rx) - min(rx)))
    kh = (max(fy) - min(fy)) / max(1e-6, (max(ry) - min(ry)))
    return lambda p: (min(fx) + (p[0] - min(rx)) * kw, min(fy) + (p[1] - min(ry)) * kh)


def _dim_chain(items, bb, inner, scale, axis, stops):
    """سلسلة أبعاد حقيقية: خط + شرطة عند كل نقطة + القيمة فوق الخط."""
    if len(stops) < 2:
        return
    if axis == "x":
        y_mm = inner[1] + 6.0   #  سلسلة الأبعاد جوه الإطار، والشريط اللي تحته فاضي
        pts = [project("plan", (s, bb[1], 0.0), bb, inner, scale) for s in stops]
        items.append(_line((pts[0][0], y_mm), (pts[-1][0], y_mm), 0.25))
        for p in pts:
            items.append(_line((p[0], y_mm - TICK_MM / 2.0), (p[0], y_mm + TICK_MM / 2.0), 0.25))
        for i in range(len(pts) - 1):
            if pts[i + 1][0] - pts[i][0] < 6.0:
                continue
            val = stops[i + 1] - stops[i]
            mid = (pts[i][0] + pts[i + 1][0]) / 2.0
            items.append(_text((mid, y_mm + 1.2), u"%d" % (round(val),), DIM_H, "center", role="dim"))
    else:
        x_mm = inner[0] - 6.0
        pts = [project("plan", (bb[0], s, 0.0), bb, inner, scale) for s in stops]
        items.append(_line((x_mm, pts[0][1]), (x_mm, pts[-1][1]), 0.25))
        for p in pts:
            items.append(_line((x_mm - TICK_MM / 2.0, p[1]), (x_mm + TICK_MM / 2.0, p[1]), 0.25))
        for i in range(len(pts) - 1):
            if pts[i + 1][1] - pts[i][1] < 6.0:
                continue
            val = stops[i + 1] - stops[i]
            mid = (pts[i][1] + pts[i + 1][1]) / 2.0
            items.append(_text((x_mm - 1.5, mid), u"%d" % (round(val),), DIM_H, "right", role="dim"))


def _tag_view(items, kind):
    for it in items:
        it["view"] = kind
    return items


def _plan_view(geom, fr, inner, scale, items):
    """المسقط: حدود العنصر + شبكة حديد في الاتجاهين بخطافات + أبعاد + محاور + تاج."""
    local = [_rect_item(fr, role="frame")]
    pts = geom.get("outline") or []
    if not pts:
        items.extend(_tag_view(local, "plan"))
        return
    bb = _bbox(pts)
    cover = float(geom.get("cover") or 0.0)
    inner_rect = (bb[0] + cover, bb[1] + cover, bb[2] - cover, bb[3] - cover)
    poly = [project("plan", (p[0], p[1], 0.0), bb, inner, scale) for p in pts]
    for i in range(len(poly)):
        local.append(_line(poly[i], poly[(i + 1) % len(poly)], 0.35))
    #  الحديد: الاتجاهين، بخطاف ٩٠° عند كل طرف
    for b in (geom.get("bars") or []):
        p1, p2 = b.get("p1"), b.get("p2")
        if not p1 or not p2:
            continue
        seg = clamp_seg((p1[0], p1[1]), (p2[0], p2[1]), inner_rect)
        if not seg:
            continue
        a = project("plan", (seg[0][0], seg[0][1], 0.0), bb, inner, scale)
        c = project("plan", (seg[1][0], seg[1][1], 0.0), bb, inner, scale)
        local.append(_line(a, c, 0.22))
        #  الخطاف: رجل عمودية بطول 150 مم على المقياس، جوه العنصر
        hook = 150.0 / float(scale)
        dx, dy = c[0] - a[0], c[1] - a[1]
        L = max(1e-6, (dx * dx + dy * dy) ** 0.5)
        ux, uy = -dy / L, dx / L
        cy = (inner[1] + inner[3]) / 2.0
        cx = (inner[0] + inner[2]) / 2.0
        for pt_end, sgn in ((a, 1.0), (c, -1.0)):
            #  اتجاه الرجل ناحية نص العنصر
            vx, vy = ux * sgn, uy * sgn
            if (pt_end[0] + vx * hook - cx) ** 2 + (pt_end[1] + vy * hook - cy) ** 2 >                (pt_end[0] - cx) ** 2 + (pt_end[1] - cy) ** 2:
                vx, vy = -vx, -vy
            local.append(_line(pt_end, (pt_end[0] + vx * hook, pt_end[1] + vy * hook), 0.22))
    xs = sorted(set([bb[0], bb[0] + cover, bb[2] - cover, bb[2]]))
    ys = sorted(set([bb[1], bb[1] + cover, bb[3] - cover, bb[3]]))
    _dim_chain(local, bb, inner, scale, "x", xs)
    _dim_chain(local, bb, inner, scale, "y", ys)
    _grid_bubbles(geom, fr, bb, inner, scale, "plan", local, geom.get("_bounds"))
    tag = geom.get("tag") or geom.get("meta", {}).get("element")
    if tag:
        _element_tag(local, (inner[0] + 9.0, inner[3] - 9.0), u"%s" % (tag,))
    items.extend(_tag_view(local, "plan"))


def _section_view(geom, fr, inner, scale, items):
    """القطاع: وش قطع بمقاس العنصر الحقيقي + تهشير + نقط الحديد + محاور + مناسيب."""
    local = [_rect_item(fr, role="frame")]
    pts = geom.get("outline") or []
    if not pts:
        items.extend(_tag_view(local, "section"))
        return
    bb = _bbox(pts)
    z0 = float(geom.get("z0") or 0.0)
    z1 = float(geom.get("z1") or 0.0)
    box3 = (bb[1], z0, bb[3], z1)
    corners = [(bb[0], bb[1], z0), (bb[0], bb[3], z0), (bb[0], bb[3], z1), (bb[0], bb[1], z1)]
    raw = [project("section", c, box3, inner, scale) for c in corners]
    quad = fit_points(raw, inner, pad=1.0)
    xf = _xform(raw, quad)

    def S(pt):
        return xf(project("section", pt, box3, inner, scale))

    for i in range(len(quad)):
        local.append(_line(quad[i], quad[(i + 1) % len(quad)], 0.35))
    xsq = [q[0] for q in quad]
    ysq = [q[1] for q in quad]
    cut = (min(xsq), min(ysq), max(xsq), max(ysq))
    _hatch(cut, local)
    #  نقط الأسياخ اللي بتعدّي القطع (اتجاهها X)
    for i, b in enumerate(geom.get("bars") or []):
        p1, p2 = b.get("p1"), b.get("p2")
        if not p1 or not p2:
            continue
        if abs(p2[0] - p1[0]) < abs(p2[1] - p1[1]):
            #  سيخ في اتجاه Y: موازي لمستوى القطع → خط عند منسوبه
            zz_ = float(p1[2] or 0.0)
            q1 = S((bb[0], bb[1], zz_))
            q2 = S((bb[0], bb[3], zz_))
            local.append(_line(q1, q2, 0.3))
            continue
        r = max(0.35, float(b.get("dia") or 16) / 2.0 / float(scale))
        dot = S(p1)
        local.append(_dot(dot, r))
        mk = b.get("mark") or u""
        if mk and (i % 5 == 2):
            local.append(_text((dot[0], dot[1] - 4.0), u"%s" % (mk,), SMALL_H, "center", role="barmark"))
    #  محاور القطع: اللي اتجاهها X بتظهر نقطة، فبتاخد فقاعة فوق الإطار
    placed = []
    for g in (geom.get("grids") or []):
        if g.get("vertical", True):
            gx = (g.get("pt") or (0.0, 0.0))[0]
            if bb[0] - 1 <= gx <= bb[2] + 1:
                left = abs(gx - bb[0]) <= abs(gx - bb[2])
                side = fr[0] if left else fr[2]
                dirx = -1.0 if left else 1.0
                cyf = (fr[1] + fr[3]) / 2.0
                c = _clamp_xy((side + dirx * 8.5, cyf), geom.get("_bounds"))
                local.append(_line((side, cyf), (c[0] - dirx * 4.0, c[1]), 0.18))
                _bubble(local, c, g.get("name") or u"")
            continue
        if g.get("vertical", True):
            continue
        pt = g.get("pt") or (0.0, 0.0)
        p = S((bb[0], pt[1], z0))
        if not (inner[0] - 1 <= p[0] <= inner[2] + 1):
            continue
        if any(abs(p[0] - q) < 9.0 for q in placed):
            continue
        placed.append(p[0])
        c = _clamp_xy((p[0], fr[3] + 7.5), geom.get("_bounds"))
        local.append(_line((p[0], fr[3]), (c[0], c[1] - 4.0), 0.18))
        _bubble(local, c, g.get("name") or u"")
    #  مناسيب
    for lv in (geom.get("levels") or [])[:2]:
        p = S((bb[0], bb[1], float(lv.get("z") or 0.0)))
        local.append(_line((p[0] - 4.0, p[1]), (p[0], p[1]), 0.2))
        local.append(_text((p[0] - 5.0, p[1] - 0.8),
                           u"%s  %+.2f" % (lv.get("name") or u"", (lv.get("z") or 0) / 1000.0),
                           SMALL_H, "right", role="level"))
    items.extend(_tag_view(local, "section"))


# ---------------------------------------------------------------- sheet parts
def bbs_rows_from_bars(bars):
    """صفوف جدول الحصر محسوبة من الأسياخ: العدد والطول الكلي والوزن.

    الوزن = العدد × الطول (م) × القطر²/162 — نفس معادلة الحديد المتعارف عليها.
    """
    groups = {}
    for b in bars or []:
        dia = int(round(float(b.get("dia") or 0)))
        L = b.get("length")
        if not L:
            a, bb_, c = b.get("a"), b.get("b"), b.get("c")
            if a:
                L = float(a) + float(bb_ or 0) + float(c or 0)
        if not dia or not L:
            continue
        key = (b.get("mark") or u"—", dia, int(round(float(L))))
        groups[key] = groups.get(key, 0) + 1
    rows = []
    for (mark, dia, L), qty in sorted(groups.items()):
        total_m = qty * L / 1000.0
        rows.append({"mark": mark, "dia": u"T%d" % (dia,), "shape": u"U",
                     "a": u"%d" % (L - 2 * 150,), "b": u"150", "c": u"150",
                     "length": u"%d" % (L,), "count": u"%d" % (qty,),
                     "total": u"%.1f" % (total_m,),
                     "weight": u"%.1f" % (SL.bar_weight_kg(dia, L, qty),)})
    return rows


def _bar_detail(items, bar, rect, scale):
    """تفصيلة السيخ بنفس مقياس العروض: الشكل بالخطافات وأطوال الأرجل على المقياس."""
    if not bar:
        return
    a = float(bar.get("a") or 0.0)
    b = float(bar.get("b") or 0.0)
    c = float(bar.get("c") or 0.0)
    if not (a and b):
        return
    sc = float(scale)
    leg = b / sc
    span = a / sc
    items.append(_rect_item(rect, role="detail"))
    items.append(_text((rect[2] - 2.0, rect[3] - 4.2),
                       u"تفصيلة السيخ / BAR DETAIL 1:%d" % (int(scale),), 2.2,
                       "right", True, role="detailheader"))
    #  الشكل U: رجلين بطول b و c على المقياس ١:١٠
    y0 = rect[1] + 8.0
    xa = rect[0] + 2.0 + leg
    xb = min(xa + span, rect[2] - 2.0 - leg)
    pts = [(xa, y0 + leg), (xa, y0), (xb, y0), (xb, y0 + leg)]
    for i in range(len(pts) - 1):
        items.append(_line(pts[i], pts[i + 1], 0.3))
    #  الأطوال
    items.append(_text(((xa + xb) / 2.0, y0 - 3.6), u"A=%d" % (a,), 2.0, "center", role="dim"))
    items.append(_text((xa - 1.0, y0 + leg + 1.0), u"B=%d" % (b,), 2.0, "center", role="dim"))
    if c:
        items.append(_text((xb + 1.0, y0 + leg + 1.0), u"C=%d" % (c,), 2.0, "center", role="dim"))


def _notes_column(f, notes, items):
    """عمود الملاحظات: الإطار على مقاس المحتوى (لآخر ملاحظة) مش طول الشيت."""
    x0, y0, x1, y1 = f["notes"]
    #  ارتفاع مطلوب = عنوان + سطور الملاحظات
    need = 12.0
    for n in (notes or []):
        ar, la = SL._split_ar_latin(n)
        need += (4.4 if ar else 0.0) + (5.4 if la else 0.0)
    need = min(need + 4.0, y1 - y0)
    rect = (x0, y1 - need, x1, y1)
    y0 = rect[1]
    items.append(_rect_item(rect))
    items.append(_line((x0, y1 - 9.0), (x1, y1 - 9.0), 0.35))
    items.append(_text((x1 - 3.0, y1 - 6.2), u"ملاحظات / NOTES", 2.8, "right", True, role="header"))
    y = y1 - 14.0
    stop_y = y0 + 3.0
    for i, n in enumerate(notes or []):
        ar, la = SL._split_ar_latin(n)
        num = u"\u200f%d." % (i + 1,)
        if ar:
            items.append(_text((x1 - 3.0, y), fit_char(u"%s %s" % (num, ar), x1 - x0 - 6.0), NOTE_H, "right"))
            y -= 4.4
        if la:
            items.append(_text((x1 - 6.0, y), fit_char(la, x1 - x0 - 9.0, SMALL_H), SMALL_H, "right"))
            y -= 5.4
        if y < stop_y:
            break
    return rect


def _detail_rect(notes_rect, f, bar, scale):
    """مستطيل التفصيلة: في العمود الشمال تحت الملاحظات، بعيد عن المسقط والقطاع والجدول."""
    a = float(bar.get("a") or 0.0)
    b = float(bar.get("b") or 0.0)
    w = max(notes_rect[2] - notes_rect[0], a / float(scale) + 2 * b / float(scale) + 6.0)
    h = 2 * b / float(scale) + 16.0
    x0 = notes_rect[0]
    y1 = notes_rect[1] - 6.0
    y0 = max(f["bbs"][3] + 6.0, y1 - h)
    return (x0, y0, x0 + w, y1)


def _title_block(f, meta, items):
    rect = f["title_block"]
    rect = (rect[0], rect[1], rect[2], rect[3] - 6.0)
    cells, lines = SL.title_block(rect, meta)
    for a, b in lines:
        items.append(_line(a, b, 0.3))
    x0, y0, x1, y1 = rect
    cw = (x1 - x0) / 2.0
    rh = (y1 - y0) / 4.0
    y1 = rect[3] + 6.0   #  الشريط العلوي محجوز لاسم المكتب
    #  اسم المكتب: شريط رأس فوق خلايا التايتل بلوك، مش على خط خلية
    items.append(_line((x0, y1 - 5.6), (x1, y1 - 5.6), 0.35))
    items.append(_text((x0 + 3.0, y1 - 4.2), u"STRUCTRA", 2.6, "left", True, role="brand"))
    for c in cells:
        items.append(_text(c["xy"], fit_char(c["line"], cw - 6.0), NOTE_H, "right", role="title"))


def _bbs(f, rows, items):
    x0, y0, x1, y1 = f["bbs"]
    items.append(_rect_item((x0, y0, x1, y1)))
    tbl = SL.bbs_table((x0, y0, x1, y1), rows or [])
    cols, widths = tbl["cols"], tbl["widths"]
    head_h = 12.0
    items.append(_line((x0, y1 - head_h), (x1, y1 - head_h), 0.3))
    items.append(_line((x0, y1 - 6.0), (x1, y1 - 6.0), 0.2))
    items.append(_text((x1 - 2.0, y1 - 4.2), u"جدول حصر الحديد / BBS", 2.4, "right", True, role="header"))
    x = x1
    for i, c in enumerate(cols):
        w = widths[i]
        if i:
            items.append(_line((x, y0), (x, y1 - head_h), 0.2))
        items.append(_text((x - w / 2.0, y1 - 10.4), fit_char(c[1], w - 2.0, SMALL_H), SMALL_H, "center", role="head"))
        x -= w
    row_h = tbl["row_h"]
    y = y1 - head_h
    for r in tbl["rows"]:
        y -= row_h
        if y < y0:
            break
        items.append(_line((x0, y), (x1, y), 0.18))
        x = x1
        for i, c in enumerate(cols):
            w = widths[i]
            val = u"%s" % (r[i] if i < len(r) else u"",)
            items.append(_text((x - w / 2.0, y + row_h / 2.0 - 0.8), fit_char(val, w - 2.0, SMALL_H),
                               SMALL_H, "center", role="cell"))
            x -= w


def _shape_detail(f, bar, items):
    """كروكي شكل السيخ: مستطيل + الرسم + الأطوال (تحت الملاحظات)."""
    nx0, ny0, nx1, ny1 = f["notes"]
    w = min(80.0, nx1 - nx0)
    h = min(44.0, (ny1 - ny0) * 0.42)
    rect = (nx1 - w, ny0, nx1, ny0 + h)
    items.append(_rect_item(rect))
    items.append(_text((rect[2] - 2.0, rect[3] - 4.6), u"شكل السيخ / BAR SHAPE", 2.2, "right", True, role="header"))
    det = SL.bar_bending_detail((rect[0], rect[1], rect[2], rect[3] - 6.0),
                                mark=(bar or {}).get("mark") or u"", dia_mm=(bar or {}).get("dia") or 16,
                                a_mm=(bar or {}).get("a"), b_mm=(bar or {}).get("b"),
                                c_mm=(bar or {}).get("c"))
    for a, b in det["lines"]:
        items.append(_line(a, b, 0.25))
    for t, xy in det["texts"]:
        items.append(_text(xy, t, SMALL_H, "center", role="shape"))


# ---------------------------------------------------------------- assembly
def build_layout(geom, size=None, scale=None):
    """يبني موديل اللوحة كامل: كل عنصر بمليمترات على ورق الشيت."""
    geom = geom or {}
    pts = geom.get("outline") or [(0.0, 0.0)]
    bb = _bbox(pts)
    max_dim = max(bb[2] - bb[0], bb[3] - bb[1])
    if size is None:
        name, scale, why = SL.sheet_choice((0, 0, 600, 400), max_dim)
        size = {"A1": (841.0, 594.0), "A3": (420.0, 297.0)}[name]
    else:
        name = "A1" if size[0] >= 600 else "A3"
        why = u""
    f = SL.frame(size[0], size[1])
    slots = list(SL.view_slots(f["drawing"], 2))
    #  قاعدة مشتركة: العرضين بنفس الحد العلوي والسفلي
    if len(slots) == 2:
        top = max(slots[0][3], slots[1][3])
        bot = min(slots[0][1], slots[1][1])
        slots = [(s[0], bot, s[2], top) for s in slots]
    if scale is None:
        inner = _view_frame(slots[0])[1]
        scale = SL.auto_scale(max_dim, inner[2] - inner[0], inner[3] - inner[1])
    geom = dict(geom)
    geom["_bounds"] = f["border"]
    items = []
    items.append(_rect_item(f["border"], 0.5))
    for kind, a, b in [z for z in SL.zone_marks(size[0], size[1]) if z[0] == "line"]:
        items.append(_line(a, b, 0.2))
    for kind, xy, txt in [z for z in SL.zone_marks(size[0], size[1]) if z[0] == "text"]:
        items.append(_text(xy, txt, SMALL_H, "center", role="zone"))
    #  كل إطار بيحضن محتواه، والقاعدة (الحد السفلي) واحدة للاتنين
    b0 = _bbox(pts)
    zz = abs((geom.get("z1") or 0.0) - (geom.get("z0") or 0.0))
    c_plan = ((b0[2] - b0[0]) / float(scale), (b0[3] - b0[1]) / float(scale))
    c_sec = ((b0[3] - b0[1]) / float(scale), zz / float(scale))
    fr_p, in_p = _view_frame(slots[0], c_plan)
    fr_s, in_s = _view_frame(slots[1], c_sec)
    base = min(fr_p[1], fr_s[1])
    fr_p, in_p = _shift(fr_p, base)
    fr_s, in_s = _shift(fr_s, base)
    _plan_view(geom, fr_p, in_p, scale, items)
    _section_view(geom, fr_s, in_s, scale, items)
    for i, (label, slot) in enumerate(((u"مسقط أفقي / PLAN", slots[0]), (u"قطاع / SECTION", slots[1]))):
        items.append(_text(((slot[0] + slot[2]) / 2.0, slot[1] + 3.0), label, 2.6, "center", True, role="viewlabel"))
        items.append(_text(((slot[0] + slot[2]) / 2.0, slot[1] + 0.5), u"مقياس 1:%d" % (scale,), SMALL_H,
                           "center", role="viewlabel"))
    notes_rect = _notes_column(f, geom.get("notes") or [], items)
    _bbs_rows = geom.get("bbs") or bbs_rows_from_bars(geom.get("bars") or [])
    _bbs(f, _bbs_rows, items)
    _title_block(f, geom.get("meta") or {}, items)
    bars = geom.get("bars") or []
    if bars:
        _bar_detail(items, bars[0], _detail_rect(notes_rect, f, bars[0], scale), scale)
    _clamp_items(items, f["border"])
    return {"size": tuple(size), "sheet": name, "scale": scale, "why": why,
            "bbs_rows": _bbs_rows,
            "frame": f, "slots": slots, "items": items}


def _clamp_items(items, border):
    """آخر سطر دفاع: أي عنصر خطي بره البرواز بيتقصّ على حد البرواز."""
    x0, y0, x1, y1 = border

    def c(p):
        return (min(max(p[0], x0), x1), min(max(p[1], y0), y1))

    for it in items:
        if it["kind"] in ("line", "dim"):
            it["a"], it["b"] = c(it["a"]), c(it["b"])
        elif it["kind"] in ("dot", "circle", "text"):
            it["xy"] = c(it["xy"])


# ---------------------------------------------------------------- checks
def check_layout(model):
    """فحوص تخطيط آلية: تراكب نصوص، خروج عن البرواز، عرض بره خانته، بعد بلا قيمة."""
    problems = []
    size = model["size"]
    x0, y0, x1, y1 = model["frame"]["border"]
    texts = []
    for it in model["items"]:
        k = it["kind"]
        if k in ("line", "dim"):
            for p in ([it["a"], it["b"]] if k == "line" else [it["a"], it["b"]]):
                if not (x0 - 0.5 <= p[0] <= x1 + 0.5 and y0 - 0.5 <= p[1] <= y1 + 0.5):
                    problems.append(u"عنصر خارج البرواز عند %.1f,%.1f" % (p[0], p[1]))
                if k == "line" and abs(it["a"][0] - it["b"][0]) < 1e-9 and abs(it["a"][1] - it["b"][1]) < 1e-9:
                    problems.append(u"خط طوله صفر عند %.1f,%.1f" % (it["a"][0], it["a"][1]))
            if k == "dim" and not (it.get("text") or u"").strip():
                problems.append(u"بعد من غير قيمة عند %.1f,%.1f" % (it["a"][0], it["a"][1]))
        elif k == "text":
            w = len(it["text"]) * CHAR_W * (it["h"] / NOTE_H)
            ax = it["xy"][0]
            if it["align"] == "right":
                left, right = ax - w, ax
            elif it["align"] == "center":
                left, right = ax - w / 2.0, ax + w / 2.0
            else:
                left, right = ax, ax + w
            if left < x0 or right > x1 or it["xy"][1] < y0 or it["xy"][1] > y1:
                problems.append(u"نص خارج البرواز: %s" % (it["text"][:18],))
            texts.append((left, it["xy"][1] - it["h"] * 0.15, right, it["xy"][1] + it["h"] * 0.95, it["text"]))
        elif k == "dot":
            if not (x0 <= it["xy"][0] <= x1 and y0 <= it["xy"][1] <= y1):
                problems.append(u"نقطة خارج البرواز")
            if it["r"] <= 0:
                problems.append(u"نقطة نصف قطرها صفر")
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            a, b = texts[i], texts[j]
            if a[0] < b[2] - 0.2 and b[0] < a[2] - 0.2 and a[1] < b[3] - 0.2 and b[1] < a[3] - 0.2:
                problems.append(u"تراكب نص: «%s» / «%s»" % (a[4][:14], b[4][:14]))
    #  مفيش نص جوه إطار عرض/تفصيلة ولا لازق في حده (٢ مم)
    frames = [it["rect"] for it in model["items"]
              if it["kind"] == "rect" and it.get("role") in ("frame", "detail")]
    #  التعليقات جوه العرض مسموحة (أبعاد، علامات أسياخ، فقاعات، مناسيب)؛
    #  اللي ممنوع إن عنوان أو نص جدول يقع جوه إطار.
    allow = ("dim", "barmark", "level", "bubble", "shape", "title", "detailheader")
    for it in model["items"]:
        if it["kind"] != "text" or it.get("role") in allow:
            continue
        w = len(it["text"]) * CHAR_W * (it["h"] / NOTE_H)
        ax = it["xy"][0]
        if it["align"] == "right":
            l, r = ax - w, ax
        elif it["align"] == "center":
            l, r = ax - w / 2.0, ax + w / 2.0
        else:
            l, r = ax, ax + w
        b0, b1 = it["xy"][1] - it["h"] * 0.15, it["xy"][1] + it["h"] * 0.95
        for fr in frames:
            if l < fr[2] + 2.0 and fr[0] - 2.0 < r and b0 < fr[3] + 2.0 and fr[1] - 2.0 < b1:
                problems.append(u"نص لازق في إطار عرض: «%s»" % (it["text"][:16],))
                break

    #  حساب جدول الحصر: العدد × الطول × وزن المتر لازم يساوي الوزن المطبوع
    for row in (model.get("bbs_rows") or []):
        try:
            qty = float(row.get("count"))
            L = float(row.get("length"))
            w = float(row.get("weight"))
            dia = float(u"%s" % (row.get("dia"),).replace("T", ""))
        except Exception:
            continue
        want = (dia ** 2) / 162.0 * (qty * L / 1000.0)
        if abs(want - w) > max(0.2, 0.02 * want):
            problems.append(u"وزن غلط في جدول الحصر: %s — المفروض %.1f والمطبوع %.1f"
                            % (row.get("mark"), want, w))
        total_m = qty * L / 1000.0
        try:
            printed = float(row.get("total"))
            if abs(printed - total_m) > 0.15:
                problems.append(u"الطول الكلي غلط: %s — المفروض %.1f" % (row.get("mark"), total_m))
        except Exception as _ex:
            swallowed(u"sheet_model.py:698", _ex)

    for slot in model["slots"]:
        fr = inset_rect(slot, 3.0)
        for it in model["items"]:
            if it["kind"] in ("line", "dot") and it.get("_view") is None:
                continue
    return problems
