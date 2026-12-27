# -*- coding: utf-8 -*-
"""بوابة قبل الإصدار: كتالوج القواعد، التقييم بداتا وهمية، التوقف والتجاوز المسجّل، والتقارير.

منطق بايثون بحت + ربط التصدير بمحاكي ريفيت (مفيش ريفيت حقيقي هنا).
"""
import copy
import csv
import datetime
import io
import json
import os
import re
import shutil
import sys
import tempfile
import tokenize
import unittest
from unittest import mock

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
sys.path.insert(0, LIB)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "mock"))

import model  # noqa: E402,F401  (بيركّب محاكي ريفيت)
from structra import gate, model_check  # noqa: E402
from structra.elements import feat_model_check, feat_register  # noqa: E402

CAT = gate.load_catalogue()
BY_ID = dict((r["id"], r) for r in CAT["rules"])
FLAG = u"مش متأكد"


def good_el(i, mark, level=u"L1", volume=2.5, structra_level=u"L1"):
    return {"id": i, "category": u"Walls", "mark": mark, "level": level, "volume_m3": volume,
            "params": {"STRUCTRA_Mark": mark, "STRUCTRA_Level": structra_level}}


def clean_report():
    return gate.evaluate(elements=[good_el(1, u"B1"), good_el(2, u"B2")],
                         views=[{"id": 9, "name": u"Plan 1", "on_sheet": True}],
                         revit_warnings=[], ld_unverified=[])


class CatalogueTests(unittest.TestCase):
    def test_catalogue_is_valid(self):
        self.assertEqual(gate.validate_catalogue(CAT), [])

    def test_ids_unique_and_formatted(self):
        ids = [r["id"] for r in CAT["rules"]]
        self.assertEqual(len(ids), len(set(ids)))
        for rid in ids:
            self.assertRegex(rid, r"^STR-\d{3}$")

    def test_unverified_code_numbers_are_flagged(self):
        for r in CAT["rules"]:
            if r["source_type"] == "code" and r["status"] != "verified":
                self.assertEqual(r["clause"], FLAG, r["id"])
                self.assertEqual(r["status_label"], FLAG, r["id"])

    def test_internal_rules_have_no_code_clause(self):
        for r in CAT["rules"]:
            if r["source_type"] == "internal":
                self.assertEqual(r["clause"], u"", r["id"])

    def test_every_rule_the_tool_uses_is_in_catalogue(self):
        used = ["STR-%03d" % n for n in range(1, 10)]
        for rid in used:
            self.assertIn(rid, BY_ID)
        for rid in model_check.PARAM_RULES.values():
            self.assertIn(rid, BY_ID)

    def test_model_check_severity_matches_catalogue(self):
        bad = [good_el(1, u"", level=u"", volume=0.0, structra_level=u""),
               good_el(2, u"B1"), good_el(3, u"B1")]
        issues = model_check.check_elements(bad)
        self.assertTrue(issues)
        for i in issues:
            self.assertIn(i["rule"], BY_ID)
            self.assertEqual(BY_ID[i["rule"]]["severity"], i["severity"], i["rule"])

    def test_bad_catalogue_is_caught(self):
        bad = copy.deepcopy(CAT)
        bad["rules"][0]["id"] = bad["rules"][1]["id"]           # رقم مكرر
        bad["rules"][-1]["clause"] = u"2.3.1"                   # بند مش متحقق من غير علامة
        bad["rules"][-1]["status_label"] = u"متحقق"              # حالة وعلامة مش متطابقين
        problems = gate.validate_catalogue(bad)
        self.assertTrue(any(u"رقم مكرر" in p for p in problems), problems)
        self.assertTrue(any(u"مش متأكد" in p for p in problems), problems)
        self.assertTrue(any(u"متطابقين" in p for p in problems), problems)


class EvaluateTests(unittest.TestCase):
    def test_clean_model_passes_and_is_not_blocked(self):
        rep = clean_report()
        self.assertEqual(rep["failing_error_rules"], [])
        self.assertEqual(rep["errors"], 0)
        self.assertFalse(gate.decide(rep)["blocked"])
        self.assertEqual(rep["checked_elements"], 2)

    def test_no_level_blocks(self):
        rep = gate.evaluate(elements=[good_el(1, u"B1", level=u"")])
        self.assertIn("STR-001", rep["failing_error_rules"])
        self.assertTrue(gate.decide(rep)["blocked"])

    def test_zero_volume_blocks(self):
        rep = gate.evaluate(elements=[good_el(1, u"B1", volume=0.0)])
        self.assertIn("STR-002", rep["failing_error_rules"])

    def test_duplicate_mark_blocks_once_per_group(self):
        rep = gate.evaluate(elements=[good_el(1, u"B1"), good_el(2, u"B1")])
        rule = [r for r in rep["rules"] if r["id"] == "STR-004"][0]
        self.assertEqual(rule["count"], 1)
        self.assertIn("STR-004", rep["failing_error_rules"])

    def test_missing_mark_only_warns(self):
        rep = gate.evaluate(elements=[good_el(1, u"")])
        self.assertEqual(rep["failing_error_rules"], [])
        self.assertGreaterEqual(rep["warnings"], 1)
        self.assertFalse(gate.decide(rep)["blocked"])

    def test_empty_structra_level_only_warns(self):
        rep = gate.evaluate(elements=[good_el(1, u"B1", structra_level=u"")])
        rule = [r for r in rep["rules"] if r["id"] == "STR-006"][0]
        self.assertEqual(rule["count"], 1)
        self.assertEqual(rep["failing_error_rules"], [])

    def test_view_not_on_sheet_warns(self):
        rep = gate.evaluate(elements=[], views=[{"id": 3, "name": u"Section A", "on_sheet": False}])
        rule = [r for r in rep["rules"] if r["id"] == "STR-007"][0]
        self.assertEqual(rule["count"], 1)
        self.assertEqual(rep["failing_error_rules"], [])

    def test_revit_warning_is_listed_not_blocking(self):
        rep = gate.evaluate(elements=[], revit_warnings=[{"text": u"عنصرين متداخلين", "element_id": 5}])
        rule = [r for r in rep["rules"] if r["id"] == "STR-008"][0]
        self.assertEqual(rule["count"], 1)
        self.assertEqual(rep["failing_error_rules"], [])

    def test_unverified_ld_constants_show_as_info(self):
        rep = gate.evaluate(elements=[], ld_unverified=[u"Fbu", u"beta"])
        self.assertEqual(rep["infos"], 2)
        self.assertEqual(rep["failing_error_rules"], [])
        rule = [r for r in rep["rules"] if r["id"] == "STR-009"][0]
        self.assertEqual(rule["status_label"], FLAG)

    def test_unchecked_rules_are_not_counted_as_passed(self):
        rep = gate.evaluate(elements=None)
        rule = [r for r in rep["rules"] if r["id"] == "STR-001"][0]
        self.assertFalse(rule["checked"])
        self.assertEqual(gate.result_label(rule), u"ما اتفحصش")

    def test_unknown_rule_from_model_check_raises(self):
        fake = [{"severity": "error", "rule": "STR-999", "id": 1, "text": u"x"}]
        with mock.patch.object(model_check, "check_elements", return_value=fake):
            with self.assertRaises(ValueError):
                gate.evaluate(elements=[good_el(1, u"B1")])


class DecideTests(unittest.TestCase):
    def failing_rep(self):
        return gate.evaluate(elements=[good_el(1, u"B1", level=u"")])

    def test_blocked_without_override_and_message_names_override(self):
        d = gate.decide(self.failing_rep(), override=False)
        self.assertTrue(d["blocked"])
        self.assertFalse(d["override_used"])
        self.assertIn(u"تجاوز وتصدير على مسؤوليتي", d["message_ar"])

    def test_override_lets_export_through_and_is_flagged(self):
        d = gate.decide(self.failing_rep(), override=True)
        self.assertFalse(d["blocked"])
        self.assertTrue(d["override_used"])
        self.assertIn(u"اتسجل", d["message_ar"])

    def test_override_with_no_errors_is_not_recorded(self):
        d = gate.decide(clean_report(), override=True)
        self.assertFalse(d["blocked"])
        self.assertFalse(d["override_used"])
        self.assertEqual(d["message_ar"], u"")


class OverrideLogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_each_override_appends_one_json_line(self):
        path = os.path.join(self.tmp, "logs", "gate_overrides.jsonl")
        rep = gate.evaluate(elements=[good_el(1, u"B1", level=u"")])
        when = datetime.datetime(2026, 12, 27, 10, 0, 0)
        gate.log_override(path, u"سجل الرسومات", rep, now=when)
        gate.log_override(path, u"مستخلص مطبوع", rep, now=when)
        with io.open(path, "r", encoding="utf-8") as f:
            lines = [l for l in f.read().split(u"\n") if l]
        self.assertEqual(len(lines), 2)
        rec = json.loads(lines[0])
        self.assertEqual(rec["event"], "override")
        self.assertEqual(rec["failing_error_rules"], ["STR-001"])
        self.assertEqual(rec["ts"], "2026-12-27T10:00:00Z")
        self.assertEqual(rec["context"], u"سجل الرسومات")
        self.assertEqual(set(rec), {"ts", "event", "context", "failing_error_rules",
                                    "errors", "warnings", "checked_elements"})


class CsvHtmlTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_csv_lists_every_rule_with_result(self):
        rep = gate.evaluate(elements=[good_el(1, u"B1", level=u"")], views=[], ld_unverified=[u"Fbu"])
        path = os.path.join(self.tmp, "r.csv")
        gate.write_csv(rep, path)
        with io.open(path, "r", encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f))
        self.assertEqual(rows[0], gate.CSV_HEADER)
        self.assertEqual(len(rows) - 1, len(CAT["rules"]))
        by_first = dict((r[0], r) for r in rows[1:])
        self.assertEqual(by_first["STR-001"][6], u"فشل")
        self.assertEqual(by_first["STR-009"][4], FLAG)

    def test_csv_cells_never_start_as_formula(self):
        self.assertEqual(gate._safe_cell(u"=HYPERLINK(1)"), u"'=HYPERLINK(1)")
        self.assertEqual(gate._safe_cell(u"عادي"), u"عادي")

    def test_html_escapes_text_and_is_rtl(self):
        rep = gate.evaluate(elements=[], views=[{"id": 1, "name": u"<script>x</script>", "on_sheet": False}])
        page = gate.render_html(rep)
        self.assertNotIn(u"<script>x", page)
        self.assertIn(u"&lt;script&gt;", page)
        self.assertIn(u'dir="rtl"', page)


class ExportGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.env = {"STRUCTRA_LOG_DIR": os.path.join(self.tmp, "logs"),
                    "STRUCTRA_REPORT_DIR": os.path.join(self.tmp, "reports")}
        self.patches = [mock.patch.dict(os.environ, self.env),
                        mock.patch.object(feat_model_check, "_collect", return_value=[])]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def override_log(self):
        return os.path.join(self.env["STRUCTRA_LOG_DIR"], feat_model_check.OVERRIDE_LOG_NAME)

    def test_failing_model_blocks_without_override(self):
        rep = gate.evaluate(elements=[good_el(1, u"B1", level=u"")])
        with mock.patch.object(feat_model_check, "_gate_report", return_value=rep):
            r = feat_model_check.export_gate(None, u"سجل الرسومات", False)
        self.assertTrue(r["blocked"])
        self.assertIn(u"تجاوز وتصدير على مسؤوليتي", r["message"])
        self.assertFalse(os.path.exists(self.override_log()))
        self.assertTrue(os.path.exists(r["csv"]))

    def test_override_exports_and_is_logged(self):
        rep = gate.evaluate(elements=[good_el(1, u"B1", level=u"")])
        with mock.patch.object(feat_model_check, "_gate_report", return_value=rep):
            r = feat_model_check.export_gate(None, u"مستخلص مطبوع", True)
        self.assertFalse(r["blocked"])
        self.assertTrue(r["override_used"])
        with io.open(self.override_log(), "r", encoding="utf-8") as f:
            self.assertEqual(len([l for l in f if l.strip()]), 1)

    def test_clean_model_is_not_blocked_and_not_logged(self):
        with mock.patch.object(feat_model_check, "_gate_report", return_value=clean_report()):
            r = feat_model_check.export_gate(None, u"سجل الرسومات", True)
        self.assertFalse(r["blocked"])
        self.assertFalse(r["override_used"])
        self.assertFalse(os.path.exists(self.override_log()))

    def test_gate_crash_fails_closed_even_with_override(self):
        with mock.patch.object(feat_model_check, "_gate_report", side_effect=RuntimeError("boom secret")):
            r = feat_model_check.export_gate(None, u"سجل الرسومات", True)
        self.assertTrue(r["blocked"])
        self.assertNotIn(u"boom", r["message"])
        self.assertNotIn(u"secret", r["message"])

    def test_override_log_failure_blocks_export(self):
        rep = gate.evaluate(elements=[good_el(1, u"B1", level=u"")])
        with mock.patch.object(feat_model_check, "_gate_report", return_value=rep), \
                mock.patch.object(gate, "log_override", side_effect=OSError("disk")):
            r = feat_model_check.export_gate(None, u"سجل الرسومات", True)
        self.assertTrue(r["blocked"])


class RegisterWiringTests(unittest.TestCase):
    def test_register_export_stops_before_writing(self):
        tmp = tempfile.mkdtemp()
        try:
            folder = os.path.join(tmp, "out")
            os.makedirs(folder)
            fake_sheets = [{"number": u"S-01", "name": u"Plan", "revision": u"", "scale": u"",
                            "_el": object()}]
            blocked = {"blocked": True, "override_used": False,
                       "message": u"التصدير اتوقف (اختبار)", "summary": [u"- STR-001: فشل"],
                       "csv": None, "html": None}
            with mock.patch.object(feat_register, "_sheets", return_value=fake_sheets), \
                    mock.patch.object(feat_model_check, "export_gate", return_value=blocked):
                text = feat_register.run(model.build(), None, {"export": True, "folder": folder})
            self.assertIn(u"التصدير اتوقف (اختبار)", text)
            self.assertEqual(os.listdir(folder), [])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class Python38SyntaxTests(unittest.TestCase):
    FILES = [
        os.path.join(LIB, "structra", "gate.py"),
        os.path.join(LIB, "structra", "model_check.py"),
        os.path.join(LIB, "structra", "elements", "feat_model_check.py"),
        os.path.join(LIB, "structra", "elements", "feat_register.py"),
        os.path.join(LIB, "structra", "elements", "feat_extract.py"),
    ]

    def test_no_python39_plus_syntax(self):
        for path in self.FILES:
            with io.open(path, "r", encoding="utf-8") as f:
                src = f.read()
            compile(src, path, "exec", dont_inherit=True)
            ast_mod = __import__("ast")
            ast_mod.parse(src, filename=path, feature_version=(3, 8))
            fstring_start = getattr(tokenize, "FSTRING_START", None)
            with io.open(path, "rb") as f:
                for tok in tokenize.tokenize(f.readline):
                    if tok.type == tokenize.STRING and re.match(r"^[rRbBuU]*[fF]", tok.string):
                        self.fail("f-string in %s" % path)
                    if fstring_start is not None and tok.type == fstring_start:
                        self.fail("f-string in %s" % path)


if __name__ == "__main__":
    unittest.main()
