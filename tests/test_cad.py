# -*- coding: utf-8 -*-
"""استيراد CAD: قراءة DXF، خريطة اللايرات، الاستخراج، والبناء على منسوب."""
import io
import os
import sys
import tempfile

import harness as H
import model

from structra import dxfread, cadmap, cadmodel

DXF = u"""0
SECTION
2
ENTITIES
0
LWPOLYLINE
8
S-COLS
10
0.0
20
0.0
10
400.0
20
0.0
10
400.0
20
400.0
10
0.0
20
400.0
0
LWPOLYLINE
8
S-COLS
10
6000.0
20
0.0
10
6400.0
20
0.0
10
6400.0
20
400.0
10
6000.0
20
400.0
0
LWPOLYLINE
8
S-COLS
10
3000.0
20
3000.0
10
3050.0
20
3000.0
10
3050.0
20
3050.0
10
3000.0
20
3050.0
0
LINE
8
S-WALL
10
0.0
20
1000.0
11
6000.0
21
1000.0
0
LINE
8
S-WALL
10
0.0
20
1200.0
11
6000.0
21
1200.0
0
LINE
8
S-WALL
10
0.0
20
5000.0
11
6000.0
21
5000.0
0
LINE
8
S-GRID
10
0.0
20
-2000.0
11
0.0
21
9000.0
0
LINE
8
S-GRID
10
0.0
20
-2000.0
11
0.0
21
9000.0
0
TEXT
8
S-LEVEL
10
0.0
20
0.0
1
+3.50
0
TEXT
8
S-LEVEL
10
0.0
20
0.0
1
سقف أول
0
ENDSEC
0
EOF
"""

tmp = tempfile.mkdtemp()
dxf_path = os.path.join(tmp, "plan.dxf")
io.open(dxf_path, "w", encoding="utf-8").write(DXF)

#  ١) قراءة الـDXF
layers, blocks, ents = dxfread.parse(dxfread.read_pairs(DXF))
H.check(u"DXF: قرا كل العناصر", len(ents) == 10, len(ents))
H.check(u"DXF: اللايرات موجودة",
        sorted(set(e["layer"] for e in ents)) == ["S-COLS", "S-GRID", "S-LEVEL", "S-WALL"],
        sorted(set(e["layer"] for e in ents)))

#  ٢) خريطة اللايرات: محفوظة > كلمات > غير معروف
mp = {"s-cols": "column"}
cats = cadmap.build(sorted(set(e["layer"] for e in ents)) + ["MYSTERY-42"], mp)
H.check(u"خريطة: المحفوظة بتغلب", cats["S-COLS"] == ("column", "saved", 1.0), cats["S-COLS"])
H.check(u"خريطة: الكلمات المفتاحية", cats["S-WALL"][0] == "wall", cats["S-WALL"])
H.check(u"خريطة: لاير مجهول بيتقال", cats["MYSTERY-42"][0] == "unknown", cats["MYSTERY-42"])

#  ٣) الاستخراج
res = cadmodel.extract(ents, cats)
H.check(u"أعمدة: اتنين مقروءين (التالت صغير)", len(res["columns"]) == 2,
        [(c["w"], c["h"]) for c in res["columns"]])
H.check(u"أعمدة: المقاس 400×400", res["columns"][0]["w"] == 400.0)
H.check(u"حوائط: حائط واحد بسماكة 200", len(res["walls"]) == 1 and
        abs(res["walls"][0]["thickness"] - 200.0) < 1.0, res["walls"])
H.check(u"محاور: المكرر اتشال", len(res["grids"]) == 1, len(res["grids"]))
H.check(u"مناسيب: +3.50 اتقرا", any(abs(l["z_m"] - 3.5) < 0.01 for l in res["levels"]),
        res["levels"])
H.check(u"اللي اتخطى مكتوب بسببه", any(u"صغير" in w or u"من غير خط" in w
                                       for _l, w in res["skipped"]), res["skipped"])

#  ٤) المحرك: بيبني على المنسوب الصح
from structra.elements import cad_import
doc = model.build_cad()
uid = H.UIDoc(doc, els=[])
txt = cad_import.run(doc, uid, {"dxf_path": dxf_path, "level_name": u"Ground Floor"})
H.check(u"CAD: أعمدة اتبنت", u"أعمدة 2" in txt, [l for l in txt.splitlines() if u"اتبنى" in l])
H.check(u"CAD: حائط اتبنى", u"حوائط 1" in txt)
H.check(u"CAD: العناصر اتعملت فعلاً",
        len([c for c in doc.Created if c[0] == "instance"]) == 2 and
        len([c for c in doc.Created if c[0] == "wall"]) == 1,
        [c[0] for c in doc.Created])
H.check(u"CAD: التقرير فيه اللايرات ومصدرها", u"S-COLS" in txt and u"default" in txt)
H.check(u"CAD: التقرير بيقول اللي اتخطى", u"اتخطى" in txt)

#  ٥) منسوب غلط: رسالة واضحة
txt2 = cad_import.run(doc, uid, {"dxf_path": dxf_path, "level_name": u"Level 99"})
H.check(u"CAD: منسوب مش موجود -> رسالة", u"مفيش منسوب" in txt2, txt2[-200:])

sys.exit(H.summary())
