# -*- coding: utf-8 -*-
"""التعديل الجماعي من إكسل: من الملف لحد الكتابة على الموديل (بند #6).

الاختبارات القديمة كانت بتختبر منطق الفرق بس. هنا الملف الحقيقي (CSV و xlsx)
بيدخل من نفس مسار الزر: قراءة الملف ← الفرق ← التأكيد ← الكتابة في transaction ←
الرجوع عند الفشل. مع محاكي ريفيت، ومفيش ريفيت حقيقي.
"""
import io
import os
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))


def _find_lib(start):
    d = start
    for _i in range(6):
        cand = os.path.join(d, "STRUCTRA.extension", "lib")
        if os.path.isdir(cand):
            return cand
        d = os.path.dirname(d)
    return os.path.join(os.path.dirname(start), "STRUCTRA.extension", "lib")


LIB = _find_lib(HERE)
sys.path.insert(0, LIB)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "mock"))

import model  # noqa: E402
from structra.elements import feat_excel_bulk  # noqa: E402
from structra.revit_compat import element_id_int  # noqa: E402
from Autodesk.Revit.DB import FilteredElementCollector  # noqa: E402

PARAM = u"STRUCTRA_Mark"


def _col(n):
    s = u""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def write_xlsx(path, rows):
    """أصغر xlsx صالح: شيت واحد بخلايا inlineStr (من غير أي مكتبة خارجية)."""
    def esc(t):
        return (u"%s" % (t,)).replace(u"&", u"&amp;").replace(u"<", u"&lt;").replace(u">", u"&gt;")

    sheet = [u'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
             u'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>']
    for r, row in enumerate(rows, 1):
        sheet.append(u'<row r="%d">' % r)
        for c, val in enumerate(row, 1):
            sheet.append(u'<c r="%s%d" t="inlineStr"><is><t>%s</t></is></c>' % (_col(c), r, esc(val)))
        sheet.append(u'</row>')
    sheet.append(u'</sheetData></worksheet>')
    content_types = (u'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                     u'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                     u'<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                     u'<Default Extension="xml" ContentType="application/xml"/>'
                     u'<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                     u'<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                     u'</Types>')
    rels = (u'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            u'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            u'<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            u'</Relationships>')
    wb = (u'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          u'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
          u'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
          u'<sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>')
    wbrels = (u'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              u'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
              u'<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
              u'</Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(u"[Content_Types].xml", content_types)
        z.writestr(u"_rels/.rels", rels)
        z.writestr(u"xl/workbook.xml", wb)
        z.writestr(u"xl/_rels/workbook.xml.rels", wbrels)
        z.writestr(u"xl/worksheets/sheet1.xml", u"".join(sheet))
    return path


class BulkEditEndToEnd(unittest.TestCase):

    def setUp(self):
        self.doc = model.build()
        els = list(FilteredElementCollector(self.doc).WhereElementIsNotElementType().ToElements())
        self.els = els
        self.ids = [u"%s" % (element_id_int(e.Id),) for e in els[:3]]
        self.tmp = tempfile.mkdtemp()
        feat_excel_bulk._confirm = lambda *a, **k: True

    def _bind(self, el, value=None):
        el._p(PARAM, value)

    def _value(self, el):
        p = el._params.get(PARAM)
        return None if p is None else p.AsString()

    # ---- ١) CSV حقيقي: الملف بيتقري بأرقام عناصره ----
    def test_csv_rows_match_model_elements(self):
        path = os.path.join(self.tmp, "edit.csv")
        io.open(path, "w", encoding="utf-8").write(
            u"\n".join([u"ElementId," + PARAM] + [u"%s,MK-%d" % (i, n + 1) for n, i in enumerate(self.ids)]) + u"\n")
        for e in self.els[:3]:
            self._bind(e)
        t = feat_excel_bulk.run(self.doc, None, {"path": path})
        self.assertIn(u"مش موجود في الموديل: 0", t)
        self.assertIn(u"| %s | %s |" % (self.ids[0], PARAM), t)

    # ---- ٢) xlsx حقيقي: نفس المسار ----
    def test_xlsx_rows_match_model_elements(self):
        path = write_xlsx(os.path.join(self.tmp, "edit.xlsx"),
                          [[u"ElementId", PARAM]] + [[i, u"XL-%d" % (n + 1)] for n, i in enumerate(self.ids)])
        for e in self.els[:3]:
            self._bind(e)
        t = feat_excel_bulk.run(self.doc, None, {"path": path})
        self.assertIn(u"مش موجود في الموديل: 0", t, t[:300])
        self.assertIn(u"| %s | %s |" % (self.ids[0], PARAM), t)

    # ---- ٣) الكتابة الفعلية: القيمة بتوصل للعنصر ----
    def test_write_lands_on_the_elements(self):
        path = write_xlsx(os.path.join(self.tmp, "w.xlsx"),
                          [[u"ElementId", PARAM]] + [[i, u"OK-%d" % (n + 1)] for n, i in enumerate(self.ids[:2])])
        for e in self.els[:2]:
            self._bind(e)
        t = feat_excel_bulk.run(self.doc, None, {"path": path})
        self.assertIn(u"اتكتب", t, t[-300:])
        self.assertEqual(self._value(self.els[0]), u"OK-1")
        self.assertEqual(self._value(self.els[1]), u"OK-2")

    # ---- ٤) مسار الإلغاء: المستخدم قال لأ ⇒ مفيش أي كتابة ----
    def test_cancel_writes_nothing(self):
        feat_excel_bulk._confirm = lambda *a, **k: False
        path = os.path.join(self.tmp, "c.csv")
        io.open(path, "w", encoding="utf-8").write(
            u"\n".join([u"ElementId," + PARAM, u"%s,CANCELLED" % (self.ids[0],)]) + u"\n")
        self._bind(self.els[0], u"OLD")
        t = feat_excel_bulk.run(self.doc, None, {"path": path})
        self.assertIn(u"اتلغى", t)
        self.assertEqual(self._value(self.els[0]), u"OLD", u"الإلغاء لازم مايغيّرش حاجة")

    # ---- ٥) مسار الرجوع: فشل في النص ⇒ كل اللي اتكتب قبله يرجع ----
    def test_rollback_restores_previous_writes(self):
        path = os.path.join(self.tmp, "r.csv")
        io.open(path, "w", encoding="utf-8").write(
            u"\n".join([u"ElementId," + PARAM] +
                       [u"%s,NEW-%d" % (i, n + 1) for n, i in enumerate(self.ids[:2])]) + u"\n")
        self._bind(self.els[0], u"OLD-1")     # الأول بيتكتب
        # التاني مالوش البارامتر ⇒ apply_one بيرمي ⇒ لازم يرجع الأول
        self.els[1]._params.pop(PARAM, None)
        t = feat_excel_bulk.run(self.doc, None, {"path": path})
        self.assertIn(u"فشل", t, t[-400:])
        self.assertIn(u"اترجّع", t)
        self.assertEqual(self._value(self.els[0]), u"OLD-1", u"لازم الأول يرجع لقيمته القديمة")

    # ---- ٦) ملف تالف/فاضي مايكسرش الزر ----
    def test_empty_file_is_reported(self):
        path = os.path.join(self.tmp, "e.csv")
        io.open(path, "w", encoding="utf-8").write(u"ElementId,%s\n" % (PARAM,))
        t = feat_excel_bulk.run(self.doc, None, {"path": path})
        self.assertIn(u"الملف فاضي", t)


if __name__ == "__main__":
    unittest.main(verbosity=1)
