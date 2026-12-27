# STRUCTRA v2.2.0 — Revit 2023

## What changed in this round

- **Layout model separated from Revit.** All sheet geometry (frames, zones, title block, BBS table, notes column, bar detail, view frames, element outline, bars, section dots, dimension chains) is now built once in `lib/structra/sheet_model.py` as plain millimetre items. The Revit sheet builder and the dev PNG renderer both consume that one model; neither computes geometry of its own.
- **One scale on the sheet.** Plan, section and bar detail all read at 1:20; the detail no longer claims a scale it does not have.
- **Plan.** Both bar directions, two layers, bars stop at the concrete cover, hooks at both ends, dimension chain with ticks and readable values, grid bubbles, F1 element tag clear of the chain.
- **Section.** Real element proportions (1600 x 400 mm reads 80 x 20 mm at 1:20), 45 degree hatch on the concrete cut, two rows of dots (one per layer), level markers, grid bubbles on the section ends.
- **BBS computed from the bars.** Count, total length and mass are derived from the rebar themselves (mass = count x length x d^2/162); nothing is typed by hand. A layout check recomputes every row and fails the build if the printed mass or total length disagrees.
- **Title block rebuilt.** Separate brand strip for STRUCTRA, 4 x 2 cells, one line per cell, 3 mm padding, no overlapping text.
- **Notes column** hugs its content; a single 1:20 bar detail sits below it in the freed left column.
- **PyRebar bundled.** PyRebar v1.0.1 (GPL-3.0, github.com/m-wolin/PyRebar) ships unmodified as a self-contained pyRevit extension with its LICENSE and README. Its own `pyRebar` tab audits existing rebar: short/long bars, duplicates, hidden bars, count by diameter, mass, and rebar-to-concrete ratio. STRUCTRA's tab and buttons are untouched.
- **Installer.** `install_STRUCTRA.py` / `install_STRUCTRA.bat` copy both extensions into `%APPDATA%\pyRevit\Extensions` and log every step to `install_log.txt`. If pyRevit is not found the install logs it and continues; it never fails because of it.

## Checks run

- Tests: 30/30 files pass, including the layout suite (no text overlaps, nothing outside the border, no text inside a view frame, every dimension tick has a value, plan has bars in both directions with hooks, section has two dot rows, BBS arithmetic recomputed).
- Lint gate: 122 files, 0 fatal findings (pyflakes + free-name check against the Revit 2023 API surface).
- API validator: 91 files, 2283 calls, 0 problems.

## Note

Everything above was verified against a mock Revit API and the Revit 2023 API surface, plus a rendered PNG of the sheet. It has not yet been run inside Revit.
