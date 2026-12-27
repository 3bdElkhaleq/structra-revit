# -*- coding: utf-8 -*-
"""يشغّل كل الاختبارات ويرجع كود خروج واحد."""
import os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
tests = ["smoke_import.py", "check_names.py", "test_base_engines.py", "test_openings.py",
         "test_finishes_areas.py", "test_billing.py", "test_bbs_fab.py", "test_rev_docs.py",
         "test_data_billing.py", "test_custom.py", "test_cutting.py", "test_ui.py", "test_bootstrap.py", "test_groups.py", "test_shop_drawing.py", "test_ensure.py", "test_rebar.py", "test_selfcheck.py", "test_takeoff.py", "test_naming.py", "test_sessionlog.py", "test_config.py", "test_windows.py", "test_api.py", "test_cad.py", "test_cad_full.py", "test_ai.py", "test_tagging.py", "test_layout.py",
    "test_spec.py", "test_ld_ecp.py", "test_features_v23.py", "test_features_wired.py", "test_spacing_totals.py", "test_revit_compat_2023_2026.py", "test_gate.py", "test_version_consistency.py", "test_bulk_e2e.py"]
fails = []
for t in tests:
    _lib = os.path.join(os.path.dirname(HERE), "STRUCTRA.extension", "lib")
    _env = dict(os.environ)
    _env["PYTHONPATH"] = _lib + (os.pathsep + _env["PYTHONPATH"] if _env.get("PYTHONPATH") else "")
    r = subprocess.run([sys.executable, os.path.join(HERE, t)], capture_output=True, text=True, env=_env)
    last = [l for l in r.stdout.strip().splitlines() if l.strip()]
    tail = last[-1] if last else "(no output)"
    print("%-24s %s  %s" % (t, "OK  " if r.returncode == 0 else "FAIL", tail))
    if r.returncode != 0:
        fails.append(t)
        print(r.stdout[-1200:])
        print(r.stderr[-600:])
print("\n%d/%d ملفات اختبار ناجحة" % (len(tests) - len(fails), len(tests)))
sys.exit(1 if fails else 0)
