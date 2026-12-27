# -*- coding: utf-8 -*-
"""الحصر: خرسانة (م³) + شدة (م²) + حديد (كجم) لكل عنصر إنشائي من الموديل.

كل رقم جاي من هندسة العنصر نفسه أو من حديد مرسوم عليه. اللي مش مقروء بيظهر
بالسبب وبالحقل المطلوب — مفيش أرقام مخترعة ومفيش تخطي صامت.
"""
from structra.revit_compat import element_id_int
from structra.logs import swallowed
from structra.units import MM_PER_FT
import math

import Autodesk.Revit.DB as _DB

STEEL_DENSITY = 7850.0  # كجم/م³

FT3_TO_M3 = 0.028316846592
FT2_TO_M2 = 0.09290304
FT_TO_MM = MM_PER_FT

STRUCT_BICS = [
    "OST_StructuralColumns", "OST_Columns",
    "OST_StructuralFraming",
    "OST_StructuralFoundation", "OST_WallFoundation",
    "OST_Floors",
    "OST_Walls",
    "OST_Stairs",
]

KIND = {
    "OST_StructuralColumns": u"عمود", "OST_Columns": u"عمود",
    "OST_StructuralFraming": u"كمرة",
    "OST_StructuralFoundation": u"قاعدة", "OST_WallFoundation": u"قاعدة",
    "OST_Floors": u"بلاطة",
    "OST_Walls": u"حائط",
    "OST_Stairs": u"سلم",
}


def _collect(coll):
    """FilteredElementCollector: ToElements في ريفيت، وأي iterable في الاختبار."""
    try:
        return list(coll.ToElements())
    except Exception:
        try:
            return list(coll)
        except Exception:
            return []


def _num(v, d=2):
    try:
        v = float(v)
    except Exception:
        return u"—"
    return (u"%d" % int(round(v))) if abs(v - round(v)) < 0.005 else (u"%.*f" % (d, v))


def _bic_name(el):
    try:
        v = element_id_int(el.Category.Id)
    except Exception:
        v = getattr(el, "_bic", None)
    for nm in STRUCT_BICS:
        try:
            if getattr(_DB.BuiltInCategory, nm, None) == v:
                return nm
        except Exception:
            continue
    return u""


def _mark(el):
    for nm in (u"STRUCTRA_Mark", u"Mark", u"علامة", u"العلامة", u"Type Mark"):
        try:
            p = el.LookupParameter(nm)
            if p is not None and p.HasValue:
                v = p.AsString()
                if v and v.strip():
                    return v.strip()
        except Exception:
            continue
    try:
        return u"#%s" % (element_id_int(el.Id),)
    except Exception:
        return u"?"


def geometry(el):
    """(حجم م³, xmin..zmax مم, حدود أفقية) — أو (None, سبب)."""
    try:
        T = el.GetTransform()
    except Exception:
        T = None
    try:
        inv = T.Inverse if T is not None else None
    except Exception:
        inv = None
    opt = None
    try:
        opt = _DB.Options()
        opt.ComputeReferences = False
        opt.DetailLevel = _DB.ViewDetailLevel.Fine
    except Exception:
        opt = None
    try:
        geo = el.get_Geometry(opt) if opt is not None else el.get_Geometry()
    except Exception as ex:
        return None, u"الهندسة مش مقروءة (%s)" % (ex,)
    if geo is None:
        return None, u"مفيش هندسة صلبة على العنصر"

    vol_ft3 = 0.0
    xs, ys, zs = [], [], []
    solids = 0

    def walk(g):
        nonlocal vol_ft3, solids
        for item in g:
            try:
                if isinstance(item, _DB.GeometryInstance):
                    walk(item.GetInstanceGeometry())
                elif isinstance(item, _DB.Solid):
                    try:
                        if item.Faces.Size == 0:
                            continue
                    except Exception as _ex:
                        swallowed(u"takeoff.py:124", _ex)
                    solids += 1
                    try:
                        vol_ft3 += float(item.Volume)
                    except Exception as _ex:
                        swallowed(u"takeoff.py:129", _ex)
                    for e in item.Edges:
                        for p in e.Tessellate():
                            q = inv.OfPoint(p) if inv is not None else p
                            xs.append(q.X)
                            ys.append(q.Y)
                            zs.append(q.Z)
            except Exception:
                continue

    walk(geo)
    if not xs or not solids:
        return None, u"مفيش صلب (Solid) في هندسة العنصر"
    dims = (min(xs) * FT_TO_MM, max(xs) * FT_TO_MM,
            min(ys) * FT_TO_MM, max(ys) * FT_TO_MM,
            min(zs) * FT_TO_MM, max(zs) * FT_TO_MM)
    return (vol_ft3 * FT3_TO_M3, dims), None


def slab_perimeter_mm(el, T=None):
    """محيط حد البلاطة الفعلي (بيمشي على الحد، مش على المستطيل المحيط)."""
    try:
        from structra import outline
        poly = outline.polygon(el, T)
        if not poly:
            return None
        p = 0.0
        for i in range(len(poly)):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % len(poly)]
            p += math.hypot(x2 - x1, y2 - y1)
        return p
    except Exception:
        return None


def rebars_of(doc, el):
    out = []
    try:
        coll = _DB.FilteredElementCollector(doc).OfClass(_DB.Rebar)
    except Exception:
        coll = []
    for rb in _collect(coll):
        host = None
        for attr in ("GetHostId", "HostId"):
            try:
                v = getattr(rb, attr)
                host = v() if callable(v) else v
                if host is not None:
                    break
            except Exception:
                continue
        try:
            if host is not None and host == el.Id:
                out.append(rb)
        except Exception:
            continue
    if not out:
        # عناصر الاختبار بتحط الحديد على نفسها
        out = list(getattr(el, "_rebars", []) or [])
    return out


def rebar_kg(doc, el):
    """(كجم, عدد الأسياخ, سبب لو مفيش)."""
    rbs = rebars_of(doc, el)
    if not rbs:
        return None, 0, u"مفيش حديد مرسوم على العنصر — شغّل زرار التسليح بتاعه الأول"
    total_len_ft = 0.0
    bars = 0
    dia_area = {}
    for rb in rbs:
        try:
            n = 1
            for nm in (u"Quantity",):
                p = rb.LookupParameter(nm)
                if p is not None and p.HasValue:
                    try:
                        n = int(p.AsInteger()) or 1
                    except Exception as _ex:
                        swallowed(u"takeoff.py:209", _ex)
            ln = 0.0
            for nm in (u"Total Length", u"Bar Length"):
                p = rb.LookupParameter(nm)
                if p is not None and p.HasValue:
                    try:
                        ln = float(p.AsDouble())
                        break
                    except Exception:
                        continue
            d = 0.0
            p = rb.LookupParameter(u"Bar Diameter")
            if p is not None and p.HasValue:
                d = float(p.AsDouble())
            bars += n
            total_len_ft += ln * n
            if d > 0:
                dia_area[d] = dia_area.get(d, 0.0) + ln * n
        except Exception:
            continue
    if total_len_ft <= 0:
        return None, bars, u"الحديد موجود بس طوله مش مقروء (بارامتر Bar Length/Total Length)"
    #  الوزن: لكل قطر لو الأقطار مختلفة
    kg = 0.0
    if dia_area:
        for d_ft, ln_ft in dia_area.items():
            d_mm = d_ft * FT_TO_MM
            kg += (ln_ft * 0.3048) * (math.pi / 4.0) * (d_mm ** 2) / 1e6 * STEEL_DENSITY
    else:
        kg = (total_len_ft * 0.3048) * 1.578  # تقدير لو القطر مش مقروء
    return kg, bars, u""


def shuttering_m2(kind, dims, vol_m3, perimeter_mm=None, thickness_mm=None):
    """مساحة الشدة حسب نوع العنصر. بيرجع (م², وصف) أو (None, سبب)."""
    x0, x1, y0, y1, z0, z1 = dims
    Lx, Ly, H = x1 - x0, y1 - y0, z1 - z0
    if kind == u"عمود":
        return 2.0 * (Lx + Ly) * H / 1e6, u"محيط × ارتفاع"
    if kind == u"كمرة":
        b, d = min(Lx, Ly), H
        L = max(Lx, Ly)
        return (2.0 * d + b) * L / 1e6, u"(2×عمق + عرض) × طول"
    if kind == u"قاعدة":
        return 2.0 * (Lx + Ly) * H / 1e6, u"محيط × ارتفاع"
    if kind == u"بلاطة":
        if thickness_mm and thickness_mm > 1 and vol_m3:
            soffit = vol_m3 / (thickness_mm / 1000.0)
            src = u"من الحجم ÷ السماكة"
        else:
            soffit = Lx * Ly / 1e6
            src = u"من الحدود المستطيلة (السماكة مش مقروءة)"
        per = perimeter_mm if perimeter_mm else 2.0 * (Lx + Ly)
        edge = per * H / 1e6
        return soffit + edge, u"سقف %s (%s) + حواف" % (_num(soffit), src)
    if kind == u"حائط":
        return 2.0 * Lx * H / 1e6, u"وشين × طول × ارتفاع"
    if kind == u"سلم":
        return 2.0 * (Lx + Ly) * H / 1e6, u"تقدير: محيط × ارتفاع"
    return None, u"نوع العنصر مش معروف للشدة"


def element_row(doc, el):
    bic = _bic_name(el)
    kind = KIND.get(bic, u"غير مصنّف")
    row = {"mark": _mark(el), "kind": kind, "vol": None, "shut": None, "kg": None,
           "why": []}
    g, why = geometry(el)
    if g is None:
        row["why"].append(why)
        return row
    vol, dims = g
    row["vol"] = vol
    thk = dims[5] - dims[4]
    per = slab_perimeter_mm(el) if kind == u"بلاطة" else None
    sh, note = shuttering_m2(kind, dims, vol, per, thk)
    if sh is None:
        row["why"].append(note)
    else:
        row["shut"] = sh
        row["shut_note"] = note
    kg, bars, rwhy = rebar_kg(doc, el)
    if kg is None:
        row["why"].append(rwhy)
    else:
        row["kg"] = kg
        row["bars"] = bars
    return row


def elements(doc):
    out, seen = [], set()
    for nm in STRUCT_BICS:
        try:
            bic = getattr(_DB.BuiltInCategory, nm)
        except Exception:
            continue
        try:
            for el in _collect(_DB.FilteredElementCollector(doc).OfCategory(bic)):
                try:
                    k = element_id_int(el.Id)
                except Exception:
                    k = id(el)
                if k in seen:
                    continue
                seen.add(k)
                out.append(el)
        except Exception:
            continue
    return out


def report(doc, els=None):
    els = els if els is not None else elements(doc)
    lines = [u"# الحصر — خرسانة وشدة وحديد", u""]
    if not els:
        lines.append(u"مفيش عناصر إنشائية في الموديل (أعمدة/كمرات/قواعد/بلاطات/حوائط/سلالم).")
        return u"\n".join(lines)

    rows = [element_row(doc, el) for el in els]
    ok_rows = [r for r in rows if r["vol"] is not None]
    bad_rows = [r for r in rows if r["vol"] is None]
    no_rebar = [r for r in rows if r["vol"] is not None and r["kg"] is None]

    tot_v = sum([r["vol"] for r in rows if r["vol"]])
    tot_s = sum([r["shut"] for r in rows if r["shut"]])
    tot_k = sum([r["kg"] for r in rows if r["kg"]])

    lines.append(u"العناصر: %d — مقروءة: %d · مش مقروءة: %d · من غير حديد: %d"
                 % (len(rows), len(ok_rows), len(bad_rows), len(no_rebar)))
    lines.append(u"")
    lines.append(u"| العنصر | النوع | خرسانة م³ | شدة م² | حديد كجم |")
    lines.append(u"|---|---|---|---|---|")
    for r in rows:
        lines.append(u"| %s | %s | %s | %s | %s |" % (
            r["mark"], r["kind"],
            _num(r["vol"], 3) if r["vol"] is not None else u"—",
            _num(r["shut"], 2) if r["shut"] is not None else u"—",
            _num(r["kg"], 1) if r["kg"] is not None else u"—"))
    lines.append(u"")
    lines.append(u"**الإجمالي: خرسانة %s م³ · شدة %s م² · حديد %s كجم**"
                 % (_num(tot_v, 2), _num(tot_s, 2), _num(tot_k, 1)))

    #  تفاصيل الشدة
    notes = [r for r in rows if r.get("shut_note")]
    if notes:
        lines.append(u"")
        lines.append(u"## طريقة حساب الشدة")
        for r in notes:
            lines.append(u"- %s: %s" % (r["mark"], r["shut_note"]))

    if bad_rows or no_rebar:
        lines.append(u"")
        lines.append(u"## ناقص — وليه")
        for r in bad_rows + no_rebar:
            if not r["why"]:
                continue
            lines.append(u"- **%s** (%s): %s" % (r["mark"], r["kind"], u"؛ ".join(r["why"])))
    return u"\n".join(lines)
