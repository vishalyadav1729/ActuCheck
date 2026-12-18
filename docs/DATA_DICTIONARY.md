# Data dictionary

The three workbook roles, synthetic personal auto scope and core accounting conventions are approved. Phase 1A uses the fields, row keys and measurement bases below for the canonical templates. See the [decision log](DECISION_LOG.md) for the scope of each approval and details reserved for later review.

## Common conventions

- One run covers one named synthetic personal auto portfolio, one calendar month and CAD. The portfolio label is required run metadata. All three extracts, including independently prepared controls, must cover the same declared population and scope.
- Reporting periods run from the first day of the month, inclusive, to the first day of the following month, exclusive. Coverage intervals likewise include the start and exclude the end. The claim valuation is measured through the close of the last calendar day of the reporting month. Use the period pair as the period key.
- Dates are date-only values supplied as ISO `YYYY-MM-DD` text or genuine Excel dates without time-of-day. Identifiers are nonblank case-sensitive text. Preserve leading zeroes. Treat formatting that changes an identifier as a proposed mapping or correction.
- Use `CAD` in the currency field. Parse monetary amounts exactly into integer cents. Accept signed values under documented rules and accept explicit zeroes. Block blank, nonnumeric or excess-precision amounts in the metrics that depend on them. Require evidence and approval for any correction.
- Required fields are marked **Yes** below. Empty or unparseable required values are findings. Worksheet names are supplied at intake. A physical source record is identified by workbook role, input hash, worksheet and row number. Store physical row identity even when a business key is missing.

## Policies workbook

One row per policy term in the run period, aggregated across the personal auto coverages included in the portfolio. The canonical primary key is `(policy_id, term_id, period_start, period_end)`. The term ID is unique within a policy. The extract includes terms in the declared monthly policy population, including terms with period financial activity and historical terms needed for claim linkage. Count each in-scope term once, including historical linkage-only rows with explicitly supplied zero premium and exposure. Distinct terms of a single policy have distinct keys.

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

One row per claim at the run's closing valuation date, consolidated across included coverages, claimants and payment entries. The canonical primary key is `(claim_id, valuation_date)`, with claim IDs unique within the portfolio. A claim may appear again at a later valuation. Include relevant previously reported claims in the declared control population, including open, closed and reopened claims through the cutoff.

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
| `paid_loss_to_date` | Money | Yes | Cumulative paid indemnity through the valuation date, gross of recoveries and including legitimate signed payment reversals under documented rules. |
| `case_reserve` | Money | Yes | Outstanding indemnity case reserve at the valuation date on the gross-of-recoveries basis. |
| `claim_status` | Enum | Yes | Canonical values `open`, `closed` and `reopened`, evaluated as of valuation. A closed claim with a nonzero reserve is a review finding. |

**Policy relationship.** Match the claim to the run's policy records on `policy_id` and `coverage_start <= loss_date < coverage_end`. Exactly one valid candidate is required. A loss can predate the run period and still be included in the valuation snapshot. A failed match keeps the relevant claims reconciliation indeterminate until resolved.

## Financial control totals workbook

One row per required financial or count metric on its specified basis in the run scope. The canonical primary key is `(period_start, period_end, currency, metric)`. The metric determines the expected basis and valuation convention. A repeated metric with a second basis or a different valuation for the same key is an ambiguous control. The control workbook or related run metadata records its independent source reference.

| Field | Type | Required | Definition |
| --- | --- | --- | --- |
| `period_start` | Date | Yes | Inclusive start of the control period. |
| `period_end` | Date | Yes | Exclusive end of the control period. |
| `currency` | Currency code | Yes | CAD run currency, also populated on count rows as part of the control key. |
| `metric` | Enum | Yes | One of the four financial or two population metrics below. |
| `basis` | Enum | Yes | Expected measurement basis for the metric, as listed below. |
| `valuation_date` | Date | Conditional | Required at period close for claims metrics and the claim count. Leave blank for earned premium and the policy-term count. |
| `control_amount` | Money | Conditional | Independently supplied signed amount for a financial metric. Leave blank for count metrics. |
| `expected_count` | Nonnegative integer | Conditional | Independently supplied unique in-scope record count for a population metric. Leave blank for financial metrics. |
| `control_source_ref` | Text | Yes | Reference to the independent source record or reference calculation used to supply the amount. |

| Required metric | Expected basis | Computed amount in the declared scope |
| --- | --- | --- |
| `earned_premium` | `period_total` | Sum of eligible policy earned premium supplied for the period. |
| `paid_loss_to_date` | `cumulative_at_valuation` | Sum of cumulative paid loss on eligible claim snapshots at period close. |
| `case_reserve` | `balance_at_valuation` | Sum of outstanding case reserves on eligible claim snapshots at period close. |
| `reported_incurred_loss` | `cumulative_at_valuation` | Sum of cumulative paid loss plus outstanding case reserve for each claim snapshot eligible for both components at period close. |

| Required population metric | Expected basis | Count in the declared scope |
| --- | --- | --- |
| `policy_term_count` | `reporting_population` | Unique in-scope `(policy_id, term_id)` pairs for the month, including historical linkage-only terms. |
| `claim_count` | `population_at_valuation` | Unique in-scope `claim_id` values at the closing valuation, including relevant previously reported claims. |

Count records with established keys and scope independently of monetary-field validity. Compare observed counts with controls and flag unresolved duplicates or uncertain scope even if the distinct counts match. Known missing or unexpected records and unresolved eligibility make affected monetary control results indeterminate. If a metric has no eligible rows, establish the applicable population and field completeness before accepting zero. For suitable synthetic acceptance cases, independently derive the expected policy-term and claim identifier sets and compare both ways for missing and unexpected keys. Matching counts and totals alone cannot detect substitutions, offsetting errors or invalid values. Earned exposure remains a separately validated and summarized quantity in vehicle-years.

## Canonical templates and fixture diagnostics

The Phase 1A workbooks use a single sheet for each role (`Policies`, `Claims`, `Controls`) with the field headers in row 1. The portfolio label is supplied as run metadata. The golden fixture's distinct policy count and total earned exposure are diagnostics recorded in its reference files. The canonical `Controls` sheet contains only the six metrics defined above.

## Accounting and review conventions

- Financial amounts use gross indemnity and exclude recoveries, reinsurance, loss adjustment expenses and incurred but not reported reserves (IBNR). Earned premium and exposure are monthly flows. Paid indemnity and reported incurred are cumulative. Outstanding case reserve is a closing balance.
- A full-row repeat shares a business key and the same canonical field values. A conflicting duplicate shares the key with different values. Preserve every source reference and require a recorded human disposition. Equal amounts on distinct business keys can be legitimate.
- Preserve legitimate signed premium adjustments and payment reversals under documented rules. A negative payment transaction can reduce cumulative paid. A reserve release reduces a reserve balance across valuations. Unexpected negative cumulative paid or ending reserve balances require investigation and recorded approval for any consequential correction.
- Reconcile comparable populations and financial amounts using exact integer CAD cents with zero tolerance. Verify count and key evidence independently of money values. An approved exclusion that changes the population requires a comparable control scope before a match can be verified.
