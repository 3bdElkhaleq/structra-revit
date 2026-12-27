# -*- coding: utf-8 -*-
"""تحويل DWG مستورد (ImportInstance) لمحاور Grid حقيقية.

الخطوات:
  1) بناخد هندسة الـImportInstance في إحداثيات المشروع (GetInstanceGeometry).
  2) بنفلتر الخطوط الطويلة في الاتجاهين X و Y (بالاتجاه والطول، مش بالطبقة).
  3) بنجمّع الخطوط المتوازية اللي على نفس الإحداثي في محور واحد.
  4) بنقرا النصوص اللي جنب أطراف الخطوط ونستخدمها كأسماء، وإلا A,B,C و 1,2,3.
  5) بنعرض المعاينة (عدد المحاور + المسافات + الأسماء) ونستأذن قبل التنفيذ.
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


def ok(m):
    LOG.append(u"[تم] " + m)


def info(m):
    LOG.append(u"[ملاحظة] " + m)


def warn(m):
    LOG.append(u"[تحذير] " + m)


def err(m):
    LOG.append(u"[خطأ] " + m)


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


MM = 1.0 / MM_PER_FT


def to_mm(v):
    try:
        return UnitUtils.ConvertFromInternalUnits(float(v), UnitTypeId.Millimeters)
    except Exception:
        return float(v) * MM_PER_FT


CONFIG = {
    "min_length_mm": 2000.0,      # أقل طول لخط يتحول لمحور
    "merge_tol_mm": 25.0,         # مسامحة تجميع الخطوط على نفس الإحداثي
    "angle_tol_deg": 1.5,         # مسامحة الاستقامة (أفقي/رأسي)
    "label_max_dist_mm": 1500.0,  # أقصى مسافة بين النص والخط
    "names_x": u"123456789",
    "names_y": u"ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    "prefix_x": u"",
    "prefix_y": u"",
    "create": True,
}


# ---------------------------------------------------------------------------
#  استخراج الخطوط والنصوص
# ---------------------------------------------------------------------------
def collect_geometry(inst):
    """يرجع (lines, texts) في إحداثيات المشروع."""
    lines, texts = [], []
    opt = Options()
    try:
        opt.ComputeReferences = False
        opt.DetailLevel = ViewDetailLevel.Fine
    except Exception:
        pass
    try:
        ge = inst.get_Geometry(opt)
    except Exception as ex:
        err(u"مش قادر أقرا هندسة الـImportInstance: " + _s(ex))
        return lines, texts
    if ge is None:
        return lines, texts

    def walk(element):
        for obj in element:
            try:
                if isinstance(obj, GeometryInstance):
                    try:
                        sub = obj.GetInstanceGeometry()
                    except Exception:
                        sub = obj.GetSymbolGeometry()
                    if sub is not None:
                        walk(sub)
                    continue
                if isinstance(obj, Line):
                    lines.append(obj)
                    continue
                if isinstance(obj, PolyLine):
                    pts = list(obj.GetCoordinates())
                    for i in range(len(pts) - 1):
                        try:
                            lines.append(Line.CreateBound(pts[i], pts[i + 1]))
                        except Exception:
                            pass
                    continue
                # نصوص الـCAD
                try:
                    txt = obj.Text
                    pos = obj.Position
                    if txt:
                        texts.append((pos, _s(txt).strip()))
                        continue
                except Exception:
                    pass
                try:
                    txt = obj.Value
                    pos = obj.Position
                    if txt:
                        texts.append((pos, _s(txt).strip()))
                except Exception:
                    pass
            except Exception:
                continue

    walk(ge)
    return lines, texts


# ---------------------------------------------------------------------------
#  التجميع في محاور
# ---------------------------------------------------------------------------
def classify(lines, cfg):
    """يرجع dict فيه horiz و vert: كل عنصر (إحداثي ثابت, بداية, نهاية)."""
    min_len = cfg["min_length_mm"] * MM
    tol = math.sin(math.radians(float(cfg["angle_tol_deg"])))
    horiz, vert = [], []
    for ln in lines:
        try:
            p0 = ln.GetEndPoint(0)
            p1 = ln.GetEndPoint(1)
        except Exception:
            continue
        dx = p1.X - p0.X
        dy = p1.Y - p0.Y
        L = math.sqrt(dx * dx + dy * dy)
        if L < min_len or L < 1e-9:
            continue
        if abs(dy) <= tol * L:            # أفقي
            horiz.append({"c": (p0.Y + p1.Y) / 2.0, "a": min(p0.X, p1.X),
                          "b": max(p0.X, p1.X), "L": L})
        elif abs(dx) <= tol * L:          # رأسي
            vert.append({"c": (p0.X + p1.X) / 2.0, "a": min(p0.Y, p1.Y),
                         "b": max(p0.Y, p1.Y), "L": L})
    return horiz, vert


def cluster(items, tol_ft):
    """تجميع الخطوط اللي على نفس الإحداثي في محور واحد."""
    items = sorted(items, key=lambda x: x["c"])
    groups = []
    for it in items:
        if groups and abs(it["c"] - groups[-1]["c"]) <= tol_ft:
            g = groups[-1]
            n = g["n"] + 1
            g["c"] = (g["c"] * g["n"] + it["c"]) / n
            g["n"] = n
            g["a"] = min(g["a"], it["a"])
            g["b"] = max(g["b"], it["b"])
        else:
            groups.append({"c": it["c"], "a": it["a"], "b": it["b"], "n": 1})
    return groups


def name_axes(groups, letters, prefix):
    """تسمية المحاور بالحروف/الأرقام المتاحة."""
    out = []
    for i, g in enumerate(groups):
        if i < len(letters):
            nm = letters[i]
        else:
            nm = u"%s%d" % (letters[-1] if letters else u"G", i + 1)
        out.append((prefix + nm, g))
    return out


def labels_near(texts, groups, max_dist_ft, horizontal):
    """اسم المحور من أقرب نص لطرف الخط (لو موجود)."""
    res = {}
    for idx, g in enumerate(groups):
        best = None
        bestd = None
        for pos, txt in texts:
            if not txt or len(txt) > 6:
                continue
            # النص لازم يكون على نفس الإحداثي تقريبًا (على امتداد المحور)
            c = pos.Y if horizontal else pos.X
            if abs(c - g["c"]) > max_dist_ft:
                continue
            a = pos.X if horizontal else pos.Y
            # وبره حدود الخط شوية (عند الطرف)
            d = min(abs(a - g["a"]), abs(a - g["b"]))
            if d > max_dist_ft:
                continue
            if bestd is None or d < bestd:
                bestd = d
                best = txt
        if best:
            res[idx] = best
    return res


# ---------------------------------------------------------------------------
#  التشغيل
# ---------------------------------------------------------------------------
def ask_confirm(msg):
    try:
        from System.Windows.Forms import MessageBox, MessageBoxButtons, MessageBoxIcon, DialogResult
        return MessageBox.Show(msg, u"STRUCTRA — تحويل DWG لمحاور",
                               MessageBoxButtons.YesNo, MessageBoxIcon.Question) == DialogResult.Yes
    except Exception:
        return True


def main():
    LOG.append(u"STRUCTRA — تحويل DWG مستورد لمحاور Grid")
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
        err(u"اختار ImportInstance (الـDWG المستورد) الأول، وبعدين شغّل تاني.")
        return u"\n".join(LOG)

    lines, texts = collect_geometry(inst)
    info(u"خطوط: {}   |   نصوص: {}".format(len(lines), len(texts)))
    if not lines:
        err(u"مفيش خطوط في الـDWG (ممكن يكون exploded أو محتاج Explode منك).")
        return u"\n".join(LOG)

    tol_ft = CONFIG["merge_tol_mm"] * MM
    horiz, vert = classify(lines, CONFIG)
    info(u"خطوط أفقية صالحة: {}   |   رأسية: {}".format(len(horiz), len(vert)))

    gx = cluster(horiz, tol_ft)   # محاور بتتحرك في X (Y ثابت)
    gy = cluster(vert, tol_ft)    # محاور بتتحرك في Y (X ثابت)
    if not gx and not gy:
        err(u"مفيش خطوط طويلة كفاية (min_length_mm = {} مم).".format(
            fmt(CONFIG["min_length_mm"])))
        return u"\n".join(LOG)

    named_x = name_axes(gx, CONFIG["names_y"], CONFIG["prefix_y"])
    named_y = name_axes(gy, CONFIG["names_x"], CONFIG["prefix_x"])

    lab_x = labels_near(texts, gx, CONFIG["label_max_dist_mm"] * MM, True)
    lab_y = labels_near(texts, gy, CONFIG["label_max_dist_mm"] * MM, False)
    info(u"أسماء مقروءة من الـDWG: {} أفقي + {} رأسي".format(len(lab_x), len(lab_y)))

    rows = []
    for i, (nm, g) in enumerate(named_x):
        rows.append([lab_x.get(i, nm), u"X", fmt(to_mm(g["c"]) / 1000.0, 2)])
    for i, (nm, g) in enumerate(named_y):
        rows.append([lab_y.get(i, nm), u"Y", fmt(to_mm(g["c"]) / 1000.0, 2)])

    LOG.append(u"")
    LOG.append(u"  ".join([u"المحور".ljust(10), u"الاتجاه".ljust(8), u"الإحداثي (م)".ljust(14)]))
    for r in rows[:80]:
        LOG.append(u"  ".join([r[0].ljust(10), r[1].ljust(8), r[2].ljust(14)]))
    if len(rows) > 80:
        info(u"... و{} محور كمان".format(len(rows) - 80))

    xs = sorted([to_mm(g["c"]) for g in gx])
    ys = sorted([to_mm(g["c"]) for g in gy])
    for nm, arr in ((u"X", xs), (u"Y", ys)):
        if len(arr) > 1:
            sp = [arr[i] - arr[i - 1] for i in range(1, len(arr))]
            LOG.append(u"")
            info(u"مسافات {} (مم): {}   |   الإجمالي: {}".format(
                nm, u" / ".join([fmt(v) for v in sp]), fmt(sum(sp))))

    msg = (u"هيتعمل {} محور ({} أفقي + {} رأسي).\n\nتنفيذ؟".format(
        len(rows), len(gx), len(gy)))
    if not CONFIG.get("create", True) or not ask_confirm(msg):
        info(u"المستخدم لغى — مفيش محاور اتعملت.")
        return u"\n".join(LOG)

    made = 0
    failed = 0
    tr = Transaction(doc, u"STRUCTRA grids")
    tr.Start()
    try:
        z = 0.0
        for i, (nm, g) in enumerate(named_x):
            try:
                ln = Line.CreateBound(XYZ(g["a"], g["c"], z), XYZ(g["b"], g["c"], z))
                gr = Grid.Create(doc, ln)
                gr.Name = lab_x.get(i, nm)
                made += 1
            except Exception as ex:
                failed += 1
                err(u"فشل محور {}: {}".format(lab_x.get(i, nm), _s(ex)))
        for i, (nm, g) in enumerate(named_y):
            try:
                ln = Line.CreateBound(XYZ(g["c"], g["a"], z), XYZ(g["c"], g["b"], z))
                gr = Grid.Create(doc, ln)
                gr.Name = lab_y.get(i, nm)
                made += 1
            except Exception as ex:
                failed += 1
                err(u"فشل محور {}: {}".format(lab_y.get(i, nm), _s(ex)))
        tr.Commit()
    except Exception as ex:
        try:
            tr.RollBack()
        except Exception:
            pass
        err(u"فشل إنشاء المحاور: " + _s(ex))

    LOG.append(u"")
    ok(u"محاور اتعملت: {}   |   فشل: {}".format(made, failed))
    info(u"بعد كده سكريبتات النمذجة (14 → 20) هتشتغل على المحاور دي على طول.")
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
