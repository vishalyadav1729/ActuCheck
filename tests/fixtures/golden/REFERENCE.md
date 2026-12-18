# DEMO_AUTO golden reference

Reference ID `DEMO_AUTO-2025-01-v1`. Source is the project owner's and reviewer's independently specified Phase 1A records, controls and expected links, supplied on 2026-12-17 in *ActuCheck — Owner Approval and Phase 1A*. This reference preserves their fixed results in [expected.json](expected.json) and records the workbooks produced from those inputs.

The portfolio is `DEMO_AUTO`. The reporting period includes 2025-01-01 and excludes 2025-02-01. Claims are measured through the close of 2025-01-31. The currency is CAD. Compare money in integer cents with zero tolerance. Workbook monetary cells are literal numeric CAD amounts. The JSON records money in integer cents and uses a decimal string for earned exposure. The portfolio label belongs to the fixture's run metadata. Workbook dates are ISO text.

## Independent controls

The control workbook copies the owner's fixed values. The hand arithmetic below checks them against the specified source records. No ActuCheck application is used to derive the reference.

| Metric | Hand calculation or inventory | Fixed result | Controls row |
| --- | --- | ---: | ---: |
| January earned premium | 0.00 + 100.00 + 150.00 + 200.00 + 0.00 | CAD 450.00 | 2 |
| Cumulative paid indemnity | 100.00 + 150.00 + 250.00 + 50.00 | CAD 550.00 | 3 |
| Closing case reserves | 200.00 + 100.00 + 0.00 + 0.00 | CAD 300.00 | 4 |
| Cumulative reported incurred | 550.00 + 300.00 | CAD 850.00 | 5 |
| Policy-term count | 2 terms for P001 plus 1 each for P002, P003 and P004 | 5 | 6 |
| Claim count | C001, C002, C003 and C004 | 4 | 7 |

The paid and reserve amounts are on the gross indemnity basis. In CAD cents, the four financial controls are 45000, 55000, 30000 and 85000 respectively. `control_amount` is blank for the two integer counts. `expected_count` is blank for the monetary metrics. Valuation is supplied for the three claims-based financial metrics and the claim count.

The **distinct policy count** is 4. The **earned exposure** diagnostic is 0.249999 vehicle-years, from three current terms at 0.083333 each and two historical terms at zero. The owner supplied these as simplified synthetic exposure assumptions. The diagnostics are in the JSON and this reference because the canonical Controls schema defines six control metrics.

## Claim-policy links

Apply the policy ID and the coverage interval from the included start date to the excluded end date.

| Claim | Expected term | Claims row | Policies row | Reason |
| --- | --- | ---: | ---: | --- |
| C001 | P001 / T01 | 2 | 2 | The 2024-12-31 loss falls on the last covered day of the historical term. |
| C002 | P001 / T02 | 3 | 3 | The 2025-01-01 loss falls on the first covered day of the new term. |
| C003 | P002 / T01 | 4 | 4 | The 2025-01-20 loss falls within the term. |
| C004 | P004 / T01 | 5 | 6 | The 2024-12-20 loss falls within the historical term. The claim was reported before January and belongs to the closing inventory. |

P003 / T01 on Policies row 5 has no associated claim. P001 appears twice under distinct term keys. P001 / T01 and P004 / T01 are historical linkage-only terms with explicit zero January premium and exposure. All claims satisfy the coverage-date rules. The claim status and amounts are closing snapshot values.

## Workbook provenance

The [fixture generator](../../../scripts/generate_fixtures.py) transcribes the supplied policy and claim rows in the supplied order, adds the common required fields, and reads the controls from [expected.json](expected.json). Row 1 contains the field names. The hashes below identify the delivered golden workbook bytes.

| Workbook | Sheet | Data rows | SHA-256 |
| --- | --- | --- | --- |
| [Policies.xlsx](Policies.xlsx) | `Policies` | 2–6 | `18c2ac7c1fbccccce85285989b38d5b27772768c8286f0a42c4c2d7935d45c93` |
| [Claims.xlsx](Claims.xlsx) | `Claims` | 2–5 | `bdc54448b4f5aceaadb0a90a6573cf384f0f11a751ef5832386ab0555385891e` |
| [Controls.xlsx](Controls.xlsx) | `Controls` | 2–7 | `32617d3b06e460416410cf8673625419518181655b69dafb1485a462c82a90f5` |

The [blank templates](../../../templates) use the same headers and sheets as the populated copies. Regeneration reproduces sheet names, cell values and their order. XLSX package timestamps can change the file hashes of a regenerated copy.

## Reproduction and verification

Run from the repository root with Python. The verified environment was Python 3.13.5 with openpyxl 3.1.5 and pytest 8.3.4. For a fresh Python environment, install the [declared dependencies](../../../requirements.txt) with `python -m pip install -r requirements.txt`.

| Command run | Outcome |
| --- | --- |
| `python scripts/generate_fixtures.py .` | Generated three blank and three populated workbooks. |
| `python -m pytest -q tests/test_fixture_integrity.py` | 10 passed. Read all six workbooks, checked sheets, headers, record counts and literal values, and checked the supplied controls, exposure and links. Regenerated the workbooks in a temporary location and verified overwrite protection. |

To regenerate, pass a fresh output root such as `python scripts/generate_fixtures.py "$env:TEMP/actucheck-phase1a-review"` from PowerShell. The script creates the same relative workbook paths and reads the fixed expected values from this repository. It refuses to overwrite existing workbooks.

These checks establish fixture integrity. Application validation, cleaning and reconciliation have no Phase 1A test result. The owner will review the workbooks and retains the blind evaluation dataset separately.

## Manual Excel review

Open the three populated files under `tests\fixtures\golden` in Excel, preferably read-only.

1. In `Policies.xlsx`, check the five policy-term rows, the two P001 term IDs, and the zero premium and exposure on the two historical rows.
2. In `Claims.xlsx`, compare the four loss and reported dates with the link table. Check C001 and C002 against P001's term boundary on 2025-01-01 and confirm C004 is present despite its December report date.
3. In `Controls.xlsx`, compare the four amounts and the two count rows with the control table above. Select a control value and inspect the formula bar to confirm it contains a literal. Check that the count values are in `expected_count` and that the valuation date appears only on claims-related control rows.
