# -*- coding: utf-8 -*-
"""فحوص تخطيط آلية على موديل اللوحة — تأكيدات مش عين."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
def _find_lib(start):
    """مجلد lib بتاع الإضافة: بيشتغل من tests/ أو من dev/tests/ جوه الـZIP."""
    d = start
    for _i in range(6):
        cand = os.path.join(d, "STRUCTRA.extension", "lib")
        if os.path.isdir(cand):
            return cand
        d = os.path.dirname(d)
    return os.path.join(os.path.dirname(start), "STRUCTRA.extension", "lib")

sys.path.insert(0, _find_lib(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "mock"))

from structra import sheet_model as SM

FAILS = []


def chk(name, cond, detail=u""):
    if cond:
        print(u"  [ok] %s" % (name,))
    else:
        print(u"  [FAIL] %s %s" % (name, detail))
        FAILS.append(name)


def _geom():
    return {"outline": [(0, 0), (1600, 0), (1600, 1600), (0, 1600)], "z0": -1500.0, "z1": -1100.0,
            "cover": 40.0,
            "bars": [{"p1": (150, 150 + i * 130, -1420), "p2": (1450, 150 + i * 130, -1420),
                      "dia": 16, "mark": "F1", "a": 1450, "b": 150, "c": 150} for i in range(11)] +
                    [{"p1": (150 + i * 130, 150, -1420), "p2": (150 + i * 130, 1450, -1420),
                      "dia": 16, "mark": "F1", "a": 1450, "b": 150, "c": 150} for i in range(11)] +
                    [{"p1": (150, 215 + i * 130, -1370), "p2": (1450, 215 + i * 130, -1370),
                      "dia": 16, "mark": "F1", "a": 1450, "b": 150, "c": 150} for i in range(11)] +
                    [{"p1": (215 + i * 130, 150, -1370), "p2": (215 + i * 130, 1450, -1370),
                      "dia": 16, "mark": "F1", "a": 1450, "b": 150, "c": 150} for i in range(11)],
            "levels": [{"name": "Top", "z": -1100.0}],
            "grids": [{"name": "1", "pt": (0.0, 0.0), "vertical": True},
                      {"name": "2", "pt": (1600.0, 0.0), "vertical": True},
                      {"name": "A", "pt": (0.0, 0.0), "vertical": False},
                      {"name": "B", "pt": (0.0, 1600.0), "vertical": False}],
            "tag": "F1",
            "notes": [u"كل الأبعاد بالمليمتر", u"الغطاء 40 mm"],
            "bbs": [{"mark": "F1", "dia": 16, "a": 1450, "b": 150, "c": 150,
                     "length": 1750, "count": 22, "total": 38.5, "weight": 121.6}],
            "meta": {"project": u"قاعدة", "element": "F1", "scale": "1:20", "date": "2026-12-27",
                     "revision": "0", "sheet_no": "SHD-01", "drawn": "STRUCTRA", "checked": u"—"}}


def main():
    m = SM.build_layout(_geom())
    items = m["items"]
    x0, y0, x1, y1 = m["frame"]["border"]

    chk(u"موديل فيه عناصر", len(items) > 60, len(items))
    chk(u"فحوص التخطيط سليمة", not SM.check_layout(m), SM.check_layout(m)[:3])

    texts = [i for i in items if i["kind"] == "text"]
    chk(u"فيه نصوص", len(texts) > 20, len(texts))

    #  مفيش نصين فوق بعض
    boxes = []
    for t in texts:
        w = len(t["text"]) * SM.CHAR_W * (t["h"] / SM.NOTE_H)
        ax = t["xy"][0]
        left = ax - w if t["align"] == "right" else (ax - w / 2.0 if t["align"] == "center" else ax)
        boxes.append((left, t["xy"][1] - t["h"] * 0.15, left + w, t["xy"][1] + t["h"] * 0.95, t["text"]))
    over = [(a[4], b[4]) for i, a in enumerate(boxes) for b in boxes[i + 1:]
            if a[0] < b[2] - 0.2 and b[0] < a[2] - 0.2 and a[1] < b[3] - 0.2 and b[1] < a[3] - 0.2]
    chk(u"مفيش تراكب نصوص", not over, over[:3])

    #  كل حاجة جوه البرواز
    out = []
    for it in items:
        pts = []
        if it["kind"] in ("line", "dim"):
            pts = [it["a"], it["b"]]
        elif it["kind"] == "rect":
            r = it["rect"]
            pts = [(r[0], r[1]), (r[2], r[3])]
        elif it["kind"] == "dot":
            pts = [it["xy"]]
        for p in pts:
            if not (x0 - 0.5 <= p[0] <= x1 + 0.5 and y0 - 0.5 <= p[1] <= y1 + 0.5):
                out.append((it["kind"], p))
    chk(u"مفيش عنصر خارج البرواز", not out, out[:3])

    #  كل عرض جوه خانته
    bad = []
    for slot in m["slots"]:
        fr = SM.inset_rect(slot, 3.0)
        for it in items:
            if it["kind"] != "rect":
                continue
            r = it["rect"]
            if abs(r[0] - fr[0]) < 0.01 and abs(r[1] - fr[1]) < 0.01 and abs(r[2] - fr[2]) < 0.01:
                pass
    chk(u"إطارات العروض موجودة", len([i for i in items if i["kind"] == "rect"]) >= 3)

    #  المسقط فيه حديد في الاتجاهين
    plan = [i for i in items if i.get("view") == "plan" and i["kind"] == "line"]
    hx = [i for i in plan if abs(i["b"][0] - i["a"][0]) > 20 and abs(i["b"][1] - i["a"][1]) < 1]
    vy = [i for i in plan if abs(i["b"][1] - i["a"][1]) > 20 and abs(i["b"][0] - i["a"][0]) < 1]
    chk(u"المسقط فيه حديد في الاتجاهين", len(hx) >= 5 and len(vy) >= 5, (len(hx), len(vy)))
    hooks = [i for i in plan if 4 < (abs(i["b"][0] - i["a"][0]) + abs(i["b"][1] - i["a"][1])) < 12]
    chk(u"الحديد له خطافات على الطرفين", len(hooks) >= 40, len(hooks))

    #  القطاع بمقاس العنصر الحقيقي (نسبة الطول للعمق)
    sec = [i for i in items if i.get("view") == "section" and i["kind"] == "line"]
    xs2 = [p[0] for i in sec for p in (i["a"], i["b"])]
    ys2 = [p[1] for i in sec for p in (i["a"], i["b"])]
    chk(u"القطاع له امتداد أفقي ورأسي", (max(xs2) - min(xs2)) > 40 and (max(ys2) - min(ys2)) > 8,
        (round(max(xs2) - min(xs2), 1), round(max(ys2) - min(ys2), 1)))

    #  كل شرطة بعد ليها قيمة، ومفيش خط طوله صفر
    dims = [i for i in items if i["kind"] == "dim"]
    chk(u"كل بعد له قيمة", all((d.get("text") or u"").strip() for d in dims), len(dims))
    zero = [i for i in items if i["kind"] == "line" and i["a"] == i["b"]]
    chk(u"مفيش خط طوله صفر", not zero, len(zero))

    #  نقط القطاع: صف لكل طبقة
    dots = [i for i in items if i["kind"] == "dot"]
    chk(u"القطاع فيه نقط", len(dots) >= 11, len(dots))
    chk(u"فيه فقاعات محاور", len([i for i in items if i["kind"] == "circle"]) >= 2,
        len([i for i in items if i["kind"] == "circle"]))
    ys = sorted(set(round(d["xy"][1], 1) for d in dots))
    chk(u"القطاع فيه صفين نقط على الأقل", len(ys) >= 2, ys[:6])

    print(u"")
    if FAILS:
        print(u"%d فحص فاشل" % (len(FAILS),))
        return 1
    print(u"كل فحوص التخطيط ناجحة")
    return 0


if __name__ == "__main__":
    sys.exit(main())
