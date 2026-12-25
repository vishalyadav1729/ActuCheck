# Evaluation specification v1

Prepared on 2026-12-24 before evaluation. The fixed [spec_v1.json](spec_v1.json) contains the source hashes, expected findings, links, membership, counts, cents, variances and statuses. Numerical expectations come from the accepted reference files. **The new rule/record mappings and verification scenarios are candidates pending independent review.**

The golden reference and C01–C05 form the acceptance cohort. B01–B06, I01 and the larger development portfolio form the development cohort. Their results must be presented separately. Overlapping source records across cases are reported as repeated case executions. They are a small, deliberately constructed sample.

## Finding identity and counting

A label identifies rule ID, workbook role, worksheet, physical Excel row, field and record identity. Policy identities use policy/term pairs. Claim identities use claim IDs. A control's identity is its metric. Inventory findings use the missing or unexpected identifier and document-level row 0. Severity is checked independently of label matching.

Count one true positive for each expected label emitted at least once. An unexpected unique label is one false positive. An absent expected label is one false negative. Repeated emissions of the same label are duplicate emissions, recorded separately. The two physical C001 rows in B02 are distinct expected labels, so they are two detections. Record related-source records independently and check them against the mapped affected records.

Precision is TP/(TP+FP) and recall is TP/(TP+FN). Preserve the numerator and denominator. A zero denominator gives an undefined metric. Severity mismatches do not change label counts, and fail the severity check. Report primary and downstream findings separately as well as pooled results because dependency findings share causes.

## Mapping decisions

| Case | Primary findings | Documented downstream findings |
| --- | --- | --- |
| Golden | None | None |
| B01 | VAL001, Policies row 4 earned_premium, P002/T01 | REC002 at Controls row 2 for earned premium. Counts and claim links remain established. |
| B02 | VAL008 at Claims rows 2 and 6, C001 | POP002 at Controls row 7 and REC002 at Controls rows 3–5. Duplicate disposition is unresolved. Preserve both physical rows and their related references. |
| B03 | LNK001 at Claims row 4 policy_id, C003 | POP002 at Controls row 7 and REC002 at Controls rows 3–5 because eligibility is unresolved. |
| B04 | REC001 at Controls rows 3 and 5 | None. The aggregate paid/incurred variances cannot identify C003 as the wrong record. |
| B05 | POP001 at Controls row 7 | REC002 at Controls rows 3–5. No identifier inventory is supplied, so the expected detection is the count variance. |
| B06 | LNK001 at Claims row 5 loss_date, C004 | POP002 at Controls row 7 and REC002 at Controls rows 3–5. The equal loss/reported dates create no date-order error. |
| C01/C02 | None | None. Valid boundaries must retain their coverage links. |
| C03 | REV001, Policies row 4 earned_premium, AP003/T01 | None. Retain the signed adjustment and matched comparisons. |
| C04 | POP004 for missing AC003 and POP001 at Controls row 7 | REC002 at Controls rows 3–5. The independent inventory is explicitly submitted. |
| C05 | POP004 for missing AC002 and POP005 for unexpected AC999 | POP002 at Controls row 7 and REC002 at Controls rows 3–5. Numeric counts agree while authoritative membership is unresolved. |
| I01 | None | None. Matching aggregates expose the documented need for independent record-level amounts. |
| Larger development portfolio | REV001, Policies row 4 earned_premium, DP003/T01 | None. Financial and population controls match. |

All mapped findings are blocking except REV001, which is a review finding. POP002 and REC002 are downstream uncertainty findings. POP001 is the independently established count variance. REC001 is the independently established financial variance. These mappings preserve the accepted values and distinguish causal findings from their propagation.

For aggregate findings, related records include the entire observed source population used in that metric. They identify the comparison's scope. B04's related records carry no attribution of the error to an individual claim. LNK001 in B06 additionally references P004/T01's excluded coverage end.

## Critical verification and mutations

Actual CLI probes exercise approved cell corrections, complete duplicate dispositions, stale corrections, exact and wrong-version release approval, injected publication failure with retry, and normalized repeated runs. Synthetic verification reviewer records carry no owner release approval.

Eight isolated mutations have fixed behavior oracles before execution.

1. Exclude the inclusive start. C01 must keep AC001 matched.
2. Include the exclusive end. B06 must keep C004 missing.
3. Reverse the variance sign. B04 paid variance must be +10000 cents.
4. Omit reserves from incurred. Golden incurred must be 85000 cents.
5. Ignore population uncertainty. B05 reserve verification must remain unavailable.
6. Downgrade duplicate uncertainty while retaining duplicate emissions. B02's authoritative claim count must remain indeterminate.
7. Accept a stale correction hash. The stale B04 action must be rejected, leaving C003 at 350.00 and no applied actions.
8. Accept the wrong dataset version for release. The golden dataset must remain provisional and emit APR001.

Establish a passing baseline for each oracle, then apply the described edits only in an isolated package copy. A valid execution whose behavior assertion fails is detected. A valid execution whose assertion passes survives. Invalid edits, crashes and unavailable reports are execution errors. Equivalent mutations require an explicit independent justification. Passing the selected oracle does not establish equivalence.

## Gates and pending evidence

The report records every acceptance target as passed, failed or not evaluated. Exact accepted financial and link expectations can be evaluated directly. Finding accuracy is measured against these candidate mappings, with independent mapping approval still pending. Report candidate threshold outcomes alongside that pending gate. Full release precision/recall and critical-error acceptance remain pending that review and sufficient independently reviewed case composition.

Blind evaluation stays not evaluated in this public evaluation. D16/D18 eligibility decisions stay pending. The blind evaluator requires an externally held specification and data, an externally held output directory and an exact frozen candidate fingerprint. Its report covers only the submitted independently reviewed cases. The owner prepares and retains those files.
