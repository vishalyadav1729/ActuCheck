# Phase 1C Excel review

**Pending independent owner review.** Start with [REFERENCE_v1.md](REFERENCE_v1.md) and the fixed inventories in [reference_v1.json](reference_v1.json). The development portfolio has 24 policy-term rows and 16 claims. The separate acceptance source has four terms and three claims. All five candidates await your review of the records, arithmetic, links and proposed findings.

Open files in the [acceptance](acceptance) directory and select the named sheet. Row 1 holds the canonical headers. Dates are ISO text. Monetary cells contain literal CAD amounts. Check the formula bar when inspecting the controls.

| Candidate | Cells and identifiers to inspect | Calculation or decision to check |
| --- | --- | --- |
| [C01](acceptance/C01) | Claims A2 is AC001. Claims C2 and Policies C2 both contain 2025-01-01. Policies A2/B2 is AP001/T01. | Confirm that a loss on the start date is covered. Claims D2 remains January 16. Expect no finding, with all totals and counts matched. |
| [C02](acceptance/C02) | Claims A3 is AC002. Claims C3 and D3 are 2025-01-31. Policies D3 is 2025-02-01 for AP002/T01. | Confirm January 31 is covered and February 1 is the excluded end. The report is within the January 31 valuation. Expect no finding and all controls matched. |
| [C03](acceptance/C03) | Policies A4/B4 is historical AP003/T01. H4 is −25.00, I4 is zero, and E4/F4 assign the amount to January. Controls G2 is 425.00. | Check 100 + 150 − 25 + 200 = 425. Approve or revise the proposed valid January premium-adjustment rationale and its review severity. Retain the sign. Counts and claim amounts are unchanged. |
| [C04](acceptance/C04) | Compare Claims with [base/Claims.xlsx](acceptance/base/Claims.xlsx). Source A4 is AC003 and I4/J4 are zero. The candidate has only AC001 and AC002. Controls H7 remains 3. | Check 2 − 3 = −1. Paid remains 100 + 200 = 300, reserves remain 50 and incurred remains 350. Review the blocking count and missing-ID findings. All three claim financial statuses are indeterminate. |
| [C05](acceptance/C05) | Claims A3 is AC999. The fixed inventory requires AC002 and excludes AC999. Compare the entire row with base row 3. All other cells match. | Check the observed set AC001, AC999, AC003 against expected AC001, AC002, AC003. The observed count stays 3 and raw monetary totals stay equal. Review both blocking identifier findings and the indeterminate claim financial and authoritative count statuses. |

For C01, C02, C04 and C05, the raw arithmetic is premium `SUM(Policies!H2:H5) = 450`, paid `SUM(Claims!I2:I4) = 300`, reserves `SUM(Claims!J2:J4) = 50`, and incurred 300 + 50 = 350. C04 has only rows 2–3 in Claims. The unchanged totals in C04/C05 are diagnostics while population questions are open. The fixed expected ID inventory remains AC001, AC002, AC003 in every candidate.

In Controls, rows 2–5 hold premium, paid, reserves and incurred in column G. Rows 6–7 hold four terms and three expected claims in column H. Check column F for the closing valuation on claim-related rows. Financial control rows have blank expected counts. Count-control rows have blank monetary amounts.

For the [development portfolio](development), inspect Policies rows 2–25 and Claims rows 2–17. Policies rows 2–5 are historical terms. The four five-row premium blocks in H6:H25 each total 750, giving 3,000. H4 supplies the −25 adjustment, producing 2,975. Claims I2:I17 totals 1,900 and J2:J17 totals 1,050, giving 2,950 incurred. Check 24 term keys for 20 distinct policies and 16 distinct DC claim IDs. The reference lists all expected links and their source rows.

Confirm the candidate reference and report any changes to the proposed signed-adjustment rationale, finding labels, severities or count-status interpretation. Record your reviewer identity, review date and decision before treating the candidates as approved acceptance evidence. The workbook hashes and source-row ranges are in [workbook_manifest_v1.json](workbook_manifest_v1.json).

To reproduce the workbooks in a fresh folder from the repository root, run `python scripts/generate_phase1c_fixtures.py "$env:TEMP/actucheck-phase1c-review"` in PowerShell. The generator reads the fixed JSON, reuses existing fixture utilities, and stops if an output folder or workbook manifest already exists.

Commands executed on 2026-12-21 are recorded below. The environment used Python 3.13.5, openpyxl 3.1.5 and pytest 8.3.4.

| Command | Actual result |
| --- | --- |
| `python scripts/generate_phase1c_fixtures.py tests/fixtures/phase1c` | Created 21 workbooks and the versioned workbook manifest. |
| `python -m pytest -q` | **75 passed in 13.43 seconds**, comprising 44 existing checks and 31 Phase 1C checks. |

Fixture tests check the prepared files and reference consistency. Application behavior and final acceptance require later evidence. The owner holds the private blind evaluation set outside the coding workspace.
