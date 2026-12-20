# Phase 1B controlled development cases

The owner accepted the Phase 1A reference and authorized these cases on 2026-12-20. Each case directory contains separate `Policies.xlsx`, `Claims.xlsx` and `Controls.xlsx` copies sourced from the [golden workbooks](../golden). The [fixed manifest](manifest.json) records the source hashes, exact changes, expected findings and severity, counts, financial outcomes and diagnostic totals. Its monetary results use integer CAD cents. Its before and after cell values use workbook units.

All cases retain the golden period, valuation, portfolio and independent controls. The controls remain CAD 450.00 premium, CAD 550.00 paid, CAD 300.00 reserves, CAD 850.00 incurred, five policy terms and four claims. Each case retains all five policy terms. The `control_source_ref` text is copied unchanged and refers to the original [golden reference](../golden/REFERENCE.md#independent-controls).

| Case | Modified evidence | Independent arithmetic and expected result |
| --- | --- | --- |
| [B01](B01) | Policies row 4, P002/T01, `earned_premium` becomes blank. | Available premium is 0 + 100 + 200 + 0 = CAD 300.00. The missing amount blocks earned-premium verification and makes that metric indeterminate. Five terms, four claims and all claim financial results remain intact. |
| [B02](B02) | Claims row 2, C001, is copied exactly to row 6. | Five physical rows contain four distinct IDs. Naive sums are paid 550 + 100 = CAD 650.00, reserves 300 + 200 = CAD 500.00 and incurred CAD 1,150.00. The duplicate blocks claim financial verification until human disposition. Preserve both physical rows. |
| [B03](B03) | Claims row 4, C003, `policy_id` changes from P002 to P999. | All four IDs remain and raw paid, reserves and incurred remain CAD 550.00, CAD 300.00 and CAD 850.00. P999 has no policy-term row, so claim eligibility is unresolved and claim financial results are indeterminate. Premium is unaffected. |
| [B04](B04) | Claims row 4, C003, paid changes from CAD 250.00 to CAD 350.00. | Paid is 100 + 150 + 350 + 50 = CAD 650.00. Reserves match CAD 300.00. Incurred is 650 + 300 = CAD 950.00. Paid and incurred each have a +CAD 100.00 variance with complete eligible records. |
| [B05](B05) | Claims row 5, C004, is removed. | Three observed claims versus four expected gives a count variance of −1. Raw paid is 550 − 50 = CAD 500.00, reserves 300 − 0 = CAD 300.00 and incurred CAD 800.00. The incomplete population makes all claim financial results indeterminate, including reserves. |
| [B06](B06) | Claims row 5, C004, loss and reported dates both become 2025-01-01. | The loss equals P004/T01's excluded coverage end, so there is no covered term. The reported date equals the loss date. Four claims and raw CAD 550.00 paid, CAD 300.00 reserves and CAD 850.00 incurred remain, with claim financial results indeterminate. |
| [I01](I01) | C001 paid becomes CAD 200.00 and C003 paid becomes CAD 150.00. | Offsetting changes of +100 and −100 leave paid at 200 + 150 + 150 + 50 = CAD 550.00 and incurred at 550 + 300 = CAD 850.00. This is the limitation illustration. All aggregate controls match. |

A **variance** means a metric can be established on a complete, eligible population and differs from its independent control. B04 has two financial variances. B05 has an observed claim-count variance. An **indeterminate** result means missing values, unresolved duplicates or uncertain eligibility prevent establishing the metric. Available or naive subtotals stay diagnostic. In particular, B05's CAD 300.00 reserve subtotal provides no assurance that the claim population is complete.

The manifest records financial findings and population or linkage failures at blocking severity because they keep required results or the run open. Finding labels describe these development examples. Production rule IDs remain for later definition. The existing specification makes the authoritative claim-count result indeterminate for B02's unresolved duplicate and B03/B06's unresolved eligibility. Their four observed distinct claim IDs are recorded separately. Each case's policy-term count is five and matches its independent control.

I01 illustrates the information available from aggregate controls. Identifying the two offsetting errors requires an independent record-level source. Its `expected_findings` list is empty under the current controls. Likewise, B04's aggregate variances cannot locate C003 as the erroneous record. The known edited cells in this development manifest provide the reference for fixture checks.

The tests inspect fixture cells, headers, types, number formats, physical rows, distinct keys, fixed diagnostics and expected outcomes. They check all unchanged cells, byte-identical copies of unaffected workbooks, original golden workbook hashes and reproduction from the golden source. The generator reads the fixed manifest and applies only its edits. The source reference and expected outcomes remain fixed.

Run the checks from the repository root with `python -m pytest -q`. The verified environment is Python 3.13.5, openpyxl 3.1.5 and pytest 8.3.4.

Commands executed on 2026-12-20 are recorded below.

| Command | Result |
| --- | --- |
| `python scripts/generate_development_cases.py tests/fixtures/development` | Created 21 workbook copies in seven case directories. |
| `python -m pytest -q` | 44 passed in 8.12 seconds, including 34 Phase 1B checks and the 10 existing Phase 1A checks. |

For regeneration into a fresh location, use `python scripts/generate_development_cases.py "$env:TEMP/actucheck-phase1b-review"` in PowerShell. Existing case directories cause the command to stop before copying files. XLSX package timestamps can change regenerated file hashes. Compare cell contents and formats for reproduction and use the recorded golden hashes for source identity.

Open the workbook copies within each case directory in Excel to inspect the rows listed above. These fixtures are development evidence. Passing fixture-integrity tests establishes the prescribed examples and their preservation. Verification of the future validation, cleaning and reconciliation engine requires later implementation and application tests.
