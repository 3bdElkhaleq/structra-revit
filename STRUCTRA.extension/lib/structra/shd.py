# -*- coding: utf-8 -*-
"""لوحة شوب دروينج لعنصر — الحسابات الخالصة (من غير ريفيت).

بتاخد بيانات العنصر (النوع، الأبعاد، المنسوب، والحديد) وبترجع:
  - مستطيل المسقط ومستطيل القطاع بالمليمتر
  - سلاسل الأبعاد بالسنتيمتر
  - خطوط المناسيب
  - كولات العلامات (Mark / القطر / المسافة) اللي بتطابق BBS
  - بيانات التايتل بلوك
مفيش رقم بيتخترع: أي بعد مش مقروء من العنصر بيتكتب None وبينزل في «ناقص».
"""

# نوع العنصر -> (اسم عربي, إنجليزي, إحداثيات المسقط: (b, l), القطاع: (b, h))
TYPES = {
    "footing": (u"قاعدة منفصلة", u"Isolated Footing", "b_l", "b_t"),
    "footing2": (u"قاعدة مشتركة", u"Combined Footing", "b_l", "b_t"),
    "raft": (u"لبشة", u"Raft", "b_l", "t"),
    "mieda": (u"ميدة", u"Grade Beam", "b_l", "b_h"),
    "column": (u"عمود", u"Column", "b_h", "b_h"),
    "beam": (u"كمرة", u"Beam", "l_b", "b_h"),
    "slab": (u"بلاطة سوليد", u"Solid Slab", "b_l", "t"),
    "slab_flat": (u"فلات سلاب", u"Flat Slab", "b_l", "t"),
    "slab_hollow": (u"هولو بلوك", u"Hollow Block", "b_l", "t"),
    "stairs": (u"سلم", u"Stairs", "l_w", "h"),
    "cantilever": (u"كابولي", u"Cantilever", "l_b", "b_h"),
    "retaining": (u"حائط ساند", u"Retaining Wall", "l_b", "b_h"),
}

SUPPORTED = list(TYPES.keys())


def guess_type(element_type_name, category_name):
    """يحدد نوع العنصر من اسم النوع/الفئة. بيرجع مفتاح أو None."""
    t = (u"%s %s" % (element_type_name or u"", category_name or u"")).lower()
    if u"raft" in t or u"لبشة" in t:
        return "raft"
    if u"combined" in t or u"مشترك" in t:
        return "footing2"
    if u"footing" in t or u"قاعد" in t or u"foundation" in t:
        return "footing"
    if u"grade" in t or u"mieda" in t or u"ميدة" in t:
        return "mieda"
    if u"column" in t or u"عمود" in t:
        return "column"
    if u"beam" in t or u"كمر" in t:
        return "beam"
    if u"hollow" in t or u"هولو" in t:
        return "slab_hollow"
    if u"flat" in t or u"فلات" in t:
        return "slab_flat"
    if u"slab" in t or u"floor" in t or u"بلاط" in t:
        return "slab"
    if u"stair" in t or u"سلم" in t:
        return "stairs"
    if u"cantilever" in t or u"كابول" in t:
        return "cantilever"
    if u"retain" in t or u"ساندة" in t:
        return "retaining"
    return None


def cm(mm):
    return None if mm is None else round(float(mm) / 10.0, 1)


def geometry(kind, dims):
    """dims = {'b':mm,'l':mm,'h':mm,'t':mm} -> (plan (w,h), section (w,h))"""
    b, l, h, t = dims.get("b"), dims.get("l"), dims.get("h"), dims.get("t")
    if kind in ("footing", "footing2", "raft"):
        return ((b, l), (b, t))
    if kind == "mieda":
        return ((l, b), (b, h))
    if kind == "column":
        return ((b, h), (b, h))
    if kind == "beam":
        return ((l, b), (b, h))
    if kind in ("slab", "slab_flat", "slab_hollow"):
        return ((b, l), (b, t))
    if kind == "stairs":
        return ((l, b), (l, h))
    if kind == "cantilever":
        return ((l, b), (l, h))
    if kind == "retaining":
        return ((l, b), (b, h))
    return ((b, l), (b, t))


def dimension_strings(kind, dims):
    """سلاسل الأبعاد بالسنتيمتر: [(التسمية, القيمة)]"""
    out = []
    b, l, h, t = dims.get("b"), dims.get("l"), dims.get("h"), dims.get("t")
    if kind in ("footing", "footing2", "raft"):
        out = [(u"العرض B", cm(b)), (u"الطول L", cm(l)), (u"السمك T", cm(t))]
    elif kind == "mieda":
        out = [(u"العرض b", cm(b)), (u"العمق h", cm(h)), (u"الطول L", cm(l))]
    elif kind == "column":
        out = [(u"b", cm(b)), (u"h", cm(h))]
    elif kind == "beam":
        out = [(u"العرض b", cm(b)), (u"العمق h", cm(h)), (u"البحر L", cm(l))]
    elif kind in ("slab", "slab_flat", "slab_hollow"):
        out = [(u"العرض B", cm(b)), (u"الطول L", cm(l)), (u"السمك t", cm(t))]
    elif kind == "stairs":
        out = [(u"العرض w", cm(b)), (u"الطول L", cm(l)), (u"الارتفاع H", cm(h))]
    elif kind in ("cantilever", "retaining"):
        out = [(u"الطول L", cm(l)), (u"العرض b", cm(b)), (u"العمق h", cm(h))]
    return [(k, v) for k, v in out if v is not None]


def level_marks(level_name, elevation_mm, top_mm=None):
    """خطوط المناسيب: منسوب أسفل العنصر وأعلاه."""
    out = [(level_name or u"منسوب", None if elevation_mm is None else round(elevation_mm / 1000.0, 3))]
    if top_mm is not None and elevation_mm is not None:
        out.append((u"أعلى العنصر", round((elevation_mm + top_mm) / 1000.0, 3)))
    return out


def callouts(rebars):
    """كولات الحديد: [(العلامة, القطر, المسافة, العدد, النص)] — نفس أرقام BBS."""
    out = []
    for r in rebars or []:
        mark = (r.get("mark") or u"").strip() or u"—"
        dia = r.get("dia_mm")
        spacing = r.get("spacing_mm")
        qty = r.get("qty")
        parts = [mark]
        if dia:
            parts.append(u"T%s" % (int(round(dia)),))
        if spacing:
            parts.append(u"@%s" % (int(round(spacing)),))
        elif qty:
            parts.append(u"%d سيخ" % (int(qty),))
        out.append((mark, dia, spacing, qty, u" ".join(parts)))
    return out


def drawing_spec(kind, dims, level_name, elevation_mm, rebars, scale=50,
                 sheet="A1", number=u"SHD-01", revision=u"0", date=u""):
    """كل بيانات اللوحة في dict واحد (يتختبر من غير ريفيت)."""
    info = TYPES.get(kind)
    plan, section = geometry(kind, dims)
    top = None
    if kind in ("column",):
        top = dims.get("h")
    elif kind in ("beam", "cantilever", "retaining", "mieda"):
        top = dims.get("h")
    elif kind in ("slab", "slab_flat", "slab_hollow", "footing", "footing2", "raft"):
        top = dims.get("t")
    elif kind == "stairs":
        top = dims.get("h")
    missing = []
    if not info:
        missing.append(u"نوع العنصر مش معروف: %s" % (kind,))
    for k, v in (("plan", plan), ("section", section)):
        if not v or v[0] is None or v[1] is None:
            missing.append(u"أبعاد %s ناقصة" % (u"المسقط" if k == "plan" else u"القطاع",))
    if not rebars:
        missing.append(u"مفيش حديد على العنصر — اللوحة هتطلع من غير حديد")
    return {
        "kind": kind,
        "title_ar": info[0] if info else kind,
        "title_en": info[1] if info else kind,
        "plan": plan,
        "section": section,
        "dims": dimension_strings(kind, dims),
        "levels": level_marks(level_name, elevation_mm, top),
        "callouts": callouts(rebars),
        "scale": scale,
        "sheet": sheet,
        "number": number,
        "revision": revision,
        "date": date,
        "missing": missing,
    }
