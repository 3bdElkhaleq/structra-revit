# -*- coding: utf-8 -*-
"""اختبارات مسارات الأزرار الخمسة الجديدة (منطق + محاكي ريفيت)."""
import io
import os
import sys
import tempfile

# تقارير البوابة وسجل التجاوز يتكتبوا في مجلد مؤقت، مش في Documents بتاع الجهاز
os.environ.setdefault("STRUCTRA_REPORT_DIR", tempfile.mkdtemp(prefix="structra_rep_"))
os.environ.setdefault("STRUCTRA_LOG_DIR", tempfile.mkdtemp(prefix="structra_log_"))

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


LIB = _find_lib(HERE)

ROOT = os.path.dirname(HERE)
sys.path.insert(0, LIB)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "mock"))

import model  # noqa: E402

FAILS = []


def chk(name, cond, detail=u""):
    if cond:
        print(u"  [ok] %s" % (name,))
    else:
        print(u"  [FAIL] %s %s" % (name, detail))
        FAILS.append(name)


def _doc():
    return model.build()


def main():
    doc = _doc()
    from structra.elements import (feat_model_check, feat_concrete, feat_register,
                                   feat_extract, feat_excel_bulk)
    from structra import ai

    #  ١) قاعدة الـAI بعد التوسيع
    ok_https = ai.endpoint_rule("https://api.example.com/v1")[0]
    ok_lan = [ai.endpoint_rule(u)[0] for u in ("http://10.1.2.3/v1", "http://172.16.0.9:8000",
                                               "http://192.168.0.10:11434", "http://localhost:1234")]
    ok_public_http = ai.endpoint_rule("http://api.example.com/v1")[0]
    chk(u"AI: https مقبول", ok_https)
    chk(u"AI: الشبكة الداخلية على http مقبولة", all(ok_lan), ok_lan)
    chk(u"AI: عنوان عام على http مرفوض", not ok_public_http)

    #  ٢) فحص الموديل
    txt = feat_model_check.run(doc, None, {})
    chk(u"فحص الموديل: بيرجّع تقرير", u"فحص الموديل" in txt and len(txt) > 60, txt[:60])
    chk(u"فحص الموديل: بيعدّ العناصر", u"عناصر اتفَحصت" in txt)

    #  ٣) الخرسانة: الموديل التجريبي مفيهوش أحجام → لازم يقول كده، والحساب نفسه يتأكد على منطق نقي
    t_conc = feat_concrete.run(doc, None, {"truck_capacity": 6})
    chk(u"الخرسانة: بتقول إن الأحجام ناقصة", u"مفيش عناصر ليها حجم" in t_conc, t_conc[:80])
    from structra import concrete_trips
    sheet = concrete_trips.order_sheet([{"element": u"عمود C1", "volume_m3": 10.0}], 6.0, 5.0)
    chk(u"الخرسانة: الحساب الصحيح (10 م³ + 5% ÷ 6 = رحلتين)", sheet["trips"] == 2, sheet["trips"])

    #  ٤) سجل الرسومات
    t_reg = feat_register.run(doc, None, {"export": False})
    chk(u"السجل: بيطلع صفوف", u"سجل الرسومات" in t_reg)

    #  ٥) المستخلص: من غير كميات مايكتبش ملف، والمنطق النقي يطلع HTML بخصم وتوقيع
    tmp = tempfile.mkdtemp()
    t_ext = feat_extract.run(doc, None, {"discount_amount": 100, "folder": tmp})
    chk(u"المستخلص: بيقول إن مفيش عناصر محددة", u"اختار العناصر" in t_ext, t_ext[:80])
    chk(u"المستخلص: مفيش ملف بأرقام صفر", not os.listdir(tmp))
    from structra import extract
    totals = extract.compute_totals([{"description": u"خرسانة", "unit": u"م³", "qty": 10, "rate": 100}],
                                    [{"label": u"خصم إضافي", "amount": 50}])
    html = extract.render_html(None, totals, signatures=[{"role": u"المقاول", "name": u""}])
    chk(u"المستخلص: الصافي بعد الخصم = 950", abs(totals["net"] - 950.0) < 0.01, totals["net"])
    chk(u"المستخلص: HTML فيه خصم وخانة توقيع",
        u"خصم إضافي" in html and u"التوقيع" in html and u"- 50.00" in html)

    #  ٦) التعديل الجماعي: من غير ملف → بيقول ناقص
    t_bulk = feat_excel_bulk.run(doc, None, {})
    chk(u"تعديل إكسل: مسار ناقص بيتبلّغ", u"مفيش ملف محدد" in t_bulk)
    from structra import excel_bulk
    diff = excel_bulk.diff_preview(
        [{"id": "1", "Mark": "C1"}, {"id": "2", "Mark": "C2"}],
        [{"id": "1", "Mark": "C1"}, {"id": "2", "Mark": "C9"}, {"id": "9", "Mark": "X"}])
    chk(u"تعديل إكسل: معاينة الفرق بتفرّق التغيير والزيادة",
        len(diff["change"]) == 1 and len(diff["missing"]) == 1, (len(diff["change"]), len(diff["missing"])))
    calls = {"n": 0}
    def _apply(ch, revert=False):
        calls["n"] += 1
        return ch["key"] != "boom"
    res = excel_bulk.apply_changes([{"key": "a", "changes": {}}, {"key": "boom", "changes": {}}], _apply)
    chk(u"تعديل إكسل: فشل في النص بيرجّع اللي قبله", (not res["ok"]) and res["rolled_back"] == 1, res)

    #  ٧) التعديل الجماعي بملف حقيقي: أرقام العناصر في الملف لازم تتقري (CSV بييجي dict لكل صف)
    from structra.revit_compat import element_id_int as _eid
    from Autodesk.Revit.DB import FilteredElementCollector as _FEC
    _els = list(_FEC(doc).WhereElementIsNotElementType().ToElements())
    _ids = [_eid(el.Id) for el in _els[:2]]
    tmp2 = tempfile.mkdtemp()
    csv_path = os.path.join(tmp2, "edit.csv")
    _lines = [u"ElementId,STRUCTRA_Mark"] + [u"%s,MK-%d" % (i, n + 1) for n, i in enumerate(_ids)]
    io.open(csv_path, "w", encoding="utf-8").write(u"\n".join(_lines) + u"\n")
    feat_excel_bulk._confirm = lambda *a, **k: True
    t_csv = feat_excel_bulk.run(doc, None, {"path": csv_path})
    chk(u"تعديل إكسل: صفوف الملف بتتقري بأرقام عناصرها",
        u"مش موجود في الموديل: 0" in t_csv, t_csv[:200])
    chk(u"تعديل إكسل: معاينة الفرق فيها صف العنصر",
        (u"| %s | STRUCTRA_Mark |" % (_ids[0],)) in t_csv, t_csv[:300])
    chk(u"تعديل إكسل: فشل الكتابة بيقول السبب بالتفصيل",
        (u"اتكتب" in t_csv) or (u"مش موجود على العنصر" in t_csv), t_csv[-200:])

    print(u"")
    if FAILS:
        print(u"%d فحص فاشل" % (len(FAILS),))
        return 1
    print(u"كل فحوص الأزرار الجديدة ناجحة")
    return 0


if __name__ == "__main__":
    sys.exit(main())
