# Data dictionary

The three workbook roles and synthetic personal auto scope are confirmed. The workbook layouts, field names, keys and accounting conventions below are **proposed**. The owner can record approvals or changes in the [decision log](DECISION_LOG.md).

## Common conventions

- One run covers one named personal auto portfolio, one approved currency and one reporting period. The portfolio label is required run metadata. All three extracts, including independently prepared controls, must cover the same declared population and scope.
- A reporting period is a non-overlapping interval with an inclusive start and an exclusive end. The valuation date is the final calendar day in that interval, with snapshots measured through close of that day. Use the period pair as the period key. Monthly or other reporting intervals can use the same model once the owner defines the permitted calendar.
- Dates are date-only values supplied as ISO `YYYY-MM-DD` text or genuine Excel dates without time-of-day. Identifiers are nonblank case-sensitive text. Preserve leading zeroes. Treat formatting that changes an identifier as a proposed mapping or correction.
- Use a three-letter currency code with two minor-unit decimal places in the proposed MVP. Parse approved decimal amounts exactly into integer minor units. Accept signed values and explicit zeroes. Block blank, nonnumeric or excess-precision amounts in the metrics that depend on them. The run makes no currency conversions.
- Required fields are marked **Yes** below. Empty or unparseable required values are findings. Worksheet names are supplied at intake. A physical source record is identified by workbook role, input hash, worksheet and row number. Store physical row identity even when a business key is missing.

## Policies workbook

One row per policy term in the run period, aggregated across the personal auto coverages included in the portfolio. Proposed primary key is `(policy_id, term_id, period_start, period_end)`. The term ID is unique within a policy. The extract includes terms with period financial activity and historical terms needed to link claims in the valuation inventory. A term with no period activity carries explicitly supplied zero premium and exposure. Confirm that the policy extract can provide this historical coverage.

| Field | Type | Required | Definition |
| --- | --- | --- | --- |
| `policy_id` | Text | Yes | Stable identifier for the policy across terms. |
| `term_id` | Text | Yes | Identifier for a distinct coverage term within a policy. |
| `coverage_start` | Date | Yes | First day covered under the term. |
| `coverage_end` | Date | Yes | First day outside coverage, reflecting the agreed effective termination date. It must be after `coverage_start`. |
| `period_start` | Date | Yes | Inclusive start of the reporting period containing the supplied policy amounts. |
| `period_end` | Date | Yes | Exclusive end of that reporting period. |
| `currency` | Currency code | Yes | Currency of earned premium. |
| `earned_premium` | Money | Yes | Earned premium allocated to the reporting period by the source. The run sums supplied amounts. |
| `earned_exposure` | Decimal | Yes | Source-supplied earned vehicle-years for the reporting period, with up to six decimal places proposed. Use exact decimals and review signed adjustments. |

Policy period rows may contain current-period adjustments tied to earlier terms. Use coverage ranges for claim linkage and the policy period fields for source-supplied premium adjustments. Overlapping terms for the same policy require review and block any claim for which the overlap makes its term ambiguous.

## Claims workbook

One row per claim at the run's closing valuation date, consolidated across included coverages, claimants and payment entries. Proposed primary key is `(claim_id, valuation_date)`, on the assumption that claim IDs are unique within the portfolio. A claim may appear again at a later valuation. Include open and closed reported claims in the declared control population, including relevant prior-period claims. Confirm the valuation inventory, cutoff and treatment of reopened claims before implementation.

| Field | Type | Required | Definition |
| --- | --- | --- | --- |
| `claim_id` | Text | Yes | Stable claim identifier within the portfolio. |
| `policy_id` | Text | Yes | Policy identifier used with the loss date to identify the covered term. |
| `loss_date` | Date | Yes | Effective date of the loss. |
| `reported_date` | Date | Yes | Date the claim was first reported. Expected on or after the loss date and on or before the valuation date. A violation requires resolution before affected claim totals can be verified. |
| `period_start` | Date | Yes | Inclusive start of the reporting period associated with the snapshot. |
| `period_end` | Date | Yes | Exclusive end of that reporting period. |
| `valuation_date` | Date | Yes | Closing date through which cumulative payments and ending reserves are measured. |
| `currency` | Currency code | Yes | Currency of paid loss and reserve amounts. |
| `paid_loss_to_date` | Money | Yes | Cumulative paid indemnity through the valuation date on the approved recovery basis. |
| `case_reserve` | Money | Yes | Outstanding indemnity case reserve at the valuation date. |
| `claim_status` | Enum | Yes | Proposed values `open`, `closed` and `reopened`, evaluated as of valuation. A closed claim with a nonzero reserve is a review finding. |

**Policy relationship.** Match the claim to the run's policy records on `policy_id` and `coverage_start <= loss_date < coverage_end`. Exactly one valid candidate is required. A loss can predate the run period and still be included in the valuation snapshot. A failed match keeps the relevant claims reconciliation indeterminate until resolved.

## Financial control totals workbook

One row per required metric on its approved basis in the run scope. Proposed primary key is `(period_start, period_end, currency, metric)`. The metric determines the expected basis and valuation convention. A repeated metric with a second basis or a different valuation for the same key is an ambiguous control. The control workbook or related run metadata records its independent source reference.

| Field | Type | Required | Definition |
| --- | --- | --- | --- |
| `period_start` | Date | Yes | Inclusive start of the control period. |
| `period_end` | Date | Yes | Exclusive end of the control period. |
| `currency` | Currency code | Yes | Currency of the supplied amount. |
| `metric` | Enum | Yes | One of the four required financial metrics below. |
| `basis` | Enum | Yes | Expected measurement basis for the metric, as listed below. |
| `valuation_date` | Date | Conditional | Required at period close for claims metrics. Leave blank for period earned premium. |
| `control_amount` | Money | Yes | Independently supplied signed amount for the declared scope. |
| `control_source_ref` | Text | Yes | Reference to the independent source record or reference calculation used to supply the amount. |

| Required metric | Expected basis | Computed amount in the declared scope |
| --- | --- | --- |
| `earned_premium` | `period_total` | Sum of eligible policy earned premium supplied for the period. |
| `paid_loss_to_date` | `cumulative_at_valuation` | Sum of cumulative paid loss on eligible claim snapshots at period close. |
| `case_reserve` | `balance_at_valuation` | Sum of outstanding case reserves on eligible claim snapshots at period close. |
| `reported_incurred_loss` | `cumulative_at_valuation` | Sum of cumulative paid loss plus outstanding case reserve for each claim snapshot eligible for both components at period close. |

For the first release, financial controls cover money only. Earned exposure is validated and can be summarized separately in vehicle-years. If an entire metric has no eligible rows, verify source-population completeness before treating the computed amount as zero.

## Accounting decisions for owner approval

- **Claim grain and population** ([D03](DECISION_LOG.md#d03--claim-grain-and-valuation-inventory)). Approve the claim-level snapshot and determine whether the available claim ID is unique and whether the inventory includes historic, closed and reopened claims. Confirm historical policy-term availability. Coverage, claimant and transaction detail would require a revised schema and controls.
- **Financial basis** ([D04](DECISION_LOG.md#d04--financial-basis-and-control-metrics)). Confirm indemnity-only scope. The proposal uses paid amounts gross of recoveries, incorporates payment reversals on the same basis, and excludes recoveries, reinsurance, loss adjustment expenses and incurred but not reported reserves (IBNR) from the reconciled measures. Confirm the reserve basis, component scope and independent availability of each control. Reported incurred is a valuation measure calculated as paid to date plus outstanding case reserve.
- **Periods and cutoff** ([D05](DECISION_LOG.md#d05--reporting-periods-and-coverage-boundaries)). Confirm the calendar, effective cancellation convention, valuation cutoff, treatment of late or backdated activity and source period allocation. Earned premium and exposure are period flows supplied by the source. Paid and incurred are cumulative at the cutoff and reserve is a closing balance. Calendar-period paid or incurred movement would need approved transaction posting data or a separately specified comparison of successive snapshots.
- **Duplicates** ([D06](DECISION_LOG.md#d06--duplicate-definitions-and-disposition)). A full-row repeat shares a business key and the same canonical business field values. A conflicting duplicate shares the key with different canonical values. Both are flagged with every source reference and remain unresolved until an approved disposition establishes which data to use. Equal amounts on different business keys can be legitimate.
- **Signed transactions** ([D07](DECISION_LOG.md#d07--signed-amounts-and-review)). Preserve signs and route unexpected negative amounts for review under approved rules. Payment reversals, premium adjustments and reserve releases can be legitimate. In this snapshot model, a reserve release is a change in balance across valuations. An unusual negative ending reserve merits review under the agreed accounting policy. Recovery entries require an agreed basis before inclusion.
- **Currency and reconciliation** ([D08](DECISION_LOG.md#d08--currency-precision-and-tolerance)). Confirm the currency, exact minor-unit comparison, eligible population, exposure precision and handling of approved exclusions. Flag both ineligible rows and any dependence of financial totals on their resolution.
