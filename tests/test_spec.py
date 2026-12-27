# -*- coding: utf-8 -*-
"""ملف المواصفات: تحقق مشترك مع الفورم، تنفيذ، وملف نتيجة."""
import io
import json
import os
import sys
import tempfile

import harness as H
import model

from structra import spec as S, params, bridge
from structra.elements import spec_run
from Autodesk.Revit.DB import BuiltInCategory

#  ١) تحقق: مواصفة سليمة
good = {
    "version": 1,
    "project": {"name": "Tower A", "code": "ECP", "units": "m"},
    "elements": [
        {"id": "C1", "type": "column", "level": "Ground Floor",
         "grid": {"x": "2", "y": "B"},
         "geometry": {"b": 0.4, "h": 0.6, "height": 3.0},
         "fcu": 30, "cover_cm": 4,
         "bars": {"x": u"5 فاي 16", "y": u"4 فاي 16"},
         "ties": {"dia": 8, "spacing_cm": 15}, "hooks": False}
    ],
}
sp, errs = S.validate(good)
H.check(u"مواصفة سليمة: مفيش أخطاء", not errs, errs)
H.check(u"التسليح اتحول لصيغة قياسية",
        sp["elements"][0]["values"]["bars_x"] == "5T16" and
        sp["elements"][0]["values"]["bars_y"] == "4T16", sp["elements"][0]["values"])
H.check(u"الكانات اتحولت", sp["elements"][0]["values"]["tie_dia"] == 8)

#  ٢) نفس قواعد الفورم: نص غلط، حقل مطلوب، نوع غلط، id مكرر
bad = {"version": 1, "elements": [
    {"id": "C1", "type": "column", "bars": {"x": u"خمسة", "y": u"4 فاي 16"}},
    {"id": "C1", "type": "beam", "bars": {"bottom": u"5 فاي 16"}},
    {"id": "X9", "type": "duct", "bars": {}},
]}
sp2, errs2 = S.validate(bad)
H.check(u"نص تسليح غلط -> نفس رسالة الفورم",
        any(u"مش مفهوم" in e for e in errs2), errs2[:3])
H.check(u"id مكرر -> خطأ", any(u"مكرر" in e for e in errs2), errs2)
H.check(u"نوع مش معروف -> خطأ", any(u"type لازم" in e for e in errs2), errs2)
H.check(u"غطاء بره المدى -> خطأ",
        bool(S.validate({"version": 1, "elements": [
            {"id": "C1", "type": "column", "cover_cm": 50,
             "bars": {"x": u"5 فاي 16", "y": u"4 فاي 16"}}]})[1]))
H.check(u"نسخة غلط -> خطأ", bool(S.validate({"version": 9, "elements": []})[1]))

#  ٣) التنفيذ: عمود في الموديل بعلامة C1
from Autodesk.Revit.DB import SolidElement
doc = model.build()
col = SolidElement("C1", BuiltInCategory.OST_StructuralColumns,
                         [(0, 0), (400, 0), (400, 600), (0, 600)], 0, 3000, doc)
col._p("Mark", "C1")
doc.Add(col)
from Autodesk.Revit.DB import RebarBarType, FilteredElementCollector
_types = FilteredElementCollector(doc).OfClass(RebarBarType).ToElements()
for _bt in _types:
    _bt.BarNominalDiameter = 16.0 / 304.8
_bt8 = RebarBarType("T8", doc)
_bt8.BarNominalDiameter = 8.0 / 304.8
doc.Add(_bt8)
params.ensure(doc)
uid = H.UIDoc(doc, els=[col])
bridge.doc_uidoc = lambda: (doc, uid)

tmp = tempfile.mkdtemp()
path = os.path.join(tmp, "tower.json")
io.open(path, "w", encoding="utf-8").write(json.dumps(good, ensure_ascii=False))
txt = spec_run.run(doc, uid, {"spec_path": path})
H.check(u"التنفيذ اشتغل", u"اتبنى" in txt, txt[-300:])
H.check(u"العنصر اتبنى", u"اتبنى: 1" in txt, [l for l in txt.splitlines() if u"اتبنى" in l])
res_path = S.result_path(path)
H.check(u"ملف النتيجة اتكتب", os.path.exists(res_path), res_path)
res = json.loads(io.open(res_path, encoding="utf-8").read())
H.check(u"النتيجة فيها المبني", len(res["built"]) == 1 and res["built"][0]["id"] == "C1", res["built"])
H.check(u"النتيجة فيها الكميات", res["quantities"].get("vol", 0) > 0.6, res["quantities"])
H.check(u"النتيجة فيها BBS", isinstance(res["bbs"], list), res["bbs"][:1])

#  ٤) مواصفة غلط: مفيش تنفيذ + ملف نتيجة فيه الأخطاء
bad_path = os.path.join(tmp, "bad.json")
io.open(bad_path, "w", encoding="utf-8").write(json.dumps(bad, ensure_ascii=False))
txt2 = spec_run.run(doc, uid, {"spec_path": bad_path})
H.check(u"مواصفة غلط: مفيش تنفيذ", u"مفيش تنفيذ" in txt2, txt2[:200])
res2 = json.loads(io.open(S.result_path(bad_path), encoding="utf-8").read())
H.check(u"مواصفة غلط: الأخطاء في النتيجة", len(res2["errors"]) >= 2, res2["errors"][:2])

#  ٥) عنصر مش موجود في الموديل: اتخطى بسببه
one_missing = {"version": 1, "elements": [
    {"id": "ZZ", "type": "column", "bars": {"x": u"5 فاي 16", "y": u"4 فاي 16"}}]}
mp = os.path.join(tmp, "missing.json")
io.open(mp, "w", encoding="utf-8").write(json.dumps(one_missing, ensure_ascii=False))
txt3 = spec_run.run(doc, uid, {"spec_path": mp})
res3 = json.loads(io.open(S.result_path(mp), encoding="utf-8").read())
H.check(u"عنصر مش موجود: اتخطى بسبب", res3["skipped"] and u"ZZ" in res3["skipped"][0]["id"],
        res3["skipped"])

sys.exit(H.summary())
