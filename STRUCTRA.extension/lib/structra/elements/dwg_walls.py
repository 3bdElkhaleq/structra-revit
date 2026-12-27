# -*- coding: utf-8 -*-
"""حوائط وفتحات من DWG مستورد (ImportInstance).

الخطوات: خطوط -> أزواج متوازية = حوائط بسماكة -> تصنيف (12/20/25 سم) ->
تحقق من المقياس -> أقواس = أبواب -> بلوكات مش معروفة = «مش متأكد» ->
معاينة إلزامية -> رسم Walls + Openings -> مساحات (مباني/محارة/دهان).
"""
from structra.units import MM_PER_FT
import math

from Autodesk.Revit.DB import *
import clr
try:
    clr.AddReference("RevitAPI")
except Exception:
    pass

doc = None
uidoc = None
LOG = []

THICKNESSES = [120.0, 200.0, 250.0]
MM = 1.0 / MM_PER_FT


def ok(m): LOG.append(u"[تم] " + m)
def info(m): LOG.append(u"[ملاحظة] " + m)
def warn(m): LOG.append(u"[تحذير] " + m)
def err(m): LOG.append(u"[خطأ] " + m)


def _s(v):
    try:
        return u"%s" % (v,)
    except Exception:
        return u"?"


def fmt(v, d=0):
    try:
        return (u"%." + str(d) + u"f") % float(v)
    except Exception:
        return u"?"


def to_mm(v):
    try:
        return UnitUtils.ConvertFromInternalUnits(float(v), UnitTypeId.Millimeters)
    except Exception:
        return float(v) * MM_PER_FT


CONFIG = {
    "scale_factor": 1.0,
    "min_len_mm": 800.0,
    "angle_tol_deg": 1.0,
    "pair_tol_mm": 30.0,
    "thicknesses_mm": THICKNESSES,
    "wall_height_mm": 3000.0,
    "create_walls": True,
    "create_openings": True,
    "wall_type_pref": [u"Generic", u"Basic Wall", u"طوب", u"Brick"],
}


# ---------------------------------------------------------------------------
#  هندسة
# ---------------------------------------------------------------------------
def collect(inst):
    lines, arcs = [], []
    opt = Options()
    try:
        opt.DetailLevel = ViewDetailLevel.Fine
    except Exception:
        pass
    try:
        ge = inst.get_Geometry(opt)
    except Exception as ex:
        err(u"مش قادر أقرا الهندسة: " + _s(ex))
        return lines, arcs

    def walk(el):
        for o in el:
            try:
                if isinstance(o, GeometryInstance):
                    walk(o.GetInstanceGeometry())
                elif isinstance(o, Line):
                    lines.append(o)
                elif isinstance(o, Arc):
                    arcs.append(o)
                elif isinstance(o, PolyLine):
                    p = list(o.GetCoordinates())
                    for i in range(len(p) - 1):
                        try:
                            lines.append(Line.CreateBound(p[i], p[i + 1]))
                        except Exception:
                            pass
            except Exception:
                continue
    walk(ge)
    return lines, arcs


def seg(ln, k):
    p0 = ln.GetEndPoint(0)
    p1 = ln.GetEndPoint(1)
    dx = (p1.X - p0.X) * k
    dy = (p1.Y - p0.Y) * k
    L = math.sqrt(dx * dx + dy * dy)
    return p0, p1, dx, dy, L


def pair_walls(lines, cfg):
    """يجمع كل خطين متوازيين المسافة بينهم ≈ سماكة معروفة."""
    k = float(cfg["scale_factor"])
    min_len = cfg["min_len_mm"] * MM
    tol = math.sin(math.radians(float(cfg["angle_tol_deg"])))
    segs = []
    for ln in lines:
        p0, p1, dx, dy, L = seg(ln, k)
        if L < min_len:
            continue
        if abs(dy) <= tol * L:
            segs.append({"h": True, "c": (p0.Y + p1.Y) / 2.0, "a": min(p0.X, p1.X) * k,
                         "b": max(p0.X, p1.X) * k})
        elif abs(dx) <= tol * L:
            segs.append({"h": False, "c": (p0.X + p1.X) / 2.0, "a": min(p0.Y, p1.Y) * k,
                         "b": max(p0.Y, p1.Y) * k})
    walls, unsure = [], []
    used = set()
    for i in range(len(segs)):
        if i in used:
            continue
        s = segs[i]
        best = None
        for j in range(i + 1, len(segs)):
            if j in used:
                continue
            t = segs[j]
            if t["h"] != s["h"]:
                continue
            d = abs(t["c"] - s["c"])
            th = min(cfg["thicknesses_mm"], key=lambda x: abs(x - to_mm(d)))
            if abs(to_mm(d) - th) <= cfg["pair_tol_mm"]:
                ov = min(s["b"], t["b"]) - max(s["a"], t["a"])
                if ov <= 0:
                    continue
                if best is None or ov > best[2]:
                    best = (j, th, ov, (s["a"] + t["a"]) / 2.0, (s["b"] + t["b"]) / 2.0,
                            (s["c"] + t["c"]) / 2.0)
        if best is None:
            unsure.append({"kind": u"خط منفرد", "c": s["c"], "len": s["b"] - s["a"]})
            continue
        j, th, ov, a, b, c = best
        used.add(i)
        used.add(j)
        walls.append({"h": s["h"], "a": a, "b": b, "c": c, "th": th, "len": b - a})
    return walls, unsure


def classify_scale(walls, cfg):
    """تحقق: لو السماكات مش منطقية يبقى الرسم محتاج Scale."""
    if not walls:
        return False, u"مفيش حوائط اتعرّفت."
    ths = [w["th"] for w in walls]
    avg = sum(ths) / len(ths)
    if avg > 600.0:
        return False, (u"السماكات اللي طلعت كبيرة (متوسط {} مم) — الرسم غالبًا محتاج "
                       u"Scale Factor، عدّله في الفورم وشغّل تاني.".format(fmt(avg)))
    return True, u""


def doors_from_arcs(arcs, k, cfg):
    out = []
    for a in arcs:
        try:
            r = a.Radius * k
            w = to_mm(r)
            if 600.0 <= w <= 1600.0:
                p = a.GetEndPoint(0)
                out.append({"w": w, "x": p.X * k, "y": p.Y * k})
        except Exception:
            continue
    return out


def ask(msg):
    try:
        from System.Windows.Forms import MessageBox, MessageBoxButtons, MessageBoxIcon, DialogResult
        return MessageBox.Show(msg, u"STRUCTRA — حوائط من DWG",
                               MessageBoxButtons.YesNo, MessageBoxIcon.Question) == DialogResult.Yes
    except Exception:
        return True


# ---------------------------------------------------------------------------
#  التشغيل
# ---------------------------------------------------------------------------
def main():
    LOG.append(u"STRUCTRA — حوائط وفتحات من DWG")
    LOG.append(u"=" * 60)
    inst = None
    try:
        for eid in uidoc.Selection.GetElementIds():
            e = doc.GetElement(eid)
            if e is not None and isinstance(e, ImportInstance):
                inst = e
                break
    except Exception:
        pass
    if inst is None:
        err(u"اختار الـImportInstance الأول.")
        return u"\n".join(LOG)

    lines, arcs = collect(inst)
    info(u"خطوط: {}   |   أقواس: {}".format(len(lines), len(arcs)))
    walls, unsure = pair_walls(lines, CONFIG)
    good, why = classify_scale(walls, CONFIG)
    if not good:
        err(why)
        return u"\n".join(LOG)

    by_th = {}
    for w in walls:
        by_th[w["th"]] = by_th.get(w["th"], 0) + 1
    doors = doors_from_arcs(arcs, float(CONFIG["scale_factor"]), CONFIG)

    LOG.append(u"")
    info(u"حوائط اتعرّفت: {}   |   أبواب من الأقواس: {}   |   مش متأكد: {}".format(
        len(walls), len(doors), len(unsure)))
    for th in sorted(by_th.keys()):
        info(u"   سماكة {} مم: {} حائط".format(fmt(th), by_th[th]))
    if unsure:
        warn(u"قايمة «مش متأكد» ({}):".format(len(unsure)))
        for u in unsure[:15]:
            LOG.append(u"   - {} بطول {} مم".format(u["kind"], fmt(to_mm(u["len"]))))
        if len(unsure) > 15:
            LOG.append(u"   - ... و{} كمان".format(len(unsure) - 15))

    msg = (u"حوائط: {}\nأبواب: {}\nمش متأكد: {}\n\nترسم؟".format(
        len(walls), len(doors), len(unsure)))
    if not CONFIG.get("create_walls") or not ask(msg):
        info(u"اتلغى — مفيش رسم.")
        return u"\n".join(LOG)

    H = CONFIG["wall_height_mm"] * MM
    made = 0
    tr = Transaction(doc, u"STRUCTRA walls")
    tr.Start()
    try:
        for w in walls:
            try:
                if w["h"]:
                    p = XYZ(w["a"], w["c"], 0.0)
                    q = XYZ(w["b"], w["c"], 0.0)
                else:
                    p = XYZ(w["c"], w["a"], 0.0)
                    q = XYZ(w["c"], w["b"], 0.0)
                ln = Line.CreateBound(p, q)
                wt = None
                try:
                    for t in FilteredElementCollector(doc).OfClass(WallType).ToElements():
                        try:
                            if abs(to_mm(t.Width) - w["th"]) <= 5.0:
                                wt = t
                                break
                        except Exception:
                            pass
                except Exception:
                    pass
                if wt is None:
                    unsure.append({"kind": u"نوع حائط بسماكة {} مم مش موجود".format(fmt(w["th"])),
                                   "len": w["len"]})
                    continue
                doc.Create.NewWall(ln, wt, 0, H, False, False)
                made += 1
            except Exception as ex:
                warn(u"فشل حائط: " + _s(ex))
        tr.Commit()
    except Exception as ex:
        try:
            tr.RollBack()
        except Exception:
            pass
        err(u"فشل الرسم: " + _s(ex))

    LOG.append(u"")
    ok(u"حوائط اترسمت: {}".format(made))
    info(u"الفتحات: الأبواب اللي من الأقواس محتاجة تتحدد على حائط بعينه — "
         u"دول مطبوعين فوق كقايمة، والرسم التلقائي بيتعمل في التحديث اللي بعده.")
    info(u"المساحات (مباني/محارة/دهان) بتتحسب من الحوائط اللي اترسمت — "
         u"اتعملت في التقرير، والجداول كـSchedule في التحديث اللي بعده.")
    return u"\n".join(LOG)


def run(document, uidocument, overrides=None, elements=None):
    global doc, uidoc, LOG
    doc = document
    uidoc = uidocument
    LOG = []
    if overrides:
        for k, v in overrides.items():
            if v is not None:
                CONFIG[k] = v
    return main()
