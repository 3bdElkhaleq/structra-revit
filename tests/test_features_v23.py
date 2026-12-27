# -*- coding: utf-8 -*-
"""اختبارات الميزات الخمس الجديدة (منطق بايثون بحت، بدون Revit)."""
import os
import sys
import unittest

def _find_lib(start):
    """مجلد lib بتاع الإضافة: بيشتغل من tests/ أو من dev/tests/ جوه الـZIP."""
    d = start
    for _i in range(6):
        cand = os.path.join(d, "STRUCTRA.extension", "lib")
        if os.path.isdir(cand):
            return cand
        d = os.path.dirname(d)
    return os.path.join(os.path.dirname(start), "STRUCTRA.extension", "lib")

sys.path.insert(0, _find_lib(os.path.dirname(os.path.abspath(__file__))))

from structra import model_check, drawing_register, concrete_trips, excel_bulk, extract  # noqa: E402


class ModelCheck(unittest.TestCase):
    def test_flags_missing_level_zero_volume_and_duplicate_marks(self):
        els = [
            {"id": 1, "category": "Beam", "mark": "B1", "level": "L1", "volume_m3": 0.5,
             "params": {"STRUCTRA_Mark": "B1", "STRUCTRA_Level": "L1"}},
            {"id": 2, "category": "Beam", "mark": "B1", "level": None, "volume_m3": 0,
             "params": {}},
            {"id": 3, "category": "Column", "mark": "", "level": "L1", "volume_m3": 1.0,
             "params": {"STRUCTRA_Mark": None, "STRUCTRA_Level": "L1"}},
        ]
        issues = model_check.check_elements(els)
        texts = [i["text"] for i in issues]
        self.assertTrue(any(u"مش متربط بمستوى" in t for t in texts))
        self.assertTrue(any(u"حجم صفر" in t for t in texts))
        self.assertTrue(any(u"علامة مكررة 'B1'" in t for t in texts))
        self.assertTrue(any(u"من غير علامة" in t for t in texts))
        s = model_check.summarize(issues)
        self.assertEqual(s["total"], len(issues))
        self.assertGreaterEqual(s["errors"], 3)

    def test_clean_model_has_no_issues(self):
        els = [{"id": 1, "category": "Beam", "mark": "B1", "level": "L1", "volume_m3": 0.5,
                "params": {"STRUCTRA_Mark": "B1", "STRUCTRA_Level": "L1"}}]
        self.assertEqual(model_check.check_elements(els), [])


class DrawingRegister(unittest.TestCase):
    def test_sorted_and_unique_names(self):
        rows = drawing_register.build_register([
            {"number": "S-02", "name": "Foundation/Plan"},
            {"number": "S-01", "name": "Foundation/Plan"},
            {"number": "S-03", "name": "Roof: plan?"},
        ])
        self.assertEqual([r["number"] for r in rows], ["S-01", "S-02", "S-03"])
        self.assertEqual(rows[0]["pdf_name"], u"S-01 - Foundation_Plan.pdf")
        self.assertNotEqual(rows[0]["pdf_name"], rows[1]["pdf_name"])
        self.assertNotIn(u":", rows[2]["pdf_name"])
        self.assertNotIn(u"?", rows[2]["pdf_name"])

    def test_plan_has_pdf_and_dwg(self):
        rows = drawing_register.build_register([{"number": "A1", "name": "Plan"}])
        plan = drawing_register.export_plan(rows)
        self.assertEqual([p["format"] for p in plan], ["pdf", "dwg"])


class ConcreteTrips(unittest.TestCase):
    def test_trip_count_with_waste(self):
        # 20 م3 + هالك 5% = 21 م3 ÷ عربية 7 م3 = 3 رحلات
        self.assertEqual(concrete_trips.trips_needed(20, 7, 5), 3)

    def test_exact_multiple_has_no_extra_trip(self):
        self.assertEqual(concrete_trips.trips_needed(14, 7, 0), 2)

    def test_schedule_last_trip_smaller_and_times(self):
        rows = concrete_trips.trip_schedule(20, 7, 5, start_hour=7, minutes_between=45)
        self.assertEqual([r["load_m3"] for r in rows], [7.0, 7.0, 7.0])
        self.assertEqual(rows[1]["time"], u"07:45")
        rows2 = concrete_trips.trip_schedule(10, 7, 0)
        self.assertEqual([r["load_m3"] for r in rows2], [7.0, 3.0])

    def test_bad_capacity_raises(self):
        with self.assertRaises(ValueError):
            concrete_trips.trips_needed(10, 0)

    def test_order_sheet(self):
        o = concrete_trips.order_sheet([{"element": "B1", "volume_m3": 4.0}, {"element": "S1", "volume_m3": 3.0}],
                                       7, waste_pct=10)
        self.assertEqual(o["net_volume_m3"], 7.0)
        self.assertEqual(o["order_volume_m3"], 7.7)
        self.assertEqual(o["trips"], 2)


class ExcelBulk(unittest.TestCase):
    def test_diff_preview_classifies_rows(self):
        cur = [{"id": 1, "mark": "B1", "w": "200"}, {"id": 2, "mark": "B2", "w": "300"}]
        inc = [{"id": 1, "mark": "B1", "w": "250"}, {"id": 2, "mark": "B2", "w": "300"},
               {"id": 9, "mark": "X", "w": "1"}, {"id": 1, "mark": "dup", "w": "1"}, {"mark": "no id"}]
        d = excel_bulk.diff_preview(cur, inc)
        self.assertEqual(len(d["change"]), 1)
        self.assertEqual(d["change"][0]["changes"]["w"], ("200", "250"))
        self.assertEqual(len(d["same"]), 1)
        self.assertEqual(len(d["missing"]), 1)
        self.assertEqual(len(d["errors"]), 2)

    def test_apply_rolls_back_on_failure(self):
        written = []

        def apply_one(ch, revert=False):
            if revert:
                written.remove(ch["key"])
                return True
            if ch["key"] == "3":
                return False
            written.append(ch["key"])
            return True

        res = excel_bulk.apply_changes([{"key": "1"}, {"key": "2"}, {"key": "3"}], apply_one)
        self.assertFalse(res["ok"])
        self.assertEqual(res["rolled_back"], 2)
        self.assertEqual(written, [])

    def test_apply_all_ok(self):
        res = excel_bulk.apply_changes([{"key": "1"}], lambda ch, revert=False: True)
        self.assertTrue(res["ok"])
        self.assertEqual(res["written"], 1)


class Extract(unittest.TestCase):
    def test_totals_and_net(self):
        t = extract.compute_totals([{"description": "خرسانة", "unit": "م3", "qty": 10, "rate": 1500.5},
                                    {"description": "حديد", "unit": "طن", "qty": 2, "rate": 30000}],
                                   [{"label": "خصم تأمينات", "amount": 500}])
        self.assertEqual(t["subtotal"], 75005.0)
        self.assertEqual(t["net"], 74505.0)

    def test_html_is_escaped_and_has_parts(self):
        t = extract.compute_totals([{"description": "<script>x</script>", "unit": "م", "qty": 1, "rate": 1}],
                                   [{"label": "خصم إضافي", "amount": 0}])
        page = extract.render_html(u"مستخلص رقم 1", t, company=u"شركة", project=u"مشروع",
                                   signatures=[{"role": u"المهندس", "name": u"فلان"}])
        self.assertNotIn(u"<script>", page)
        self.assertIn(u"&lt;script&gt;", page)
        self.assertIn(u'dir="rtl"', page)
        self.assertIn(u"خصم إضافي", page)
        self.assertIn(u"صافي المستحق", page)
        self.assertIn(u"التوقيع", page)


if __name__ == "__main__":
    unittest.main(verbosity=1)
