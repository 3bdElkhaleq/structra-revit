# STRUCTRA v2.2.1 — Revit 2023

Security/correctness pass over v2.2.0. Every item below was verified against the code before it was changed.

## Fixed

- **Python engine declared.** The bundle declared no engine, so pyRevit would have run the buttons on IronPython 2.7 while the code is Python 3 (`nonlocal`, f-strings, `urllib.request`). Every `script.py` now starts with `#! python3`, so the CPython3 engine is used and the code matches it.
- **Area written in the wrong unit.** `elements/formwork.py` wrote square metres into a Double parameter whose unit is square feet, 10.76x too large. It now converts through `units.m2_to_internal()`.
- **Installer no longer deletes.** It used to `rmtree` the installed folder before copying, destroying `STRUCTRA_config.json` and `CustomScripts`. It now copies over, backs up every file it replaces into `_STRUCTRA_backup_<timestamp>/`, and leaves user data (`STRUCTRA_config.json`, `CustomScripts/`) untouched.
- **No more commit in `finally`.** 44 transaction blocks committed even after an exception. Each now commits only on success and does `RollBack()` then re-raises on failure.
- **Caches keyed by document.** `_BAR_TYPES` (12 element modules) and `_TEXT_TYPE_CACHE` were keyed by diameter / type name only, so one project's types leaked into another. They now reset when the document changes.
- **AI endpoint must be https.** A non-https endpoint is refused with a logged reason instead of sending the key; request failures are logged instead of returning `None` silently.
- **Parameter write failures distinguished.** `params.write()` now separates "parameter missing" from "parameter exists but rejected the value", and logs the latter.
- **Silent failures on drawing, takeoff and rebar paths.** 38 `except Exception: pass` sites on those paths now log through `structra.logs.swallowed()`. The rest of the codebase still has silent handlers; they were left alone on purpose.
- **`304.8` replaced.** 129 hard-coded foot/millimetre conversions in 27 modules now use `units.MM_PER_FT`.
- **README corrected.** 8 panels, 31 buttons, 52 tools; the test and API-checker paths now point at `tests/` and `apicheck/`.
- **LICENSE added.** MIT for STRUCTRA. PyRebar stays a separate GPL-3.0 extension in its own folder with its own license.
- **`_stage2/` removed.** It was a stale duplicate of the extension tree.

## Checks

- Tests: 30/30 files pass (including the layout suite and the BBS mass recomputation).
- Undefined-name check: 0 files.
- Lint gate (pyflakes + free names against the Revit 2023 API surface): 123 files, 0 fatal.
- API validator: 92 files, 2467 calls, 0 problems.

## Note

Verified against a mock Revit API, the Revit 2023 API surface and rendered sheets. Not yet run inside Revit.
