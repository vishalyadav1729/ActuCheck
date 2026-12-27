# Data dictionary

## Phase 5A schema and narrative metadata

The canonical field names, types, accounting conventions and eligibility rules below remain unchanged. Unfamiliar headers can use an explicitly supplied approved mapping under [contracts v1](AI_CONTRACTS.md). Every required canonical header must have one source column. Role-incompatible targets and duplicate targets are invalid; controls retain headers for conditionally blank values. Source label/position, role, selected worksheet, canonical dictionary and mapping version are bound to the reviewer record. Headers remain literal, identifiers text and money exact cents.

**MAP001 — blocking:** a submitted schema mapping is unapproved, malformed, stale, incomplete or incompatible. The selected role remains unavailable; reports retain the rejected mapping audit and source evidence where readable. Existing canonical-header findings remain in use when no mapping is submitted. INT007 continues to identify approved-but-unmapped extra columns, which are excluded from canonical processing. No mapping transforms values or supplies missing data.

The local AI workflow has separate review issue codes (AI_MALFORMED_RESPONSE, AI_MAPPING_REVIEW, AI_DUPLICATE_TARGET, AI_UNKNOWN_EVIDENCE, AI_UNSUPPORTED_CLAIM, AI_INCONSISTENT_CLAIM, AI_UNCITED_TEXT_FACT and AI_UNCITED_TEXT_AMOUNT). These describe drafts, not new insurance eligibility rules. They are not retroactively added to the frozen Phase 4 evaluation catalog. Structured monetary claims use exact integer cents or null. Financial/population status, severity and source pointers come from deterministic evidence. Every free-text draft still requires human review.

The versioned response may carry a confidence number; it is uncalibrated and supplies no approval. Mapping and explanation approvals are distinct from correction, duplicate, exclusion and exact-version dataset approvals. D16/D18 eligibility remains unresolved.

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
| `earned_exposure` | Decimal | Yes | Source-supplied earned vehicle-years for the reporting period, with up to six decimal places. Use exact decimals and review signed adjustments. |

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

## Phase 2 parsing conventions

Canonical header names are exact and case-sensitive. Structural header failures block parsing of that workbook role. Extra headers receive informational findings and their fields are excluded. Ignore wholly blank canonical data rows while retaining Excel row numbers for every populated record.

Identifiers remain nonblank text with their original case, whitespace and leading zeroes. Dates accept exact ISO text or genuine Excel dates at midnight. Money accepts finite numeric cells or plain signed decimal text with at most two decimal places. Numeric worksheet literals are read exactly from the selected sheet's XML before converting to integer cents. Exposure accepts up to six decimal places. Counts require nonnegative integers in numeric cells. Boolean values, Excel errors, excess precision and formulas in canonical data fields are invalid.

Duplicate classification uses the declared business key and canonical parsed business values. A key group whose records all agree is an exact duplicate group. A key group with differing values is conflicting. Preserve all physical source rows. Linkage checks depend on identifiers, coverage and reporting scope. A policy's missing premium blocks premium validation while its coverage evidence can still establish a claim link.

The accepted Phase 1C references retain their preparation-time status inside their fixed files. Owner acceptance is recorded in D15 of the decision log.

## Phase 2 rule catalog

Rule version `phase2-v1` uses the IDs below. Field-specific explanations and source evidence accompany every finding.

| Rule | Severity | Meaning |
| --- | --- | --- |
| INT001 | Blocking | Workbook bytes or XLSX contents cannot be read. |
| INT002 | Blocking | The selected input does not have the required XLSX extension. |
| INT003 | Blocking | The selected worksheet is missing. |
| INT004 | Blocking | A canonical header is missing. |
| INT005 | Blocking | A header is duplicated. |
| INT006 | Blocking | A populated header contains a formula or a non-text value. |
| INT007 | Informational | An extra column is excluded. |
| VAL001 | Blocking | A required value is blank. |
| VAL002 | Blocking | A canonical data cell contains a formula. |
| VAL003 | Blocking | A value has an invalid type, date format, decimal precision or Excel error. |
| VAL004 | Blocking | An enum value or currency is unsupported. |
| VAL005 | Blocking | A reporting-period field differs from the selected month. |
| VAL006 | Blocking | A supplied valuation differs from month-end. |
| VAL007 | Blocking | Coverage dates or loss/report/valuation order is invalid. |
| VAL008 | Blocking | An exact duplicate business-key group requires disposition. |
| VAL009 | Blocking | A conflicting business-key group requires disposition. |
| VAL010 | Review | Policy terms overlap. |
| CTL001 | Blocking | A control field that must be blank is populated. |
| CTL002 | Blocking | A control metric uses an incompatible basis. |
| CTL003 | Blocking | A required control metric row is missing. |
| LNK001 | Blocking | No policy term covers the loss date for this policy ID. |
| LNK002 | Blocking | Policy input or candidate evidence cannot establish a valid unique term. |
| LNK003 | Blocking | Several valid policy terms cover the loss. |
| REV001 | Review | A supplied premium adjustment is negative. |
| REV002 | Review | Cumulative paid indemnity is negative. |
| REV003 | Review | An ending case reserve is negative. |
| REV004 | Review | Earned exposure is negative. |
| REV005 | Review | A closed claim has a nonzero reserve. |

Negative balances and exposure, overlapping terms and duplicate dispositions require source-supported reviewer decisions. The accepted signed premium example remains a review finding with its amount preserved. Financial eligibility decisions and reconciliation follow in Phase 3.

## Phase 3 comparisons and approval records

Phase 3 is enabled explicitly with `--reconcile`. The [CLI guide](CLI_GUIDE.md#phase-3-optional-documents) defines version 1 optional JSON inventories, correction actions and release approval. These are submitted run inputs. Accepted fixture references remain confined to verification.

Physical input data rows, active derived rows and observed distinct identifiers are diagnostics separate from verified populations. Policy-term identifiers are `(policy_id, term_id)` within the selected month. Claim identifiers are claim IDs at closing valuation. Compare unique keys and scope independently of missing monetary fields. Unresolved duplicates, invalid population scope, required claim eligibility or identifier membership prevent verification. A known count difference on an otherwise established population is a variance. Contradictory independent inventories and count controls are indeterminate.

| Metric | Shared dependencies | Field-specific dependencies |
| --- | --- | --- |
| Earned premium | Established policy-term population, term key, coverage and reporting scope, comparable independent control | Earned premium on every active term; proposed unresolved hold for negative exposure |
| Cumulative paid indemnity | Established claim population, valid claim status and coverage link, reporting/valuation scope, comparable independent control | Parsed paid to date on every claim; proposed unresolved hold for negative cumulative paid |
| Closing case reserves | Established claim population, valid claim status and coverage link, reporting/valuation scope, comparable independent control | Parsed ending reserve on every claim; proposed unresolved hold for negative ending reserves |
| Reported incurred | Established claim population and eligibility, comparable incurred control | Both parsed paid and reserve on every claim; holds for either unresolved negative component |

Financial controls are compared independently. A missing paid control does not invalidate a valid incurred control when the underlying paid/reserve data and shared eligibility are established. Missing paid data makes incurred indeterminate while leaving a valid independent reserve comparison available.

Reported incurred is the exact sum of paid plus reserves. Verified monetary values use integer CAD cents and zero tolerance. Signed variance is verified amount minus control. Indeterminate results have no verified amount or variance. Diagnostic CAD subtotals contain parsed amounts from rows whose currency is established as CAD. Foreign or unknown currencies remain in evidence and block affected results. Incurred diagnostics use rows with both parsed components. Subtotals retain signs and unresolved duplicate contributions.

| Rule | Severity | Phase 3 meaning |
| --- | --- | --- |
| COR001 | Blocking | Reviewer document cannot be read or has an invalid version/JSON structure. |
| COR002 | Blocking | Correction batch is stale, incomplete, conflicting or lacks comparable exclusion controls. |
| INV001 | Blocking | Submitted identifier inventory is invalid or scope-incompatible. |
| POP001 | Blocking | A known population-count variance exists. |
| POP002 | Blocking | The authoritative population result is indeterminate. |
| POP004 | Blocking | An independently expected identifier is missing. |
| POP005 | Blocking | An unexpected identifier is present. |
| POP006 | Blocking | Independent count and identifier inventory disagree. |
| REC001 | Blocking | A verified financial amount differs from its independent control. |
| REC002 | Blocking | Financial reconciliation is indeterminate. |
| APR001 | Blocking | Exact-version dataset release approval is invalid or its required checks/review acknowledgements are incomplete. |

Reviewer records bind original input hash, worksheet, physical row and field or complete row values. Corrections, duplicate dispositions and population exclusions are audited before and after application on a derived copy, followed by revalidation. Population exclusions require independently comparable submitted controls and scope references. The workflow supplies no balancing adjustment.

Derived datasets start provisional. A completed processing receipt records the artifact bundle and hashes. Release approval additionally binds the exact canonical dataset version and acknowledges required reviews after checks pass. D18's unresolved-review holds are proposed handling pending owner eligibility decisions.

## API budget evidence units ? D34

API accounting uses integer nano-USD (1 USD = 1,000,000,000 nano-USD), separate from workbook CAD cents. Usage-based estimates are token counts multiplied by retained rates; unknown-usage conservative reservations are not confirmed charges. Confirmed supported pre-tax billing is reported separately by attempt and accounted using the greater of that charge and the existing estimate/reservation, avoiding double counting or unsupported release. Known fees count against the overall ceiling and conservatively the incremental allowance. Unknown invoice/fee amounts are marked unverified, not asserted zero. Persistent allowance usage includes every attempt after the owner-confirmed first-six-attempt baseline, across packets and retries. This changes no workbook field, eligibility, financial mapping or exact-cent reconciliation rule. See [budget controls](AI_BUDGET_CONTROLS.md).
