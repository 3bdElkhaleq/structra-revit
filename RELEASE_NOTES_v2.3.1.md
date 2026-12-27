# STRUCTRA v2.3.1 — Revit 2023

Base is the reviewed v2.3.0 tree. This release does two things and nothing else.

## 1. AI endpoint rule widened

`ai.endpoint_rule()` keeps the v2.3.0 urlparse implementation but now allows plain `http` on the private LAN as well as on the local machine: `localhost`, `127.0.0.1`, `::1`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`. Anything public still requires `https`. The rule that matched is written to the run log for every call.

## 2. The five features are wired to ribbon buttons

All five sit on the existing STRUCTRA tab. No panel was renamed or reordered, no existing button was touched, and the palette and look are unchanged.

| Button | Panel | What it does |
|---|---|---|
| فحص الموديل | فحص (03) | Reads every structural element in the model, flags missing levels, zero/negative volumes, duplicate marks and empty STRUCTRA parameters, and reports errors separately from warnings before issue. |
| خرسانة | حصر (06) | Sums concrete volumes for the selection (or the whole model), asks for truck capacity, waste %, mix and an optional delivery start and interval, then reports net volume, order volume, truck count and a trip schedule. Truck capacity has no default: without it the button says so instead of guessing. |
| تعديل جماعي | حصر (07) | Reads an xlsx/csv keyed by element id, shows a diff (changed / unchanged / not in model / file errors) with before and after values, asks for confirmation, then writes everything inside one transaction. Any failure rolls the whole batch back and the report says which row failed and how many changes were undone. |
| سجل الرسومات | شوب (07) | Builds the sheet register with collision-free PDF and DWG file names, and optionally exports the sheets to a folder. |
| مستخلص مطبوع | فلوس (05) | Builds a certificate for the selected elements with an extra discount line and signature boxes, and writes a printable Arabic RTL HTML file. Rates are not in the model, so when they are zero the report says so instead of inventing prices. |

Every one of them runs against the open model. Each has an Arabic label, an icon from the existing icon set, and a report in the same window style as the other buttons. Anything that writes to the model does it inside a transaction with rollback, and logs what changed. Where a model does not carry the data a feature needs (volumes, rates), the report says so instead of failing silently.

## 3. Spacing notation in rebar and stirrup inputs

The spacing fields now accept the Egyptian drawing notation as well as a plain number:

- `100@1400` — 100 mm spacing over a 1400 mm run; the bar count follows from the length.
- `100@%33` — 100 mm spacing over 33 % of the member's clear length.
- `100@1400, 150@%33` — several segments in one field, comma separated.
- A plain number still works as before (up to 40 is centimetres, above that millimetres).

Before anything is drawn, a confirmation box shows the parsed result: spacing, run, bar count per segment and the total count. A field that cannot be parsed stops the run with the exact reason (for example a length that is not a number, or a percentage when the member length is unknown), instead of guessing.

## 4. Rebar weight per diameter and a grand total

The BBS table and the report now carry a per-diameter block: one line per bar diameter with count, total length and weight, then a grand total row. Both are computed by summing the printed per-mark rows, so the two can never disagree; `test_spacing_totals.py` asserts that the per-diameter total equals the sum of the marks.

## Tests

- 34/34 test files pass, including the existing 32, a new `test_features_wired.py`, and `test_spacing_totals.py` that covers the spacing notation and the weight totals. `test_features_wired.py` covers the widened AI rule, the model check, the concrete trip maths, the register, the certificate totals and HTML, and the bulk-edit diff and rollback.
- Undefined-name check: 0 files.
- Lint gate: 0 fatal.
- API validator: 0 problems.

## Note

Still verified only against the mock API, the Revit 2023 API surface and rendered output. Nothing here has been run inside Revit.
