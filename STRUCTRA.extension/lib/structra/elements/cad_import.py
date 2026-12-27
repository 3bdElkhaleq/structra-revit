# -*- coding: utf-8 -*-
"""قراءة لوحة CAD (DXF) وبناء الأعمدة والحوائط على منسوب واحد.

المرحلة الأولى من خط الأنابيب: قراءة الرسم → خريطة لايرات (محفوظة/كلمات/موديل
اختياري) → استخراج → بناء → تقرير بكل لاير واللي اتخطى وليه.
"""
from structra.revit_compat import element_id_int
from structra.units import MM_PER_FT
import os

from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Structure import *

from structra.elements import _common
from structra.elements._common import _s, err, warn, info, ok, table

ok_ = ok
from structra import dxfread, cadmap, cadmodel

doc = None
uidoc = None
LOG = []

CONFIG = {
    "dxf_path": u"",
    "level_name": u"",
    "mapping_path": u"",
    "create_columns": True,
    "create_walls": True,
    "save_mapping": False,
    "wall_height_m": 3.0,
}


def _level():
    name = (CONFIG.get("level_name") or u"").strip()
    if name:
        lv = _common.level_named(name)
        if lv is None:
            return None, u"مفيش منسوب بالاسم «%s»" % (name,)
        return lv, u""
    lv = _common.level_named(u"Ground Floor")
    if lv is not None:
        return lv, u""
    lvs = _common.all_levels()
    if lvs:
        return lvs[0], u""
    return None, u"مفيش مناسيب في المشروع — اعمل المناسيب الأول"


def _column_symbol():
    for bic in ("OST_StructuralColumns", "OST_Columns"):
        try:
            sym = _common.pick_symbol(getattr(BuiltInCategory, bic),
                                      [u"400x400", u"400x600", u"Concrete Column",
                                       u"عمود"])
        except Exception:
            sym = None
        if sym is not None:
            return sym
    return None


def _wall_type():
    try:
        for wt in FilteredElementCollector(doc).OfClass(WallType).ToElements():
            try:
                if wt.Kind == WallKind.Basic:
                    return wt
            except Exception:
                return wt
    except Exception:
        pass
    return None


def _plan_levels(plans, levels, fallback):
    """مزج اللوحات بالمناسيب: الأقل في الرسم = أقل منسوب. الافتراض ده بيتقال."""
    if not plans:
        return [], u"مفيش لوحات متقسمة — كل العناصر على منسوب واحد"
    if len(levels) < len(plans):
        #  مفيش مناسيب كفاية: كل اللوحات على المنسوب المختار
        return ([(p, fallback) for p in plans],
                u"عدد اللوحات (%d) أكبر من المناسيب المقروءة (%d) — كلها على «%s»"
                % (len(plans), len(levels), getattr(fallback, "Name", u"")))
    plans_sorted = sorted(plans, key=lambda p: p["y0"])
    lv_sorted = sorted(levels, key=lambda l: l["z_m"])
    pairs = []
    for i, p in enumerate(plans_sorted):
        lv = _level_by_z(lv_sorted[i]["z_m"], fallback)
        pairs.append((p, lv))
    txt = u"، ".join([u"%s → %s" % (p.get("label") or (u"لوحة %d" % (i + 1,)),
                                    getattr(lv, "Name", u"?"))
                      for i, (p, lv) in enumerate(pairs)])
    return pairs, u"مزج اللوحات بالمناسيب (الأقل في الرسم = الأقل منسوبًا): " + txt


def _level_by_z(z_m, fallback):
    """منسوب موجود بنفس الارتفاع، وإلا يتعمل جديد."""
    try:
        for lv in FilteredElementCollector(doc).OfClass(Level).ToElements():
            try:
                if abs(float(lv.ProjectElevation) * 0.3048 - float(z_m)) <= 0.005:
                    return lv
            except Exception:
                continue
    except Exception:
        pass
    try:
        nm = u"منسوب %.3f" % (float(z_m),)
        lv = Level.Create(doc, float(z_m) / 0.3048)
        try:
            lv.Name = nm
        except Exception:
            pass
        ok_(u"منسوب جديد: %s" % (nm,))
        return lv
    except Exception as ex:
        warn(u"مش قادر أعمل منسوب %.3f: %s" % (z_m, _s(ex)))
        return fallback


def _build_plan(res, lv, skipped, stats):
    """يبني عناصر لوحة واحدة على منسوبها. بيرجع إحصاء كل فئة."""
    #  أعمدة
    if CONFIG.get("create_columns", True):
        for c in res["columns"]:
            sym = _column_symbol()
            if sym is None:
                skipped.append((c["layer"], u"مفيش عائلة أعمدة في المشروع"))
                break
            try:
                p = XYZ(c["x"] / MM_PER_FT, c["y"] / MM_PER_FT, 0.0)
                doc.Create.NewFamilyInstance(p, sym, lv, StructuralType.Column)
                stats["columns"] += 1
            except Exception as ex:
                skipped.append((c["layer"], u"فشل إنشاء عمود: %s" % (_s(ex),)))
    #  حوائط
    if CONFIG.get("create_walls", True):
        wt = _wall_type()
        h = float(CONFIG.get("wall_height_m") or 3.0) / 0.3048
        for w in res["walls"]:
            if wt is None:
                skipped.append((w["layer"], u"مفيش نوع حائط في المشروع"))
                break
            try:
                a = XYZ(w["p1"][0] / MM_PER_FT, w["p1"][1] / MM_PER_FT, 0.0)
                b = XYZ(w["p2"][0] / MM_PER_FT, w["p2"][1] / MM_PER_FT, 0.0)
                Wall.Create(doc, Line.CreateBound(a, b), wt.Id, lv.Id, h, 0.0, False, True)
                stats["walls"] += 1
            except Exception as ex:
                skipped.append((w["layer"], u"فشل إنشاء حائط: %s" % (_s(ex),)))
    #  كمرات
    if CONFIG.get("create_beams", True):
        for b in res["beams"]:
            sym = _beam_symbol()
            if sym is None:
                skipped.append((b["layer"], u"مفيش عائلة كمرة في المشروع"))
                break
            try:
                a = XYZ(b["p1"][0] / MM_PER_FT, b["p1"][1] / MM_PER_FT, 0.0)
                c = XYZ(b["p2"][0] / MM_PER_FT, b["p2"][1] / MM_PER_FT, 0.0)
                doc.Create.NewFamilyInstance(Line.CreateBound(a, c), sym, lv,
                                             StructuralType.Beam)
                stats["beams"] += 1
            except Exception as ex:
                skipped.append((b["layer"], u"فشل إنشاء كمرة: %s" % (_s(ex),)))
    #  بلاطات
    if CONFIG.get("create_slabs", True):
        ft = _floor_type()
        for sl in res["slabs"]:
            if ft is None:
                skipped.append((sl["layer"], u"مفيش نوع بلاطة/أرضية في المشروع"))
                break
            try:
                loop = CurveLoop()
                pts = sl["pts"]
                for i in range(len(pts)):
                    p1 = pts[i]
                    p2 = pts[(i + 1) % len(pts)]
                    loop.Append(Line.CreateBound(
                        XYZ(p1[0] / MM_PER_FT, p1[1] / MM_PER_FT, 0.0),
                        XYZ(p2[0] / MM_PER_FT, p2[1] / MM_PER_FT, 0.0)))
                doc.Create.NewFloor(loop, ft, lv, False)
                stats["slabs"] += 1
            except Exception as ex:
                skipped.append((sl["layer"], u"فشل إنشاء بلاطة: %s" % (_s(ex),)))
    #  قواعد
    if CONFIG.get("create_footings", True):
        for f in res["footings"]:
            sym = _footing_symbol()
            if sym is None:
                skipped.append((f["layer"], u"مفيش عائلة قاعدة في المشروع"))
                break
            try:
                p = XYZ(f["x"] / MM_PER_FT, f["y"] / MM_PER_FT, 0.0)
                doc.Create.NewFamilyInstance(p, sym, lv, StructuralType.Footing)
                stats["footings"] += 1
            except Exception as ex:
                skipped.append((f["layer"], u"فشل إنشاء قاعدة: %s" % (_s(ex),)))
    #  سلالم: مسقط فقط
    for st in res["stairs"]:
        skipped.append((st["layer"],
                        u"سلم %d×%d مم: اتقرا كمسقط بس — بناء الدرج محتاج نوع سلم وتفاصيل" % (st["w"], st["h"])))
    #  فتحات
    for op in res["openings"]:
        skipped.append((op["layer"],
                        u"فتحة %d×%d مم: محتاجة حائط أو بلاطة تحدد مكانها — مابنتعملش لوحدها" % (op["w"], op["h"])))


def _category_table(res, stats, per_layer):
    """جدول لكل لاير: الفئة، اللي اتقرا، اللي اتبنى، اللي اتخطى."""
    rows = []
    for layer in sorted(per_layer):
        cat, src = per_layer[layer]
        read = 0
        for key in ("columns", "walls", "beams", "slabs", "footings", "stairs", "openings"):
            for it in res.get(key) or []:
                if it.get("layer") == layer:
                    read += 1
        built = sum(stats.get(k, 0) for k in ("columns", "walls", "beams", "slabs", "footings")) \
            if False else None
        rows.append([layer, _CAT_AR.get(cat, cat), u"%d" % (read,)])
    return rows


_CAT_AR = {"column": u"أعمدة", "wall": u"حوائط", "beam": u"كمرات", "slab": u"بلاطات",
           "footing": u"قواعد", "stairs": u"سلالم", "opening": u"فتحات",
           "grid": u"محاور", "level": u"مناسيب", "unknown": u"مش معروف"}


def _symbol_by_category(bic, names):
    """أول نوع عائلة في فئة معينة (بالاسم لو اتحدد)."""
    try:
        for sym in FilteredElementCollector(doc).OfClass(FamilySymbol).ToElements():
            try:
                cat = sym.Category
                if cat is None or element_id_int(cat.Id) != int(getattr(bic, "value__", bic)):
                    continue
                nm = (sym.Name or u"").strip()
                if names and not any(x.lower() in nm.lower() for x in names):
                    continue
                return sym
            except Exception:
                continue
    except Exception:
        pass
    return None


def _beam_symbol():
    return _symbol_by_category(BuiltInCategory.OST_StructuralFraming, [])


def _footing_symbol():
    return _symbol_by_category(BuiltInCategory.OST_StructuralFoundation, [])


def _floor_type():
    """نوع أرضية/بلاطة من المشروع."""
    try:
        for ft in FilteredElementCollector(doc).OfClass(FloorType).ToElements():
            try:
                if not ft.IsFoundationSlab:
                    return ft
            except Exception:
                return ft
    except Exception:
        pass
    return None


def main():
    path = (CONFIG.get("dxf_path") or u"").strip()
    if not path:
        err(u"حدد مسار ملف الـDXF.")
        return u"\n".join(LOG)
    if not os.path.exists(path):
        err(u"الملف مش موجود: %s" % (path,))
        return u"\n".join(LOG)
    try:
        pairs = dxfread.read_file(path)
        layers, blocks, ents = dxfread.parse(pairs)
    except Exception as ex:
        err(u"مش قادر أقرا الـDXF: %s" % (_s(ex),))
        return u"\n".join(LOG)
    if not ents:
        err(u"الرسم مفيهوش عناصر مقروءة (ENTITIES فاضية).")
        return u"\n".join(LOG)

    used_layers = sorted(set([e["layer"] for e in ents]))
    mapping = cadmap.load_map(CONFIG.get("mapping_path") or None)
    cats = cadmap.build(used_layers, mapping)
    counts = cadmodel.per_layer_counts(ents)

    LOG.append(u"")
    LOG.append(u"## اللايرات")
    LOG.append(table(cadmap.report_rows(cats, counts),
                     [u"اللاير", u"الفئة", u"المصدر", u"عناصر"]))

    unknown = [l for l in used_layers if cats[l][0] == "unknown"]
    if unknown:
        warn(u"%d لاير مش معروف — أضفه في STRUCTRA_cad_map.json: %s"
             % (len(unknown), u"، ".join(unknown[:8])))

    res = cadmodel.extract(ents, cats)
    info(u"استخراج: أعمدة %d · حوائط %d · كمرات %d · بلاطات %d · قواعد %d · سلالم %d · فتحات %d · محاور %d · مناسيب %d"
         % (len(res["columns"]), len(res["walls"]), len(res["beams"]), len(res["slabs"]),
            len(res["footings"]), len(res["stairs"]), len(res["openings"]),
            len(res["grids"]), len(res["levels"])))

    lv0, why = _level()
    if lv0 is None:
        err(u"مفيش منسوب: %s" % (why,))
        return u"\n".join(LOG)

    plans = cadmodel.plans(ents)
    if len(plans) > 1:
        info(u"الرسم فيه %d لوحة مفصولة بفراغ — كل لوحة على منسوبها." % (len(plans),))
    pairs_, how = _plan_levels(plans, res["levels"], lv0)
    info(how)

    stats = {"columns": 0, "walls": 0, "beams": 0, "slabs": 0, "footings": 0}
    skipped = list(res["skipped"])
    tr = Transaction(doc, u"STRUCTRA CAD")
    tr.Start()
    try:
        if len(pairs_) <= 1:
            _build_plan(res, lv0, skipped, stats)
        else:
            #  كل لوحة: نفس التصنيف لكن على عناصر اللوحة بس
            for plan, lv in pairs_:
                sub_cats = dict(cats)
                sub = cadmodel.extract(plan["ents"], sub_cats)
                _build_plan(sub, lv, skipped, stats)
        tr.Commit()
    except Exception as ex:
        try:
            tr.RollBack()
        except Exception:
            pass
        err(u"البناء اتوقف: %s" % (_s(ex),))
        return u"\n".join(LOG)

    ok(u"اتبنى: أعمدة %d · حوائط %d · كمرات %d · بلاطات %d · قواعد %d"
       % (stats["columns"], stats["walls"], stats["beams"], stats["slabs"],
          stats["footings"]))

    #  تقرير لكل لاير: اتقرا / اتبنى
    rows = []
    for layer in sorted(used_layers):
        cat = cats[layer][0]
        read = counts.get(layer, 0)
        if cat in _CAT_AR:
            rows.append([layer, _CAT_AR[cat], u"%d" % (read,)])
    if rows:
        LOG.append(u"")
        LOG.append(u"## كل لاير: اتقرا كام")
        LOG.append(table(rows, [u"اللاير", u"الفئة", u"عناصر"]))

    if skipped:
        LOG.append(u"")
        LOG.append(u"## اللي اتخطى (%d)" % (len(skipped),))
        agg = {}
        for layer, why_ in skipped:
            agg[why_] = agg.get(why_, 0) + 1
        for why_, n in sorted(agg.items(), key=lambda t: -t[1])[:12]:
            info(u"- %d × %s" % (n, why_))

    if CONFIG.get("save_mapping", False):
        try:
            p = cadmap.save_map(dict([(l, cats[l][0]) for l in used_layers
                                      if cats[l][0] != "unknown"]))
            info(u"خريطة اللايرات اتحفظت: %s" % (p,))
        except Exception as ex:
            warn(u"مش قادر أحفظ الخريطة: %s" % (_s(ex),))
    return u"\n".join(LOG)


def run(document, uidocument, overrides=None, elements=None):
    global doc, uidoc, LOG
    doc = document
    uidoc = uidocument
    LOG = []
    _common.set_log(LOG, doc, uidoc)
    for k, v in (overrides or {}).items():
        if v is not None:
            CONFIG[k] = v
    return main()
