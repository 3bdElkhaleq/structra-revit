# -*- coding: utf-8 -*-
"""رقم الإصدار لازم يبقى واحد في الكود والمثبّت والـREADME والـCHANGELOG (بند #3).

لو رقم اتغيّر في مكان واحد بس، المستخدم هيشوف رقم في اللوج ورقم تاني في الملاحظات.
"""
import io
import os
import re
import sys
import unittest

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
ROOT = os.path.dirname(os.path.dirname(LIB))   # جذر الشجرة (فوق STRUCTRA.extension)
sys.path.insert(0, LIB)

from structra import __version__  # noqa: E402


def _read(rel):
    """None لو الملف مش في التوزيعة دي (الـREADME/CHANGELOG بيبقوا في الشجرة بس)."""
    p = os.path.join(ROOT, rel)
    if not os.path.exists(p):
        return None
    return io.open(p, encoding="utf-8").read()


class VersionConsistency(unittest.TestCase):

    def test_code_and_installer_agree(self):
        src = _read("install_STRUCTRA.py")
        m = re.search(r'^VERSION\s*=\s*"([^"]+)"', src, re.M)
        self.assertIsNotNone(m, u"المثبّت مفيهوش VERSION")
        self.assertEqual(m.group(1), __version__)

    def test_installer_prints_the_version(self):
        src = _read("install_STRUCTRA.py")
        self.assertIn(u"STRUCTRA %s", src, u"المثبّت مش بيطبع رقم الإصدار")
        self.assertIn(u"VERSION", src)

    def test_readme_top_section_is_current(self):
        txt = _read("README.md")
        if txt is None:
            self.skipTest(u"README.md مش في التوزيعة دي")
        m = re.search(r"^##\s.*?(\d+\.\d+\.\d+)", txt, re.M)
        self.assertIsNotNone(m, u"الـREADME مفيهوش قسم إصدار")
        self.assertEqual(m.group(1), __version__)

    def test_changelog_top_section_is_current(self):
        txt = _read("CHANGELOG.md")
        if txt is None:
            self.skipTest(u"CHANGELOG.md مش في التوزيعة دي")
        m = re.search(r"^##\s*(\d+\.\d+\.\d+)", txt, re.M)
        self.assertIsNotNone(m, u"الـCHANGELOG مفيهوش إصدار")
        self.assertEqual(m.group(1), __version__)

    def test_zip_root_folder_matches_the_version(self):
        src = None
        for rel in ("tests/build_zip.py", "dev/tests/build_zip.py"):
            p = os.path.join(ROOT, rel)
            if os.path.exists(p):
                src = io.open(p, encoding="utf-8").read()
                break
        if src is None:
            self.skipTest(u"build_zip.py مش موجود في التوزيعة دي")
        self.assertIn(u'"structra-revit-v" + _version()', src,
                      u"اسم مجلد الجذر لازم يتولّد من رقم الإصدار، مش ثابت")

    def test_no_stale_2023_2026_support_claim(self):
        """ممنوع ادعاء إن 2024+ متجرّب (البند: ممنوع نقول نسخة ريفيت شغالة من غير تجربة)."""
        for rel in ("README.md", "CHANGELOG.md", "00_ADDIN_README.md", "RELEASE_NOTES_v%s.md" % __version__):
            p = os.path.join(ROOT, rel)
            if not os.path.exists(p):
                continue
            txt = io.open(p, encoding="utf-8").read()
            for line in txt.splitlines():
                if u"لحد 2026" in line and u"مش متجرّب" not in line and u"مش متحقق" not in line:
                    self.fail(u"%s فيه ادعاء دعم 2026 من غير تحفّظ: %s" % (rel, line[:100]))


if __name__ == "__main__":
    unittest.main(verbosity=1)
