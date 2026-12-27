# -*- coding: utf-8 -*-
"""اختبارات Ld (ECP 203) — أمثلة محسوبة يدوياً بالمعادلة، وقيم الإعداد.

الأرقام المتوقعة اتحسبت باليد بالخطوات:
  Fbu = 0.30 · √(fcu/1.5),  Ld = α·β·η·(Fy/1.15)/(4·Fbu)·φ
ده اختبار للمعادلة نفسها بالمعاملات المحددة، مش تأكيد إن المعاملات مطابقة للكود.
"""
import json
import os
import sys
import unittest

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
sys.path.insert(0, LIB)

from structra import ld  # noqa: E402

SETTINGS = os.path.join(os.path.dirname(LIB), "STRUCTRA_ecp203.json")


class LdHandChecked(unittest.TestCase):
    def test_phi16_fy360_fcu25_bottom_deformed(self):
        # Fbu = 1.2247, Fy/γs = 313.04, Ld = 1 · 0.75 · 1.0 · 313.04/(4·1.2247) · 16 = 766.8
        r = ld.ld_detail(16, 360, 25, deformed=True, top_bar=False)
        self.assertAlmostEqual(r["ld_mm"], 766.8, delta=0.1)
        self.assertAlmostEqual(r["ld_used_mm"], 766.8, delta=0.1)  # الحد الأدنى 640 أقل

    def test_phi20_fy400_fcu30_top_bar_cover_over_300(self):
        # η = 1.3 لأن الغطاء تحت السيخ 350 > 300. Ld = 972.2 × 1.3 = 1263.9
        r = ld.ld_detail(20, 400, 30, top_bar=True, cover_below_mm=350)
        self.assertEqual(r["factors"]["eta"], 1.3)
        self.assertAlmostEqual(r["ld_mm"], 1263.9, delta=0.1)

    def test_same_bar_top_bar_cover_under_300_uses_eta_1(self):
        r = ld.ld_detail(20, 400, 30, top_bar=True, cover_below_mm=250)
        self.assertEqual(r["factors"]["eta"], 1.0)
        self.assertAlmostEqual(r["ld_mm"], 972.2, delta=0.1)

    def test_phi12_fy240_fcu35_minimum_governs(self):
        # Ld من المعادلة = 324.0 — أقل من الحد الأدنى max(40·12, 300) = 480، فالمستخدم 480
        r = ld.ld_detail(12, 240, 35)
        self.assertAlmostEqual(r["ld_mm"], 324.0, delta=0.1)
        self.assertEqual(r["min_ld_mm"], 480.0)
        self.assertEqual(r["ld_used_mm"], 480.0)

    def test_phi12_fy360_fcu35(self):
        r = ld.ld_detail(12, 360, 35)
        self.assertAlmostEqual(r["ld_mm"], 486.0, delta=0.1)
        self.assertEqual(r["ld_used_mm"], r["ld_mm"])


class LdInputs(unittest.TestCase):
    def test_missing_alpha_returns_none_with_reason(self):
        v, why = ld.compute_ld(16, 360, 1.2, alpha=None, beta=0.75)
        self.assertIsNone(v)
        self.assertIn("α", why)

    def test_missing_fcu_gives_error_not_number(self):
        r = ld.ld_detail(16, 360, None)
        self.assertIsNone(r["ld_mm"])
        self.assertTrue(r["error"])

    def test_plain_bar_beta_is_1(self):
        self.assertEqual(ld.beta_for(deformed=False), 1.0)

    def test_unverified_list_always_marked(self):
        r = ld.ld_detail(16, 360, 25)
        self.assertEqual(set(r["unverified"]), {"Fbu", "beta", "alpha", "min_ld"})

    def test_bar_weight_and_bars_per_tonne(self):
        self.assertAlmostEqual(ld.bar_weight_kg_per_m(12), 0.889, delta=0.001)
        self.assertAlmostEqual(ld.bar_weight_kg_per_m(16), 1.580, delta=0.001)
        self.assertAlmostEqual(ld.bars_per_tonne(12), 1125.0, delta=0.01)  # 1000 / (144/162)


class SettingsFile(unittest.TestCase):
    def test_settings_match_module_constants(self):
        with open(SETTINGS, encoding="utf-8") as f:
            s = json.load(f)
        self.assertEqual(s["gamma_s"]["value"], ld.GAMMA_S)
        self.assertEqual(s["eta"]["top_bar_value"], ld.ETA_TOP)
        self.assertEqual(s["eta"]["normal_value"], ld.ETA_NORMAL)
        self.assertEqual(s["eta"]["top_bar_min_cover_below_mm"], ld.TOP_COVER_LIMIT_MM)
        self.assertEqual(s["fbu"]["gamma_c"], ld.GAMMA_C)

    def test_every_factor_has_status(self):
        with open(SETTINGS, encoding="utf-8") as f:
            s = json.load(f)
        for key in ("gamma_s", "eta", "fbu", "beta", "alpha", "min_ld", "lap_splice"):
            self.assertIn(s[key]["status"], ("verified", "secondary", "unverified"), key)


if __name__ == "__main__":
    unittest.main(verbosity=1)
