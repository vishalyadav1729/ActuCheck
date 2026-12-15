# Decision log

**Confirmed** records a constraint from the brief or Phase 0 review. **Proposed** records a recommendation awaiting explicit owner approval. For each approved or revised entry, record the owner, date, decision and any affected requirements. The revised accounting and population recommendations in D03–D08 and D10 remain proposed.

## D01 — Phase 0 scope and implementation gate

**Confirmed.** Use synthetic personal auto data and the three Excel workbook roles. Deliver planning documents in Phase 0. Application implementation, dataset generation and dependency installation start after owner approval. Git commits and GitHub pushes require explicit permission.

This makes the owner review of scope and financial semantics a gate before implementation. The [roadmap](ROADMAP.md) records the phase boundary.

## D02 — Local deterministic Python workflow

**Proposed.** Start with a local Python CLI, openpyxl intake, selective pandas use and versioned rules. Write audit evidence and CSV or JSON reports to local run folders, and add user-facing workbooks and the HTML validation report incrementally. Use pytest and an independent SQL or Excel calculation. Add Hypothesis only if specific test properties justify it.

**Alternatives considered.** A Streamlit-first workflow adds interface work before rule behavior is established. SQLite as primary storage adds schema and lifecycle work before persistent history is needed. The planned components cover local intake, review, reconciliation and reporting. Evaluate additional components against a demonstrated need.

**Review.** Use the local CLI as the initial workflow, consistent with the Phase 0 review. Confirm the report and approval requirements. Schedule Streamlit after benchmarking and review any SQLite need later.

## D03 — Claim grain and valuation inventory

**Proposed.** Use one consolidated row per claim per valuation, with stable claim IDs for the chosen portfolio. Include relevant open, closed and reopened claims through the reporting cutoff. Use one policy-term row per reporting period and include historical term rows needed for linkage. Match on policy ID and loss date.

**Alternatives considered.** Claim coverage or claimant rows retain more granularity and require additional identifiers and allocation rules. Claim transaction rows support payment movement but need transaction identifiers, posting dates and a reserve balance source. The snapshot gives the smallest data model that supports the proposed valuation controls.

**Review.** Confirm ID uniqueness, population completeness, historic term availability, reopened claim treatment and whether the chosen snapshot grain matches source and control definitions.

## D04 — Financial basis and control metrics

**Proposed.** Reconcile monthly earned premium as a period flow, paid indemnity and reported incurred as cumulative measures, and outstanding indemnity case reserves as a closing balance. Calculate reported incurred as cumulative paid indemnity plus outstanding case reserve. Use an indemnity-only basis gross of recoveries and include legitimate signed payment reversals and premium adjustments under documented rules. The scope excludes recovery receipts, reinsurance, loss adjustment expenses and IBNR. Verify each metric against a separately supplied control of the same basis. Keep the monthly loss ratio out of scope because the proposed incurred numerator is cumulative and the earned premium denominator is monthly. Defer calendar-period incurred movement and budget variance analysis to possible extensions.

**Alternatives considered.** Net-paid controls require compatible recovery amounts and definitions. Transaction-period payments and incurred movement require posting data or separately specified snapshot movement. A broader incurred measure would require expanded components and controls. The proposed basis fits a single claim valuation and uses source-supplied period premium.

**Review.** Confirm gross versus net treatment, reserve basis, covered components, reversal and recovery treatment, and independent control availability for every required metric.

## D05 — Reporting periods and coverage boundaries

**Proposed.** Run one synthetic personal auto portfolio, one calendar month and CAD at a time. Treat reporting and coverage intervals as start-inclusive and end-exclusive. Use the last day of the reporting interval as the claims valuation date, through close of that day. Retain earlier losses in the agreed snapshot inventory. Attribute premium and exposure to the source's reporting period.

**Alternatives considered.** Inclusive end dates are possible with an explicit conversion rule. Accident-period, report-period and transaction-period views need their own definitions, populations and controls. The proposed boundary gives adjacent periods a single shared cutoff with unambiguous date membership.

**Review.** Confirm the calendar-month convention, cutoff, effective cancellation dates and treatment of late and backdated activity.

## D06 — Duplicate definitions and disposition

**Proposed.** Distinguish full-row repeats from conflicting records on the same declared key. Record each source row, keep affected metrics indeterminate while disposition is unresolved, and apply an approved disposition to the derived dataset before rerunning validation.

**Alternatives considered.** Automatically dropping full-row repeats saves review time but can hide an incorrect key or an erroneous merge. Keeping all keyed duplicates can inflate totals. The proposed workflow retains the evidence and lets an owner confirm which records are in scope.

**Review.** Approve each business key, duplicate definition and the set of dispositions allowed, including retention of a specific row, a corrected identity or an exclusion supported by source evidence.

## D07 — Signed amounts and review

**Proposed.** Preserve negative and zero values and flag unusual cases for review. Include signed values when the row and amount meet the approved accounting basis and remain eligible. Escalate a conflict with that basis or an unresolved population decision for review before verification.

**Alternatives considered.** Rejecting every negative would discard legitimate reversals and adjustments. Accepting every negative without a finding would conceal unusual balances. The proposed workflow preserves arithmetic while making doubtful signs visible.

**Review.** Approve permitted signed amounts by field, the treatment of recoveries, and the circumstances where a negative closing reserve or exposure adjustment requires resolution.

## D08 — Currency, precision and tolerance

**Proposed.** Use CAD per run, compare exact integer cents with zero tolerance, and retain up to six decimal places for exposure in vehicle-years. Use a comparable control only when period, population, currency, basis and valuation agree. An exclusion that changes the population requires an equivalent independently established control scope before a match can be verified.

**Alternatives considered.** A documented tolerance could accommodate different approved rounding approaches. Currency conversion adds rates, valuation conventions and new controls. The exact comparison is interpretable if all inputs follow a shared basis and precision.

**Review.** Confirm CAD and the exact-cent comparison, source precision, eligible population and how agreed exclusions are reflected in independent counts and financial control totals.

## D09 — Correction approval and independent validation

**Proposed.** Accept a human-approved correction record keyed to the source version and original value, retain both values and rerun the applicable rules. Label cleaned datasets provisional until applicable checks and approval establish approved status. Preserve unresolved rows as evidence. Require source evidence and approval to supply missing amounts or identifiers or resolve ambiguous duplicates. Prohibit changes made solely to force a reconciliation match. Use independently approved acceptance expectations, blind evaluation, selected critical mutation tests, repeatable checks and the three-workflow productivity benchmark as release evidence.

**Alternatives considered.** Editing input workbooks loses transformation provenance. Using application output to create golden expectations can reproduce its faults in the tests. Explicit corrections and independent references preserve the evidence needed for review.

**Review.** Confirm the approver role, evidence retention, blind dataset custody, selected critical mutations and release targets in the [validation plan](VALIDATION_PLAN.md). Change approved expectations only with documented independent justification and explicit owner approval.

## D10 — Population completeness

**Proposed.** Require independent expected policy-term and claim counts in the control workbook. Include historical linkage-only policy terms in the declared policy population and relevant previously reported claims at closing valuation. Compare independently expected identifiers in suitable synthetic acceptance cases. Keep affected financial reconciliation indeterminate when records are missing or unexpected, counts mismatch, or duplicates or eligibility remain unresolved.

**Alternatives considered.** Financial totals alone miss zero-dollar omissions and offsetting errors. Counts catch some population problems and can still agree when an expected record is replaced by another. Use row-level rules, linkage checks and expected identifier sets to test those cases.

**Review.** Confirm the population counted by each control and the independent sources for counts and acceptance identifier sets.

## D11 — Required AI capabilities

**Confirmed.** The final portfolio release requires AI-assisted interpretation of unfamiliar schemas and mapping suggestions, plus plain-language exception explanations and audit summaries. Financial calculations, transformations, reconciliation and approved rules remain deterministic. Ambiguous or consequential suggestions require human review. Keep arbitrary generated code out of workbook processing. External API integration requires explicit authorization.

**Proposed.** Pass structured schema observations to the mapping feature and verified findings and results to the reporting feature. Use the existing approval and reporting workflow. Test actual AI feature outputs against independently expected mappings, ambiguity labels and narrative facts.

**Review.** Confirm the integration approach before Phase 5 and authorize external API use separately if selected.
