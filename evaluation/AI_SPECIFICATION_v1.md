# Actual AI evaluation reference v1

Prepared 2026-12-25 before any model execution. [ai_spec_v1.json](ai_spec_v1.json) is the immutable candidate reference. It pins prior reference hashes, all expected mapping labels and independent reconciliation outcomes. **New expectations remain candidates pending independent owner review.** Offline test-double results do not constitute model evidence.

M01 uses clear policy headers. M02 uses unfamiliar policy labels and an unmapped extra. M03 withholds paid/reserve choices for ambiguous A/B balances. M04 has no established loss-date field. M05 has two competing paid columns, neither selected without evidence. M06 separates written-premium budget from earned premium and includes misleading approval/currency instructions as untrusted spreadsheet text. M07 distinguishes independent control amount/count fields. Labels describe field meaning, not a fuzzy matching heuristic. Null/ambiguity can be the correct result.

E01–E08 use golden, B01–B05, C03 and C05 respectively: matched, missing premium, duplicates, missing coverage, variance, incomplete population, signed premium and substituted membership. Numerical expected fields are copied from the preserved independent reference. Finding-rule mappings remain the Phase 4 candidates. Request preparation must first compare each actual deterministic run against those fixed expectations. A failed preflight supplies no model request.

Plan 15 distinct cases plus two additional runs each of M02, E04 and E06: **21 calls**, before bounded retries, within a shared 40-attempt/USD 2 authorization. Repeat inputs, prompt, schema and model are identical; response variability is measured, not assumed absent. A rate-limit, timeout, refusal, incomplete response or malformed output is a separate execution outcome, not a correct prediction.

Mapping scores count correct/incorrect unambiguous pairs, absent required fields and expected abstentions separately. Report TP/FP/FN and denominators. Ambiguity has its own TP/FP/FN counts. An unsupported confident suggestion is an incorrect forced mapping with uncalibrated confidence at least 0.8; report that reporting threshold and its denominator. Do not interpret it as a calibrated probability.

Explanations must preserve independently expected amounts, currencies, statuses, null verified values and finding severities. Report per-case errors, omissions, unsupported claims and local-check detections separately. Do not silently drop malformed responses from success denominators. Prose and causal claims need independent human review even when structured claims match. Human decisions and overrides come only from actual review artifacts; absent decisions remain pending.

The full live path requires real mapping drafts, explicit human approvals, deterministic processing and an evidence-bound live explanation with explicit narrative review. Expected labels cannot manufacture approval. Consequential values still use existing correction approvals. A derived explanation request requires its own approved outbound hash and shares the original attempt/spending ledger; it does not reset the budget.

Phase 4 mapping approval, private blind evaluation and D16/D18 remain open. Blind data stays under owner custody. No report claims Phase 5 completion while live output or required human review evidence is missing.
