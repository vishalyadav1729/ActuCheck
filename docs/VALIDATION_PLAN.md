# Validation plan

The project brief confirms independent expected results, golden and deliberately corrupted data, unit and integration tests, SQL or Excel verification, boundary and regression tests, error-detection metrics, reproducibility and productivity measurement. Property-based and mutation testing are conditional. The procedures and release gates below are **proposed** until approved.

## Data validation and software verification

| Activity | Question | Evidence |
| --- | --- | --- |
| Input-data validation | Does this submission meet approved schema, business and reconciliation rules? | Run manifest, exception records, eligible row counts, computed and control amounts, and review decisions. |
| Software verification | Does ActuCheck reliably implement those rules and calculations? | Independent expected results, reference calculations, automated test results, fault-detection metrics and reproducibility results. |

A submitted workbook can fail validation while the software behaves correctly. A matching control can coexist with row errors or offsetting discrepancies. Verify record-level outcomes, inclusion decisions and financial totals.

## Independent expected results

1. Freeze a reviewed set of rule IDs, definitions, financial bases and tolerances before writing expected results for that version.
2. Design small golden cases manually. Write expected source-level findings, links, eligible rows, totals and variances with a hand calculation or a reviewed, separately written Excel or SQL reference. Store the inputs, expectations and derivation together with a version and reviewer.
3. Use independently prepared controls as a fixture input. Calculate expected application totals separately from the application and include cases where the authoritative control intentionally differs. In the reference calculation, start from the raw fixture or an independently prepared transcription. Rebuild the eligible population and join independently of ActuCheck's cleaned exports or helpers.
4. For SQL, store money as integer minor units and compare with exact arithmetic. For Excel, use integer minor units within a verified exact range for the reference workbook. Check key cardinality, metric basis, scope and missing values before aggregating.
5. Have the owner or designated reviewer check the derivation before treating results as golden. Changes to expectations require a documented rule change or a correction supported by independent evidence. Retain earlier versions to make changes traceable.

The reference results include policy earned premium, claim-level cumulative paid, case reserve, reported incurred, and the difference from each independent control. Include eligible record counts and review expected totals both by metric and by underlying record.

## Test design

| Layer | Proposed coverage |
| --- | --- |
| Unit | Required values and cell types, IDs with leading zeroes, date and amount parsing, eligibility per metric, duplicate classification, validation rules, exact sums, and variance status. |
| Golden integration | Read all three workbook types through the CLI and verify the expected findings, joins, exact totals, dispositions and audit output against the independent reference. |
| Deliberate corruption | Start from reviewed golden cases and inject controlled faults individually and in combinations. Record the expected finding, scope, impacted records and financial consequence before running the application. Keep clean and valid-but-unusual controls in the evaluation set. |
| Boundaries | Exercise both sides of coverage start and end, same-day loss and report, valuation cutoff, historical terms, period mismatches, zero and excess precision, signed adjustments, absent values, identical and conflicting duplicates, and overlapping terms. |
| Failures and integrity | Exercise unreadable or incomplete files, repeated headers, ambiguous mappings, missing or repeated controls, mismatched financial bases, unusable claim links, stale approvals and interrupted output. Verify unchanged input hashes, accurate failure status, and source lineage. |
| Regressions | Keep a minimal independent fixture for each confirmed defect. Run the checks through the same entry point and observed output that previously failed. |
| Property-based, if justified | Consider Hypothesis for row-order independence of financial results and normalized findings, exactly-one coverage boundary behavior, conservation of signed sums over partitions, and stable canonical mapping when normalization is reapplied. Preserve the seed or minimal reproduction when a property fails. |
| Mutation, optional | Once the suite is stable, check whether deliberate rule changes such as flipping a coverage boundary or dropping a sign are detected. Review surviving mutations against the approved behavior. |

Include cases with offsetting errors that leave the grand total unchanged, a valid signed adjustment, a report date after valuation, a duplicated control key and a missing historical policy term. Verify that a partial subtotal can never be recorded as a match. Include a correction that changes metric eligibility and verify the rerun and approval evidence.

## Precision, recall and error analysis

- Label the evaluation cases before execution at the finding level. Match on rule ID and stable fixture record IDs, or on rule ID and the affected key set for group findings. Use fixture workbook roles and row IDs to keep label matching stable when a file hash changes. Include expected outcomes for legitimate business reviews.
- A true positive is a matching labeled finding, a false positive is an unexpected finding, and a false negative is a missing expected finding. Count repeated emissions for the same label once as a detection and report emission duplicates as a reporting defect. Report erroneous blocking of a valid or review-only row as a severity error and review its financial impact.
- Report precision as `TP / (TP + FP)` and recall as `TP / (TP + FN)`. Show counts, denominators and results by rule and overall, and mark a metric undefined when its denominator is zero. Review false positives and false negatives individually for causes, business impact and corrective action.
- Keep a labeled evaluation set apart from cases used to revise rules. Publish case composition and limits of the synthetic evidence. Proposed release gate calls for exact expected financial totals and statuses on golden cases, all labeled blocking findings in the acceptance suite to be detected, and no false blocking of valid boundary or signed-adjustment cases. Approve broader precision and recall targets after reviewing the baseline and the number of labeled cases.

## Reproducibility and productivity

- Rerun the same inputs, configuration, approvals and software version in a clean output folder. Compare normalized findings, eligible rows, amounts, statuses and audit content. Exclude the execution-specific IDs, timestamps and paths listed in the specification. Capture input and approval hashes, Python and dependency versions, commands and reference versions.
- Compare a documented manual Excel or SQL workflow with ActuCheck on matched task sets. Include source preparation, validation, reconciliation, reviewer time, exception disposition, reruns, and final report completion. Record setup and development effort separately from per-run effort.
- Alternate the order or use comparable cases to reduce the learning effect. Report case sizes, error mix, participants, trial count, hands-on minutes and elapsed time. Show accuracy and review burden alongside time saved. Use `(manual time - assisted time) / manual time` when the manual time is greater than zero.
- Count a run as time-saving only when the same approved accuracy criteria are met. Treat a small trial as a portfolio demonstration and state its sample limits.
- When evaluating AI-generated code, log which change was assisted, the accepted rule or task, review and rework time, independent tests run, and any defects found before and after review. Apply the same verification gates to AI-assisted changes. Later AI mapping or narration features require their own reviewed examples, approval evidence and checks against deterministic outputs.

## Release evidence

The release record includes versions, commands, reference calculations, golden and corruption results, independent financial comparisons, reproducibility checks, detection metrics, benchmark results and documented open issues. The owner reviews unresolved financial discrepancies, false negatives and approval decisions before accepting the release.
