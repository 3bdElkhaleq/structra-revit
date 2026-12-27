# -*- coding: utf-8 -*-
"""حدود البلاطة: قراءة الحد الفعلي وتقسيمه لمستطيلات.

البلاطات مش دايمًا مستطيلة (L، U، أي شكل أرثوغونال). بدل ما نتخطاها، بنقرا
حدودها من الوش الأفقي الكبير ونقسّمها لمستطيلات، وكل مستطيل بيتسلّح لوحده.
"""

from structra.units import MM_PER_FT
import Autodesk.Revit.DB as _DB

TOL = 1.0  # مم


def _mm(v):
    return float(v) * MM_PER_FT


def polygon(el, T=None):
    """حد البلاطة (سفلي/علوي) كنقاط محلية بالمم — أو None لو مش مقروء."""
    try:
        opt = _DB.Options()
        opt.ComputeReferences = False
        opt.DetailLevel = _DB.ViewDetailLevel.Fine
    except Exception:
        opt = None
    try:
        geo = el.get_Geometry(opt) if opt is not None else el.get_Geometry()
    except Exception:
        return None
    if geo is None:
        return None
    try:
        inv = T.Inverse if T is not None else None
    except Exception:
        inv = None

    best = None
    best_area = 0.0

    def look(solids):
        nonlocal best, best_area
        for s in solids:
            try:
                if isinstance(s, _DB.GeometryInstance):
                    look(s.GetInstanceGeometry())
                    continue
                if not isinstance(s, _DB.Solid):
                    continue
                for f in s.Faces:
                    try:
                        n = f.FaceNormal
                    except Exception:
                        continue
                    if abs(abs(n.Z) - 1.0) > 1e-3:
                        continue
                    try:
                        loops = f.EdgeLoops
                    except Exception:
                        continue
                    if loops is None or loops.Size == 0:
                        continue
                    pts = []
                    loop = loops.get_Item(0)
                    for e in loop:
                        try:
                            for p in e.Tessellate():
                                q = inv.OfPoint(p) if inv is not None else p
                                pts.append((_mm(q.X), _mm(q.Y)))
                        except Exception:
                            continue
                    if len(pts) < 3:
                        continue
                    # مساحة تقريبية للمقارنة
                    a = 0.0
                    for i in range(len(pts)):
                        x1, y1 = pts[i]
                        x2, y2 = pts[(i + 1) % len(pts)]
                        a += x1 * y2 - x2 * y1
                    a = abs(a) / 2.0
                    if a > best_area:
                        best_area = a
                        best = pts
            except Exception:
                continue

    look(geo)
    if best is None:
        return None
    #  تنظيف: حذف النقاط المتتالية المكررة
    out = []
    for p in best:
        if not out or abs(p[0] - out[-1][0]) > TOL or abs(p[1] - out[-1][1]) > TOL:
            out.append(p)
    if len(out) > 1 and abs(out[0][0] - out[-1][0]) <= TOL and abs(out[0][1] - out[-1][1]) <= TOL:
        out.pop()
    return out if len(out) >= 3 else None


def is_orthogonal(poly):
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        if abs(x1 - x2) > TOL and abs(y1 - y2) > TOL:
            return False
    return True


def _inside(x, y, poly):
    """اختبار نقطة داخل مضلع (شعاع أفقي)."""
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xi = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < xi:
                inside = not inside
    return inside


def rects(poly):
    """تقسيم مضلع أرثوغونال لمستطيلات (x0, x1, y0, y1) بالمم."""
    if not poly or len(poly) < 4:
        return []
    if not is_orthogonal(poly):
        return []
    xs = sorted(set([round(p[0], 2) for p in poly]))
    ys = sorted(set([round(p[1], 2) for p in poly]))
    filled = {}
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            cx = (xs[i] + xs[i + 1]) / 2.0
            cy = (ys[j] + ys[j + 1]) / 2.0
            if _inside(cx, cy, poly):
                filled[(i, j)] = True
    out = []
    for j in range(len(ys) - 1):
        i = 0
        while i < len(xs) - 1:
            if filled.get((i, j)):
                k = i
                while k + 1 < len(xs) - 1 and filled.get((k + 1, j)):
                    k += 1
                out.append((xs[i], xs[k + 1], ys[j], ys[j + 1]))
                i = k + 1
            else:
                i += 1
    #  دمج الرتنجل اللي فوق بعض بنفس العرض (شكل U مثلًا)
    merged = True
    while merged:
        merged = False
        for a in range(len(out)):
            for b in range(a + 1, len(out)):
                ax0, ax1, ay0, ay1 = out[a]
                bx0, bx1, by0, by1 = out[b]
                if abs(ax0 - bx0) < TOL and abs(ax1 - bx1) < TOL and \
                        (abs(ay1 - by0) < TOL or abs(by1 - ay0) < TOL):
                    out[a] = (ax0, ax1, min(ay0, by0), max(ay1, by1))
                    out.pop(b)
                    merged = True
                    break
            if merged:
                break
    return out


def rects_for(el, T=None):
    """(قائمة مستطيلات, وصف الحالة)."""
    poly = polygon(el, T)
    if not poly:
        return [], u"مش قادر أقرا الحد"
    if len(poly) == 4 and is_orthogonal(poly):
        xs = [p[0] for p in poly]
        ys = [p[1] for p in poly]
        return [(min(xs), max(xs), min(ys), max(ys))], u"مستطيلة"
    if not is_orthogonal(poly):
        xs = [p[0] for p in poly]
        ys = [p[1] for p in poly]
        return [(min(xs), max(xs), min(ys), max(ys))], u"حد غير أرثوغونال (مش خطوط أفقية ورأسية)"
    rs = rects(poly)
    if not rs:
        xs = [p[0] for p in poly]
        ys = [p[1] for p in poly]
        return [(min(xs), max(xs), min(ys), max(ys))], u"التقسيم فشل"
    return rs, u"%d نقطة على الحد، اتقسمت لـ %d مستطيل" % (len(poly), len(rs))
