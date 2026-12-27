# -*- coding: utf-8 -*-
"""اختبارات توافق ريفيت 2023 → 2026 (v2.4.0): بايثون بحت، بدون Revit.

- params.py لازم يتحمّل من غير أي اسم مش موجود في API 2023 (ParameterType).
- element_id_int لازم يشتغل مع ElementId 2023 (IntegerValue) و2024+ (Value)، و2026 (Value بس).
- make_element_id لازم يرجّع ElementId سليم في الحالتين.
- فحص الـimports ضد واجهة 2023 لازم يطلع 0 مشاكل.
- المنطق اللي بيقرا الـids (فحص الموديل، التعديل الجماعي) لازم يشتغل مع الأنواع الجديدة.
- قاعدة الـhttp للشبكة الداخلية لازم ترفض أسماء زي 10.evil.com.
"""
import io
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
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
MOCK = os.path.join(HERE, "mock")
APICHECK = os.path.join(ROOT, "apicheck")
sys.path.insert(0, LIB)
sys.path.insert(0, MOCK)

from structra.revit_compat import element_id_int, make_element_id  # noqa: E402


class _Id2023(object):
    """ElementId زي ريفيت 2023: IntegerValue بس، مفيش Value."""

    def __init__(self, n):
        self.IntegerValue = n


class _Id2024(object):
    """ElementId زي ريفيت 2024/2025: Value وIntegerValue (الأخيرة deprecated)."""

    def __init__(self, n):
        self.Value = n
        self.IntegerValue = n


class _Id2026(object):
    """ElementId زي ريفيت 2026: Value بس (IntegerValue اتشالت أو هتتشال)."""

    def __init__(self, n):
        self.Value = n


class ElementIdCompat(unittest.TestCase):
    def test_2023_style_uses_integer_value(self):
        self.assertEqual(element_id_int(_Id2023(12345)), 12345)

    def test_2024_style_uses_value(self):
        self.assertEqual(element_id_int(_Id2024(777)), 777)

    def test_2026_style_value_only(self):
        self.assertEqual(element_id_int(_Id2026(4242)), 4242)

    def test_none_returns_none(self):
        self.assertIsNone(element_id_int(None))

    def test_returns_int_type(self):
        self.assertIsInstance(element_id_int(_Id2023(5)), int)

    def test_make_element_id_round_trip(self):
        for n in (1, 99999, 2147483650):  # آخر رقم أكبر من Int32 عشان 2026
            eid = make_element_id(n)
            self.assertEqual(element_id_int(eid), n)


class ParamsImportOn2023(unittest.TestCase):
    def test_params_source_has_no_parameter_type_import(self):
        # ParameterType مش موجود في API 2023، ومش مستخدم في الملف أصلاً
        with io.open(os.path.join(LIB, "structra", "params.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertNotIn("ParameterType", src)

    def test_params_imports_when_legacy_enums_are_missing(self):
        # نشغّل في عملية منفصلة: نشيل الأسماء القديمة من موك الـDB ونستورد params
        code = (
            "import sys\n"
            "sys.path.insert(0, %r)\n"
            "sys.path.insert(0, %r)\n"
            "import Autodesk.Revit.DB as db\n"
            "for n in ('ParameterType', 'UnitType', 'DisplayUnitType'):\n"
            "    if hasattr(db, n):\n"
            "        delattr(db, n)\n"
            "import structra.params\n"
            "print('OK')\n"
        ) % (MOCK, LIB)
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        self.assertIn("OK", r.stdout)


class ImportNamesAgainst2023(unittest.TestCase):
    def test_every_autodesk_import_exists_in_2023(self):
        sys.path.insert(0, APICHECK)
        try:
            import check_imports
        finally:
            sys.path.pop(0)
        names = check_imports.surface_names()
        checked, problems = check_imports.check(LIB, names)
        self.assertGreater(checked, 20)
        self.assertEqual(problems, [], problems[:5])


class ModelCheckIds(unittest.TestCase):
    """feat_model_check._row كان بيعمل int(ElementId) وده بيوقع على ريفيت الحقيقي."""

    class _Cat(object):
        Name = u"Walls"

    class _Level(object):
        Name = u"Level 1"

    class _Doc(object):
        def __init__(self, level):
            self._level = level

        def GetElement(self, _eid):
            return self._level

    class _El(object):
        def __init__(self, id_obj, level_id):
            self.Id = id_obj
            self.LevelId = level_id
            self.Category = ModelCheckIds._Cat()

        def LookupParameter(self, _name):
            return None

    def _row(self, id_cls, lv_cls):
        from structra.elements import feat_model_check
        doc = self._Doc(self._Level())
        return feat_model_check._row(doc, self._El(id_cls(301), lv_cls(7)))

    def test_2023_ids_are_read(self):
        row = self._row(_Id2023, _Id2023)
        self.assertEqual(row["id"], 301)
        self.assertEqual(row["level"], u"Level 1")

    def test_2026_ids_are_read(self):
        row = self._row(_Id2026, _Id2026)
        self.assertEqual(row["id"], 301)
        self.assertEqual(row["level"], u"Level 1")

    def test_no_level_stays_empty(self):
        from structra.elements import feat_model_check
        doc = self._Doc(self._Level())
        row = feat_model_check._row(doc, self._El(_Id2026(5), _Id2026(-1)))
        self.assertEqual(row["level"], u"")


class ExcelBulkKeys(unittest.TestCase):
    """feat_excel_bulk._current كان بيفشل مع ElementId وبيرجّع قاموس فاضي."""

    class _El(object):
        def __init__(self, id_obj):
            self.Id = id_obj

        def LookupParameter(self, _name):
            return None

    def test_keys_come_from_element_id(self):
        from structra.elements import feat_excel_bulk
        els = [self._El(_Id2023(10)), self._El(_Id2026(20))]
        cur, skipped = feat_excel_bulk._current(None, els)
        self.assertEqual(sorted(cur.keys()), [u"10", u"20"])
        self.assertEqual(skipped, [], u"عناصر رقمها مقروء مالهاش تتسجل كمتخطّية")

    def test_unreadable_id_is_reported_not_swallowed(self):
        """v2.4.1: العنصر اللي رقمه مش مقروء بيتسجل في التقرير بدل ما يتخطى في صمت."""
        from structra.elements import feat_excel_bulk

        class _Bad(object):
            Id = object()          #  لا Value ولا IntegerValue ولا int()
            Name = u"عنصر"

            def LookupParameter(self, _name):
                return None

        cur, skipped = feat_excel_bulk._current(None, [_Bad()])
        self.assertEqual(cur, {})
        self.assertEqual(len(skipped), 1)


class EndpointRuleSpoof(unittest.TestCase):
    """أسماء عامة شكلها IP ما تتقبلش على http."""

    def setUp(self):
        from structra import ai
        self.rule = ai.endpoint_rule

    def test_public_names_that_look_private_are_refused(self):
        for ep in (u"http://10.evil.com", u"http://192.168.evil.com/x", u"http://172.16.attacker.net",
                   u"http://8.8.8.8", u"http://172.32.0.1", u"http://1.2.3.4:8080"):
            allowed, why = self.rule(ep)
            self.assertFalse(allowed, "%s -> %s" % (ep, why))

    def test_real_private_addresses_are_allowed_on_http(self):
        for ep in (u"http://192.168.1.5:8080", u"http://10.0.0.7/v1", u"http://172.20.1.1",
                   u"http://127.0.0.1:11434", u"http://localhost:8000", u"http://[::1]:9000"):
            allowed, why = self.rule(ep)
            self.assertTrue(allowed, "%s -> %s" % (ep, why))

    def test_https_public_is_allowed(self):
        self.assertTrue(self.rule(u"https://api.example.com/v1")[0])

    def test_ipv4_mapped_loopback_is_allowed_on_http(self):
        for ep in (u"http://[::ffff:127.0.0.1]:11434", u"http://[::FFFF:127.0.0.1]:11434",
                   u"http://[::ffff:7f00:1]:11434", u"http://[::ffff:127.0.0.2]/v1"):
            allowed, why = self.rule(ep)
            self.assertTrue(allowed, "%s -> %s" % (ep, why))

    def test_ipv4_mapped_lan_follows_the_ipv4_lan_rule(self):
        for ep in (u"http://[::ffff:10.1.2.3]:8000", u"http://[::ffff:192.168.1.5]/v1",
                   u"http://[::ffff:172.20.0.3]/v1"):
            allowed, why = self.rule(ep)
            self.assertTrue(allowed, "%s -> %s" % (ep, why))

    def test_ipv4_mapped_public_and_metadata_are_refused_on_http(self):
        for ep in (u"http://[::ffff:8.8.8.8]/v1", u"http://[::ffff:169.254.169.254]/x",
                   u"http://[::ffff:a9fe:a9fe]/x", u"http://[::ffff:172.32.0.1]/x"):
            allowed, why = self.rule(ep)
            self.assertFalse(allowed, "%s -> %s" % (ep, why))

    def test_ipv4_mapped_unspecified_matches_plain_ipv4_result(self):
        plain = self.rule(u"http://0.0.0.0:8000")[0]
        self.assertEqual(self.rule(u"http://[::ffff:0.0.0.0]:8000")[0], plain)

    def test_userinfo_and_suffix_tricks_are_refused_on_http(self):
        for ep in (u"http://127.0.0.1@evil.com", u"http://127.0.0.1:11434@evil.com",
                   u"http://127.0.0.1.evil.com:11434", u"http://localhost.evil.com:11434",
                   u"http://10.evil.com:8000"):
            allowed, why = self.rule(ep)
            self.assertFalse(allowed, "%s -> %s" % (ep, why))

    def test_scoped_and_link_local_ipv6_are_refused_on_http(self):
        for ep in (u"http://[fe80::1%25eth0]:8000", u"http://[fe80::1]/v1",
                   u"http://[fe80::1%eth0]:8000"):
            allowed, why = self.rule(ep)
            self.assertFalse(allowed, "%s -> %s" % (ep, why))

    def test_ipv6_loopback_still_allowed_and_other_ipv6_refused(self):
        self.assertTrue(self.rule(u"http://[::1]:9000")[0])
        for ep in (u"http://[::2]/x", u"http://[::]/x", u"http://[2001:db8::1]/x"):
            allowed, why = self.rule(ep)
            self.assertFalse(allowed, "%s -> %s" % (ep, why))


if __name__ == "__main__":
    unittest.main(verbosity=1)
