# Phase 1C reference v1

Reference ID `ACTUCHECK-PHASE1C-v1`, prepared on 2026-12-21 before workbook generation. **Pending independent owner review.** The owner authorized fixture preparation. The records, expected inventories, arithmetic and findings in this reference are candidate values for review. Reviewer, review date and decision remain empty in [reference_v1.json](reference_v1.json).

The hand-specified JSON source records and this derivation were written independently of generated workbooks and future application output. An owner review is required before these candidates become approved acceptance expectations.

Both portfolios use January 1, 2025 inclusive to February 1 exclusive, CAD, and a closing valuation through January 31. Coverage starts are inclusive and ends exclusive. Money uses integer cents in JSON and literal numeric CAD amounts in Excel. Exposure is a simplified source-supplied synthetic assumption in vehicle-years. Each workbook uses the existing canonical headers and its named sheet. Row 1 holds headers.

## Development reference

The development portfolio `DEV_AUTO_1C` has 20 distinct policy IDs, 24 policy-term rows and 16 claim rows. Policies rows 2–5 hold the historical T01 terms for DP001–DP004. Rows 6–25 hold the 20 current terms. The complete policy-term inventory and all 16 DC claim IDs and links are fixed in `development_expected` in the JSON.

| Source rows | Independent arithmetic in CAD |
| --- | --- |
| Policies 6–10, 11–15, 16–20 and 21–25 | Each five-row block is 100 + 125 + 150 + 175 + 200 = 750. Four blocks give 3,000. |
| Policies 2–5 | 0 + 0 − 25 + 0 = −25. The January adjustment belongs to historical DP003/T01 on row 4. |
| All Policies | 3,000 − 25 = **2,975 earned premium**. Twenty current exposures at 0.083333 give **1.666660 vehicle-years**. Four historical rows have zero exposure. |
| Claims 2–5 | Paid 100 + 150 + 50 + 250 = 550. Reserves 200 + 100 + 0 + 0 = 300. |
| Claims 6–9 | Paid 75 + 0 + 0 + 200 = 275. Reserves 25 + 300 + 0 + 50 = 375. |
| Claims 10–13 | Paid 125 + 50 + 0 + 300 = 475. Reserves 75 + 50 + 100 + 0 = 225. |
| Claims 14–17 | Paid 80 + 120 + 0 + 400 = 600. Reserves 20 + 30 + 0 + 100 = 150. |
| All Claims | Paid 550 + 275 + 475 + 600 = **1,900**. Reserves 300 + 375 + 225 + 150 = **1,050**. Reported incurred 1,900 + 1,050 = **2,950**. |

All six reconciliation statuses are expected to be matched. The signed premium adjustment on Policies H4 has a review finding, with the signed value retained. DP003/T01's supplied January amount represents an adjustment to premium attributed to that historical term. It contributes zero current exposure. This interpretation follows the dictionary's period-adjustment convention and awaits owner review.

The source rows for all expected claim links are listed below. DP013–DP020 have no associated claim.

| Claim | Claims row | Policy term | Policies row |
| --- | ---: | --- | ---: |
| DC001 | 2 | DP001/T01 | 2 |
| DC002 | 3 | DP001/T02 | 6 |
| DC003 | 4 | DP002/T01 | 3 |
| DC004 | 5 | DP002/T02 | 7 |
| DC005 | 6 | DP003/T01 | 4 |
| DC006 | 7 | DP003/T02 | 8 |
| DC007 | 8 | DP004/T01 | 5 |
| DC008 | 9 | DP004/T02 | 9 |
| DC009 | 10 | DP005/T01 | 10 |
| DC010 | 11 | DP006/T01 | 11 |
| DC011 | 12 | DP007/T01 | 12 |
| DC012 | 13 | DP008/T01 | 13 |
| DC013 | 14 | DP009/T01 | 14 |
| DC014 | 15 | DP010/T01 | 15 |
| DC015 | 16 | DP011/T01 | 16 |
| DC016 | 17 | DP012/T01 | 17 |

DC002 is on its current term's inclusive start. DC010 is on January 31, one day before its term's exclusive February 1 end. DC007 and DC015 have explicit zero paid and reserve amounts.

## Acceptance reference

The separate `ACCEPT_AUTO_1C` source is small enough for cell-by-cell inspection. It has four terms for three distinct policies and three claims. Its files are under `acceptance/base`. Cases C01–C05 each start as a separate copy of that source.

| Policies row | Expected term | Coverage interval | January premium in CAD | Exposure |
| --- | --- | --- | ---: | ---: |
| 2 | AP001/T01 | 2025-01-01 through the day before 2026-01-01 | 100 | 0.083333 |
| 3 | AP002/T01 | 2024-02-01 through the day before 2025-02-01 | 150 | 0.083333 |
| 4 | AP003/T01 | 2024-01-01 through the day before 2025-01-01 | 0 | 0.000000 |
| 5 | AP003/T02 | 2025-01-01 through the day before 2026-01-01 | 200 | 0.083333 |

| Claims row | Expected claim ID | Expected term | Loss / reported date | Paid / reserve in CAD |
| --- | --- | --- | --- | --- |
| 2 | AC001 | AP001/T01 | 2025-01-15 / 2025-01-16 | 100 / 50 |
| 3 | AC002 | AP002/T01 | 2025-01-20 / 2025-01-21 | 200 / 0 |
| 4 | AC003 | AP003/T01 | 2024-12-20 / 2024-12-21 | 0 / 0 |

The fixed expected claim-ID set is **AC001, AC002, AC003**. It stays fixed in every candidate, including the omission and substitution. Source claim rows 2, 3 and 4 link to Policies rows 2, 3 and 4 respectively.

Base arithmetic is premium 100 + 150 + 0 + 200 = **CAD 450**, paid 100 + 200 + 0 = **CAD 300**, reserves 50 + 0 + 0 = **CAD 50**, and incurred 300 + 50 = **CAD 350**. Three current exposures give **0.249999 vehicle-years**. Independent controls are fixed at these amounts, four terms and three claims, with the separately specified C03 premium control described below.

| Candidate | Exact changes from the source | Expected findings and outcomes |
| --- | --- | --- |
| C01 | Claims C2 becomes 2025-01-01. | AC001 remains linked to AP001/T01 because the loss equals its inclusive start. No findings. All amounts and counts match. |
| C02 | Claims C3 and D3 become 2025-01-31. | AC002 remains linked to AP002/T01. The loss is one day before Policies D3, 2025-02-01. No findings. All amounts and counts match. |
| C03 | Policies H4 becomes −25.00. Controls G2 becomes 425.00. | Source-supplied January adjustment to historical AP003/T01. Review finding `signed_premium_adjustment`, with the signed amount eligible. Premium 100 + 150 − 25 + 200 = **CAD 425**. Other totals and all counts match. |
| C04 | Remove Claims row 4, AC003, with paid and reserve both zero. | Blocking `claim_count_variance` and `missing_expected_claim_id`. Observed claims 2 versus 3 gives −1. Paid 100 + 200 = 300, reserves 50 + 0 = 50, incurred 350. Claim financial metrics are indeterminate because the population is incomplete. Premium and policy count match. |
| C05 | Claims A3 changes from AC002 to AC999. | Blocking `missing_expected_claim_id` for AC002 and `unexpected_claim_id` for AC999. Three IDs and all raw amounts remain unchanged. AC999 still has a coverage link to AP002/T01, but the expected ID set differs. Claim financial results and the authoritative claim count are indeterminate until population identity is resolved. |

The JSON records every original and replacement value, observed links, expected findings and severity, count controls, raw diagnostic totals, reconciliation status and source row. Missing-ID findings refer to the corresponding `acceptance/base` row or fixed inventory. They identify an absent expected record. C05's numerical count difference is zero while its identifier comparison has a variance. This follows the existing requirement to resolve population eligibility before verification.

All expected monetary variances on matched metrics are zero cents. Indeterminate metrics have diagnostic raw sums and a pending determination of their verified amount and variance. A numeric match and a review finding can coexist in C03. The dataset release status remains pending independent owner review for every candidate.

## Provenance and review

The generator will transcribe the declared source records, use the literal independent controls, and copy the acceptance source with the declared edits. It will reuse the existing fixture writer and edit helper. The generator will leave this versioned reference fixed and record the resulting workbook hashes, sheets and source-row ranges in `workbook_manifest_v1.json`.

The [Excel review guide](REVIEW_GUIDE.md) identifies exact cells and arithmetic for independent review. The blind evaluation data remains in the owner's custody outside the coding workspace. The fixtures and candidate expectations in this directory are visible development and review material.
