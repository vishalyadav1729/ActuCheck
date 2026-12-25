# Decision log

**Confirmed** records a constraint from the brief or Phase 0 review. **Approved** records an explicit owner decision. **Proposed** records a recommendation for further review. The project owner, Vishal Yadav, recorded the initial approvals on 2026-12-17 in *ActuCheck — Owner Approval and Phase 1A*. Later entries record their decision date and source.

## D01 — Phase 0 scope and implementation gate

**Confirmed.** Use synthetic personal auto data and the three Excel workbook roles. Deliver planning documents in Phase 0. Application implementation, dataset generation and dependency installation start after owner approval. Git commits and GitHub pushes require explicit permission.

**Approved 2026-12-17.** Start Phase 1A with the project foundation, canonical workbook templates, the specified golden fixture and fixture-integrity checks. The owner will review the workbooks before authorizing further implementation. See the [roadmap](ROADMAP.md).

## D02 — Local deterministic Python workflow

**Approved 2026-12-17.** Use the local deterministic Python architecture. Use openpyxl and pytest for Phase 1A, with independently specified reference results.

**Proposed implementation details.** Build the CLI with versioned rules and use pandas selectively where warranted. Write audit evidence and CSV or JSON reports to local run folders and deliver user-facing workbooks and the HTML validation report incrementally. Add Hypothesis if specific test properties justify it.

**Alternatives considered.** A Streamlit-first workflow adds interface work before rule behavior is established. SQLite as primary storage adds schema and lifecycle work before persistent history is needed. The planned components cover local intake, review, reconciliation and reporting. Evaluate additional components against a demonstrated need.

**Further review.** Confirm detailed report and approval requirements. Schedule Streamlit after benchmarking and review any SQLite need later.

## D03 — Claim grain and valuation inventory

**Approved 2026-12-17.** Use one consolidated row per claim per closing valuation, with stable claim IDs for the portfolio. Include relevant open, closed and previously reported claims in the declared closing inventory. Use one policy-term row per reporting period and include historical terms needed for linkage. Use the canonical keys and match the reference case on policy ID and loss date.

**Alternatives considered.** Claim coverage or claimant rows retain more granularity and require additional identifiers and allocation rules. Claim transaction rows support payment movement but need transaction identifiers, posting dates and a reserve balance source. The snapshot gives the smallest data model that supports the proposed valuation controls.

**Further review.** Confirm source-specific reopened claim handling and inventory completeness for later cases.

## D04 — Financial basis and control metrics

**Approved 2026-12-17.** Reconcile monthly earned premium as a period flow, paid indemnity and reported incurred as cumulative measures, and outstanding indemnity case reserves as a closing balance. Reported incurred equals cumulative paid indemnity plus outstanding case reserve. Use gross indemnity, exclude recoveries, reinsurance, loss adjustment expenses and IBNR, and preserve legitimate signed payment reversals and premium adjustments under documented rules. Use independent controls of the same basis as each metric. Monthly loss ratios, calendar-period incurred movement and budget variance analysis are outside the current scope.

**Alternatives considered.** Net-paid controls require compatible recovery amounts and definitions. Transaction-period payments and incurred movement require posting data or separately specified snapshot movement. A broader incurred measure would require expanded components and controls. The proposed basis fits a single claim valuation and uses source-supplied period premium.

## D05 — Reporting periods and coverage boundaries

**Approved 2026-12-17.** Run one synthetic personal auto portfolio, one calendar month and CAD at a time. Reporting and coverage intervals are start-inclusive and end-exclusive. Use the last calendar day of the reporting month as the claims valuation date, through close of that day. Retain earlier losses in the declared closing inventory. Attribute premium and exposure to the source's reporting period.

**Alternatives considered.** Inclusive end dates are possible with an explicit conversion rule. Accident-period, report-period and transaction-period views need their own definitions, populations and controls. The proposed boundary gives adjacent periods a single shared cutoff with unambiguous date membership.

**Further review.** Define detailed late, backdated and cancellation cases before implementing their treatment.

## D06 — Duplicate definitions and disposition

**Approved 2026-12-17.** Require human approval for duplicate disposition. Distinguish full-row repeats from conflicting records on the same declared key. Preserve the source rows and hold dependent metrics indeterminate while disposition is unresolved. The canonical policy key allows a policy ID to recur across distinct terms.

**Alternatives considered.** Automatically dropping full-row repeats saves review time but can hide an incorrect key or an erroneous merge. Keeping all keyed duplicates can inflate totals. The proposed workflow retains the evidence and lets an owner confirm which records are in scope.

**Further review.** Confirm permitted dispositions and their evidence before implementing application of approved changes.

## D07 — Signed amounts and review

**Approved 2026-12-17.** Preserve legitimate signed premium adjustments and payment reversals under documented rules. Distinguish negative payment transactions from negative cumulative paid balances and reserve releases from negative ending reserve balances. Flag unusual balances for investigation and require human approval for consequential changes.

**Alternatives considered.** Rejecting every negative would discard legitimate reversals and adjustments. Accepting every negative without a finding would conceal unusual balances. The proposed workflow preserves arithmetic while making doubtful signs visible.

**Further review.** Establish field-specific eligibility and review rules for signed values and exposure adjustments before implementation.

## D08 — Currency, precision and tolerance

**Approved 2026-12-17.** Use CAD and compare exact integer cents with zero tolerance. Use comparable controls whose period, population, currency, basis and applicable valuation agree. An exclusion that changes the population requires equivalent independent control scope before verification. Phase 1A retains the owner-supplied exposure values at six decimal places in vehicle-years.

**Alternatives considered.** A documented tolerance could accommodate different approved rounding approaches. Currency conversion adds rates, valuation conventions and new controls. The exact comparison is interpretable if all inputs follow a shared basis and precision.

## D09 — Correction approval and independent validation

**Approved 2026-12-17.** Require human approval for consequential corrections and final dataset release. Require mutation testing of selected critical logic, detection of every known critical blocking error in the acceptance suite, and initial overall precision and recall each of at least 95%. The owner retains the blind evaluation dataset outside the coding agent's accessible workspace.

**Proposed implementation details.** Key corrections to the source version and original value, retain before and after values and rerun applicable rules. Preserve unresolved evidence and require source evidence for missing amounts or identifiers. Prohibit changes made solely to force reconciliation. Use repeatable checks and the three-workflow productivity benchmark as release evidence.

**Alternatives considered.** Editing input workbooks loses transformation provenance. Using application output to create golden expectations can reproduce its faults in the tests. Explicit corrections and independent references preserve the evidence needed for review.

**Further review.** Confirm the approver workflow, evidence retention, specific critical mutations and evaluation case mix in the [validation plan](VALIDATION_PLAN.md). Change approved expectations only with documented independent justification and explicit owner approval.

## D10 — Population completeness

**Approved 2026-12-17.** Require independent expected policy-term and claim counts in the control workbook. Count historical linkage-only policy terms and every claim in the declared closing inventory. Compare independently expected identifiers in suitable synthetic acceptance cases. Keep affected financial reconciliation indeterminate when population completeness or eligibility is unresolved.

**Alternatives considered.** Financial totals alone miss zero-dollar omissions and offsetting errors. Counts catch some population problems and can still agree when an expected record is replaced by another. Use row-level rules, linkage checks and expected identifier sets to test those cases.

**Further review.** Confirm the source-specific evidence for counts and acceptance identifier sets in later cases.

## D11 — Required AI capabilities

**Approved 2026-12-17.** AI-assisted schema mapping and exception reporting remain required for final release. External AI API access remains deferred until separately authorized.

**Confirmed.** The final portfolio release requires AI-assisted interpretation of unfamiliar schemas and mapping suggestions, plus plain-language exception explanations and audit summaries. Financial calculations, transformations, reconciliation and approved rules remain deterministic. Ambiguous or consequential suggestions require human review. Keep arbitrary generated code out of workbook processing. External API integration requires explicit authorization.

**Proposed.** Pass structured schema observations to the mapping feature and verified findings and results to the reporting feature. Use the existing approval and reporting workflow. Test actual AI feature outputs against independently expected mappings, ambiguity labels and narrative facts.

**Review.** Confirm the integration approach before Phase 5 and authorize external API use separately if selected.

## D12 — Separate public-data demonstration

**Approved 2026-12-17.** Keep core development and independent verification synthetic. Permit a separate later demonstration with appropriately licensed, anonymized public insurance datasets after checking field coverage and measurement definitions. Apply only supported rules and document unavailable and unsupported checks. Phase 1A excludes public dataset downloads, redistribution and integration.

## D13 — Phase 1A acceptance and Phase 1B authorization

**Approved 2026-12-20 by the project owner, Vishal Yadav.** In *ActuCheck — Phase 1B: Controlled Development Cases*, the owner accepted the committed golden workbooks, fixed reference values, hashes and fixture-integrity tests for their stated scope. Preserve those golden files and create separate copies for the six specified development cases and one offsetting-error illustration. Keep controls unchanged. Record the exact changes and independently specified outcomes in the [development manifest and guide](../tests/fixtures/development/README.md).

The cases demonstrate missing premium, an exact claim duplicate, a missing policy link, a computable payment variance, an omitted claim and an excluded coverage-end date. The offsetting illustration records an aggregate-control limitation whose identification would require independent record-level evidence. Stop after Phase 1B for owner review.

## D14 — Phase 1C fixture preparation

**Approved 2026-12-21 by the project owner, Vishal Yadav.** Prepare a modest synthetic development portfolio and five small acceptance candidates covering an inclusive coverage start, the day before an exclusive coverage end, a valid signed premium adjustment, an omitted zero-dollar claim and a substituted claim ID. Preserve all Phase 1A and 1B fixtures and expected results. Write a versioned reference with identifiers, links, findings, severity, counts, arithmetic and reconciliation outcomes before generating acceptance workbooks.

**Pending independent owner review.** The new [reference and Excel review guide](../tests/fixtures/phase1c/REVIEW_GUIDE.md) are candidate expectations. Their numerical values, labels, signed-adjustment interpretation and release remain subject to the owner's independent review. The owner retains the blind dataset outside the coding workspace. Phase 1C ends with the fixtures, reference, guide and fixture-integrity tests. Keep changes local and uncommitted.

## D15 — Phase 1C reference acceptance and Phase 2 authorization

**Approved 2026-12-21 by the project owner, Vishal Yadav.** The owner independently reviewed and accepted all five Phase 1C candidates as reference cases and authorized local workbook intake, validation, coverage linkage and exception reporting. This entry records the acceptance while preserving the versioned fixture files and their original preparation metadata.

Implement the canonical schemas, literal-cell validation, exact-cent parsing, source hashing, traceable findings and a local command with application tests through its normal entry point. Phase 3 covers approved corrections, count and financial comparisons and reconciliation outcomes. Keep this work local and uncommitted. External AI API access remains deferred.

## D16 — Remaining balance and population decisions

**Pending owner decision for Phase 3.** Determine financial eligibility from source evidence for negative cumulative paid balances, negative ending reserves and negative exposure adjustments. Phase 2 preserves these values and issues review findings under the [rule catalog](DATA_DICTIONARY.md#phase-2-rule-catalog). The accepted C03 signed premium adjustment retains its sign and its review finding.

Duplicate disposition and resolution of overlapping or invalid candidate terms require source-supported human decisions. The CLI retains the affected physical rows and candidate evidence. These unresolved cases remain visible in the exception report.

## D17 — Phase 2 acceptance and Phase 3 authorization

**Approved 2026-12-24 by the project owner, Vishal Yadav.** Phase 2 is accepted for its reviewed scope. Implement approved corrections, independent population checks, financial reconciliation and the four additional workbooks through the existing CLI. Preserve accepted fixtures, expected results and existing validation-only behavior. Production processing uses submitted inputs and optional inventories.

Require input-bound correction approvals, source evidence, explicit duplicate dispositions, comparable controls for population exclusions and explicit approval of the exact derived dataset version before release. Keep processing completion separate from dataset approval. Changes remain local and uncommitted.

## D18 — Proposed unresolved-review dependencies

**Proposed for owner review, 2026-12-24.** Hold negative cumulative paid balances as unresolved reviews for paid and incurred. Hold negative ending reserves for reserve and incurred. Hold negative exposure adjustments for earned premium. Keep the affected reconciliation status indeterminate, retain diagnostic subtotals and preserve independent population results when keys and scope are established. An independent reserve amount can be verified when only paid is missing or held, provided shared population and eligibility checks pass.

This conservative hold is implementation handling pending the owner's eligibility decision. It records no approval to include, exclude or change an unusual balance. Final dataset approval cannot override an unresolved hold.

## D19 — Phase 4 authorization and evaluation reference status

**Approved 2026-12-24 by the project owner, Vishal Yadav.** Begin comprehensive software verification and a reproducible HTML validation report. Establish a versioned evaluation specification before execution, run the real CLI, report finding-level detection metrics and exact comparisons, exercise eight specified mutations, and prepare an owner-run blind evaluator after freezing the candidate version.

**Pending independent review.** New mappings from accepted case narratives to stable rule IDs, physical source records and downstream findings are candidate evaluation expectations. Preserve accepted numerical values and explain mapping decisions in the evaluation specification. D16/D18 business eligibility decisions remain pending. Blind evaluation remains not evaluated until independently held data has actually been tested.
