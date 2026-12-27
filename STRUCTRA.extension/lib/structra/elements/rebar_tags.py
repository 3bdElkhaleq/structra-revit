# -*- coding: utf-8 -*-
"""تاجات حديد تلقائية في العرض الحالي.

- تجميع الأسياخ اللي على نفس الخط: تاج واحد للمجموعة بـMultiReferenceAnnotation.
- لو MRA مش ممكن: IndependentTag على أول سيخ في المجموعة.
- منع التراكب: التاجات بتتحط بره حدود العنصر، ولو مفيش مكان فاضي السيخ بيتسجل
  «متخطى» بسببه — مفيش تكديس.
- النص من علامة السيخ في الموديل (نفس اللي في BBS).
"""
from structra.revit_compat import element_id_int
from structra.logs import swallowed
from structra.units import MM_PER_FT
from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Structure import *

try:
    from System.Collections.Generic import List
except Exception:
    List = list

from structra.elements import _common
from structra.elements._common import _s, err, warn, info, ok
from structra import tagging

doc = None
uidoc = None
LOG = []

CONFIG = {
    "max_tags": 0,           # 0 = كل الحديد
    "keep_outside": True,
    "tag_type_name": u"",
}

MARK_PARAMS = [u"STRUCTRA_Bar_Mark", u"Mark", u"علامة", u"Bar Mark", u"ScheduleMark",
               u"Comments"]
STRUCT_BICS = ["OST_Walls", "OST_StructuralColumns", "OST_StructuralFraming",
               "OST_StructuralFoundation", "OST_Floors", "OST_Stairs"]


def ok_(m):
    ok(m)


def _mark_of(rb):
    for nm in MARK_PARAMS:
        try:
            p = rb.LookupParameter(nm)
            if p is not None and p.HasValue:
                v = p.AsString()
                if v and v.strip():
                    return v.strip()
        except Exception:
            continue
    return u""


def _plane(view):
    """(origin, right, up) للمستوى اللي بنسقط عليه."""
    try:
        o = view.Origin
        r = view.RightDirection
        u = view.UpDirection
        return ((o.X, o.Y, o.Z), (r.X, r.Y, r.Z), (u.X, u.Y, u.Z))
    except Exception:
        return ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))


def _dot3(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _to_plane(p, plane):
    o, r, u = plane
    d = (p[0] - o[0], p[1] - o[1], p[2] - o[2])
    return (_dot3(d, r) * MM_PER_FT, _dot3(d, u) * MM_PER_FT)  # مم


def _from_plane(pt, plane):
    o, r, u = plane
    x, y = pt[0] / MM_PER_FT, pt[1] / MM_PER_FT
    return XYZ(o[0] + r[0] * x + u[0] * y,
               o[1] + r[1] * x + u[1] * y,
               o[2] + r[2] * x + u[2] * y)


def _centerline(rb):
    try:
        curves = rb.GetCenterlineCurves(False, False, False,
                                        MultiplanarOption.IncludeOnlyPlanarCurves, 0)
    except Exception:
        return None
    try:
        if curves is None or curves.Count == 0:
            return None
        c = curves.get_Item(0)
        return (c.GetEndPoint(0), c.GetEndPoint(1))
    except Exception:
        return None


def _hosts():
    out = []
    try:
        for eid in uidoc.Selection.GetElementIds():
            el = doc.GetElement(eid)
            if el is not None:
                out.append(el)
    except Exception as _ex:
        swallowed(u"elements/rebar_tags.py:107", _ex)
    if out:
        return out
    for nm in STRUCT_BICS:
        try:
            bic = getattr(BuiltInCategory, nm)
        except Exception:
            continue
        try:
            for el in FilteredElementCollector(doc).OfCategory(bic).ToElements():
                out.append(el)
        except Exception:
            continue
    return out


def _rebars_for(hosts):
    hosts_ids = set()
    for h in hosts:
        try:
            hosts_ids.add(element_id_int(h.Id))
        except Exception:
            continue
    out = []
    try:
        for rb in FilteredElementCollector(doc).OfClass(Rebar).ToElements():
            try:
                hid = rb.GetHostId()
                hv = element_id_int(hid)
            except Exception:
                hv = None
            if not hosts_ids or hv in hosts_ids:
                out.append(rb)
    except Exception as _ex:
        swallowed(u"elements/rebar_tags.py:141", _ex)
    return out


def _host_of(rb, hosts):
    try:
        hid = element_id_int(rb.GetHostId())
    except Exception:
        return None
    for h in hosts:
        try:
            if element_id_int(h.Id) == hid:
                return h
        except Exception:
            continue
    return None


def _host_box(host, plane):
    try:
        bb = host.get_BoundingBox(None)
        if bb is None:
            return None
        pts = []
        for x in (bb.Min.X, bb.Max.X):
            for y in (bb.Min.Y, bb.Max.Y):
                for z in (bb.Min.Z, bb.Max.Z):
                    pts.append(_to_plane((x, y, z), plane))
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        return (min(xs), min(ys), max(xs), max(ys))
    except Exception:
        return None


def _rebar_category_id():
    try:
        c = Category.GetCategory(doc, BuiltInCategory.OST_Rebar)
        return c.Id if c is not None else None
    except Exception:
        return None


def _tag_type_id():
    for sym in FilteredElementCollector(doc).OfClass(FamilySymbol).ToElements():
        try:
            cat = sym.Category
            if cat is not None and cat.CategoryType == CategoryType.Annotation:
                return sym.Id
        except Exception:
            continue
    try:
        return doc.GetDefaultElementTypeId(ElementTypeGroup.TagNoteType)
    except Exception:
        return ElementId.InvalidElementId


def _try_mra(view, p, plane):
    """MRA للمجموعة. بيرجع True لو نجح."""
    try:
        mra_type = MultiReferenceAnnotationType.CreateDefault(doc)
        opts = MultiReferenceAnnotationOptions(mra_type)
        opts.TagHeadPosition = _from_plane(p["head"], plane)
        opts.DimensionLineOrigin = _from_plane(p["leader_to"], plane)
        d = p["dir"]
        n = p["normal"]
        opts.DimensionLineDirection = XYZ(d[0], d[1], 0.0)
        opts.DimensionPlaneNormal = XYZ(n[0], n[1], 0.0)
        opts.TagHasLeader = True
        #  المراجع: كل أسياخ المجموعة على نفس خط البُعد — ده اللي بيخلي
        #  MultiReferenceAnnotation يعمل تاج واحد للمجموعة بدل تاج لكل سيخ.
        refs = []
        for b in p.get("bars") or []:
            el = b.get("_el")
            if el is None:
                continue
            try:
                refs.append(Reference(el))
            except Exception:
                continue
        if refs:
            try:
                opts.SetAdditionalReferencesToDimension(List[Reference](refs))
            except Exception:
                try:
                    opts.SetAdditionalReferencesToDimension(refs)
                except Exception as _ex:
                    swallowed(u"elements/rebar_tags.py:228", _ex)
        MultiReferenceAnnotation.Create(doc, view.Id, opts)
        return True
    except Exception:
        return False


def _tag_single(view, p, plane, tag_type):
    try:
        ref = Reference(p["ref_bar"]["_el"])
    except Exception:
        return False
    try:
        t = IndependentTag.Create(doc, tag_type, view.Id, ref, True,
                                  TagOrientation.Horizontal, _from_plane(p["head"], plane))
        try:
            t.TaggedLocalElementId = p["ref_bar"]["_el"].Id
        except Exception as _ex:
            swallowed(u"elements/rebar_tags.py:246", _ex)
        return True
    except Exception:
        return False


def tag_view(document, view, rebars, host_box=None, max_tags=None,
             keep_outside=True):
    """تاجات لمجموعة أسياخ في عرض واحد. بيرجع dict بالإحصاءات.

    بتفترض إن فيه Transaction مفتوحة.
    """
    global doc
    old = doc
    doc = document
    try:
        plane = _plane(view)
        bars = []
        for rb in rebars:
            cl = _centerline(rb)
            if cl is None:
                continue
            bars.append({
                "id": element_id_int(rb.Id),
                "mark": _mark_of(rb),
                "p1": _to_plane((cl[0].X, cl[0].Y, cl[0].Z), plane),
                "p2": _to_plane((cl[1].X, cl[1].Y, cl[1].Z), plane),
                "_el": rb, "mra_ok": True})
        if not bars:
            return {"mra": 0, "single": 0, "skipped": [u"مفيش خطوط حديد مقروءة"],
                    "bars": 0}
        #  إعادة التشغيل: بنسجّل على السيخ نفسه إنه اتعلّم في العرض ده
        existing = set()
        vid = u"%s" % (element_id_int(view.Id),)
        for b in bars:
            try:
                p = b["_el"].LookupParameter(u"STRUCTRA_Tag_View")
                if p is not None and p.HasValue and (p.AsString() or u"").strip() == vid:
                    existing.add(b["id"])
            except Exception:
                continue
        try:
            for t in FilteredElementCollector(doc).OfClass(IndependentTag).ToElements():
                try:
                    existing.add(element_id_int(t.TaggedLocalElementId))
                except Exception:
                    continue
        except Exception as _ex:
            swallowed(u"elements/rebar_tags.py:294", _ex)
        already = [b for b in bars if b["id"] in existing]
        bars = [b for b in bars if b["id"] not in existing]
        if not bars:
            return {"mra": 0, "single": 0, "bars": 0,
                    "skipped": [u"%d سيخ عليهم تاج بالفعل" % (len(already),)]}

        tag_type = _tag_type_id()
        res = tagging.plan(bars, element_box=host_box, max_tags=max_tags,
                           keep_outside=keep_outside)
        mra = single = 0
        skipped = [u"%s: %s" % (s.get("id"), s.get("why")) for s in res["skipped"]]
        def _mark_tagged(pp):
            try:
                for b in pp["bars"]:
                    q = b["_el"].LookupParameter(u"STRUCTRA_Tag_View")
                    if q is not None:
                        q.Set(vid)
            except Exception as _ex:
                swallowed(u"elements/rebar_tags.py:313", _ex)

        for p in res["placements"]:
            done = False
            if p["method"] == "mra":
                done = _try_mra(view, p, plane)
                if done:
                    mra += 1
                    _mark_tagged(p)
            if not done:
                if _tag_single(view, p, plane, tag_type):
                    single += 1
                    _mark_tagged(p)
                else:
                    skipped.append(u"تاج %s فشل في العرض" % (p["text"],))
        return {"mra": mra, "single": single, "skipped": skipped, "bars": len(bars)}
    finally:
        doc = old


def main():
    view = None
    try:
        view = doc.ActiveView
    except Exception:
        view = None
    if view is None:
        err(u"مفيش عرض مفتوح.")
        return u"\n".join(LOG)
    vt = u"%s" % (getattr(view, "ViewType", u""),)
    if vt not in ("FloorPlan", "EngineeringPlan", "Section", "Elevation", "Detail",
                  "ThreeD"):
        warn(u"نوع العرض «%s» — التاجات بتتحط في مسقط/قطاع/ارتفاع." % (vt,))

    hosts = _hosts()
    rebars = _rebars_for(hosts)
    if not rebars:
        err(u"مفيش حديد في العناصر المختارة — شغّل زرار التسليح الأول.")
        return u"\n".join(LOG)

    plane = _plane(view)
    bars, by_host = [], {}
    for rb in rebars:
        cl = _centerline(rb)
        if cl is None:
            continue
        p1 = _to_plane((cl[0].X, cl[0].Y, cl[0].Z), plane)
        p2 = _to_plane((cl[1].X, cl[1].Y, cl[1].Z), plane)
        host = _host_of(rb, hosts)
        bars.append({"id": element_id_int(rb.Id), "mark": _mark_of(rb),
                     "p1": p1, "p2": p2, "_el": rb, "mra_ok": True})
        if host is not None:
            by_host.setdefault(id(host), (host, []))[1].append(bars[-1])

    if not bars:
        err(u"مفيش خطوط حديد مقروءة (GetCenterlineCurves رجّع فاضي).")
        return u"\n".join(LOG)

    tr = Transaction(doc, u"STRUCTRA rebar tags")
    tr.Start()
    made_mra = made_single = 0
    skipped = []
    try:
        for hid, (host, hbars) in by_host.items():
            res = tag_view(doc, view, [b["_el"] for b in hbars],
                           host_box=_host_box(host, plane),
                           max_tags=(CONFIG.get("max_tags") or None),
                           keep_outside=bool(CONFIG.get("keep_outside", True)))
            made_mra += res["mra"]
            made_single += res["single"]
            skipped.extend(res["skipped"])
        tr.Commit()
    except Exception as ex:
        try:
            tr.RollBack()
        except Exception as _ex:
            swallowed(u"elements/rebar_tags.py:389", _ex)
        err(u"خطأ أثناء وضع التاجات: %s" % (_s(ex),))
        return u"\n".join(LOG)

    ok(u"تاجات MRA: %d · تاجات مفردة: %d · متخطى: %d · أسياخ: %d"
       % (made_mra, made_single, len(skipped), len(bars)))
    for s in skipped[:20]:
        info(u"- " + s)
    if len(skipped) > 20:
        info(u"... و%d حالة كمان" % (len(skipped) - 20,))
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
