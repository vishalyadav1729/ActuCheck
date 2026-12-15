# Decision log

**Confirmed** records a constraint from the project brief. **Proposed** records a recommendation awaiting owner approval. For each approved or revised entry, record the owner, date, decision and any affected requirements. The accounting choices in D03–D08 require explicit review.

## D01 — Phase 0 scope and implementation gate

**Confirmed.** Use synthetic personal auto data and the three Excel workbook roles. Deliver planning documents in Phase 0. Application implementation, dataset generation and dependency installation start after owner approval. Git commits and GitHub pushes require explicit permission.

This makes the owner review of scope and financial semantics a gate before implementation. The [roadmap](ROADMAP.md) records the phase boundary.

## D02 — Local deterministic Python workflow

**Proposed.** Start with a local Python CLI, openpyxl intake, selective pandas use and versioned rules. Write a manifest and CSV or JSON reports to local run folders. Use pytest and an independent SQL or Excel calculation. Add Hypothesis only if specific test properties justify it.

**Alternatives considered.** A Streamlit-first workflow adds interface work before rule behavior is established. SQLite as primary storage adds schema and lifecycle work before persistent history is needed. The planned components cover local intake, review, reconciliation and reporting. Evaluate additional components against a demonstrated need.

**Review.** Approve the local CLI and run artifacts as the initial workflow, and defer optional UI, database and API integration to a later review.

## D03 — Claim grain and valuation inventory

**Proposed.** Use one consolidated row per claim per valuation, with stable claim IDs for the chosen portfolio. Include relevant open, closed and reopened claims through the reporting cutoff. Use one policy-term row per reporting period and include historical term rows needed for linkage. Match on policy ID and loss date.

**Alternatives considered.** Claim coverage or claimant rows retain more granularity and require additional identifiers and allocation rules. Claim transaction rows support payment movement but need transaction identifiers, posting dates and a reserve balance source. The snapshot gives the smallest data model that supports the proposed valuation controls.

**Review.** Confirm ID uniqueness, population completeness, historic term availability, reopened claim treatment and whether the chosen snapshot grain matches source and control definitions.

## D04 — Financial basis and control metrics

**Proposed.** Reconcile period earned premium plus cumulative paid loss, closing case reserve and cumulative reported incurred. Reported incurred is paid to date plus outstanding case reserve. Use an indemnity-only basis gross of recoveries, with signed payment reversals included. The scope excludes recovery receipts, reinsurance, loss adjustment expenses and IBNR. Verify each metric against a separately supplied control of the same basis.

**Alternatives considered.** Net-paid controls require compatible recovery amounts and definitions. Transaction-period payments and incurred movement require posting data or separately specified snapshot movement. A broader incurred measure would require expanded components and controls. The proposed basis fits a single claim valuation and uses source-supplied period premium.

**Review.** Confirm gross versus net treatment, reserve basis, covered components, reversal and recovery treatment, and independent control availability for every required metric.

## D05 — Reporting periods and coverage boundaries

**Proposed.** Run one portfolio, currency and period at a time. Treat reporting and coverage intervals as start-inclusive and end-exclusive. Use the last day of the reporting interval as the claims valuation date, through close of that day. Retain earlier losses in the agreed snapshot inventory. Attribute premium and exposure to the source's reporting period.

**Alternatives considered.** Inclusive end dates are possible with an explicit conversion rule. Accident-period, report-period and transaction-period views need their own definitions, populations and controls. The proposed boundary gives adjacent periods a single shared cutoff with unambiguous date membership.

**Review.** Confirm permitted reporting intervals, cutoff, effective cancellation dates, treatment of late and backdated activity, and whether transaction-period reconciliation is required for the first release.

## D06 — Duplicate definitions and disposition

**Proposed.** Distinguish full-row repeats from conflicting records on the same declared key. Record each source row, keep affected metrics indeterminate while disposition is unresolved, and apply an approved disposition to the derived dataset before rerunning validation.

**Alternatives considered.** Automatically dropping full-row repeats saves review time but can hide an incorrect key or an erroneous merge. Keeping all keyed duplicates can inflate totals. The proposed workflow retains the evidence and lets an owner confirm which records are in scope.

**Review.** Approve each business key, duplicate definition and the set of dispositions allowed, including retention of a specific row, a corrected identity or an exclusion supported by source evidence.

## D07 — Signed amounts and review

**Proposed.** Preserve negative and zero values and flag unusual cases for review. Include signed values when the row and amount meet the approved accounting basis and remain eligible. Escalate a conflict with that basis or an unresolved population decision for review before verification.

**Alternatives considered.** Rejecting every negative would discard legitimate reversals and adjustments. Accepting every negative without a finding would conceal unusual balances. The proposed workflow preserves arithmetic while making doubtful signs visible.

**Review.** Approve permitted signed amounts by field, the treatment of recoveries, and the circumstances where a negative closing reserve or exposure adjustment requires resolution.

## D08 — Currency, precision and tolerance

**Proposed.** Use one currency with two minor-unit decimals per run, compare exact integer minor units with zero tolerance, and retain up to six decimal places for exposure in vehicle-years. Use a comparable control only when period, population, currency, basis and valuation agree. An exclusion that changes the population requires an equivalent independently established control scope before a match can be verified.

**Alternatives considered.** A documented tolerance could accommodate different approved rounding approaches. Currency conversion adds rates, valuation conventions and new controls. The exact comparison is interpretable if all inputs follow a shared basis and precision.

**Review.** Confirm the currency, source precision, rounding and tolerance, eligible population and how agreed exclusions are reflected in the independent control totals.

## D09 — Correction approval and independent validation

**Proposed.** Accept a human-approved correction record keyed to the source version and original value, retain both values and rerun the applicable rules. Use independently prepared expected results, repeatable tests and documented manual-to-assisted benchmarks as release evidence.

**Alternatives considered.** Editing input workbooks loses transformation provenance. Using application output to create golden expectations can reproduce its faults in the tests. Explicit corrections and independent references preserve the evidence needed for review.

**Review.** Confirm the approver role, evidence retention, acceptable review outcomes and release gates in the [validation plan](VALIDATION_PLAN.md).
