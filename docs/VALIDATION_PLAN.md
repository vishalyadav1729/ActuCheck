# Validation plan

The project brief confirms independent expected results, golden and deliberately corrupted data, unit and integration tests, SQL or Excel verification, boundary and regression tests, error-detection metrics, reproducibility and productivity measurement. The owner approved mutation testing for selected critical logic and the initial detection targets on 2026-12-17. Use property-based testing where justified. Case composition and the specific critical mutations remain for later review.

## Data validation and software verification

| Activity | Question | Evidence |
| --- | --- | --- |
| Input-data validation | Does this submission meet approved schema, business and reconciliation rules? | Run manifest, exception records, eligible row counts, computed and control amounts, and review decisions. |
| Software verification | Does ActuCheck reliably implement those rules and calculations? | Independent expected results, reference calculations, automated test results, fault-detection metrics and reproducibility results. |

A submitted workbook can fail validation while the software behaves correctly. A matching control can coexist with row errors or offsetting discrepancies. Verify record-level outcomes, inclusion decisions and financial totals.

## Evaluation datasets

| Dataset | Use and custody |
| --- | --- |
| Development | Synthetic cases and deliberate corruptions available during implementation, debugging and regression work. |
| Acceptance | Independently derived synthetic cases, labels and reference results reviewed and approved by the owner. Version the inputs and approved expectations. |
| Blind evaluation | Unseen synthetic cases and labels retained by the owner outside the coding agent's accessible workspace until evaluation. Freeze the candidate version before the reviewer runs or releases the set for evaluation. Keep that result distinct from development and acceptance evidence. |

## Independent expected results

1. Freeze a reviewed set of rule IDs, definitions, financial bases and tolerances before writing expected results for that version.
2. Design small golden cases manually. Write expected source-level findings and severity, links, eligible rows, counts, totals and variances with a hand calculation or a reviewed, separately written Excel or SQL reference. Store the inputs, expectations and derivation together with a version and reviewer.
3. Use independently prepared controls as a fixture input. Calculate expected application totals separately from the application and include cases where the authoritative control intentionally differs. In the reference calculation, start from the raw fixture or an independently prepared transcription. Rebuild the eligible population and join independently of ActuCheck's cleaned exports or helpers.
4. For SQL, store money as integer minor units and compare with exact arithmetic. For Excel, use integer minor units within a verified exact range for the reference workbook. Check key cardinality, metric basis, scope and missing values before aggregating.
5. Have the owner or designated reviewer check the derivation before treating results as golden. Changes to approved expectations require documented independent justification and explicit owner approval. A failing test alone gives no grounds to change an expectation. Retain earlier versions to make changes traceable.

The reference results include policy earned premium, claim-level cumulative paid, case reserve, reported incurred, and the difference from each independent control. Include independent policy-term and claim counts and expected identifier sets for suitable acceptance cases. Derive identifiers from the reference population and compare expected and observed sets for missing or unexpected records. Review expected values both by metric and by underlying record.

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
| Mutation, mandatory for selected critical logic | Agree the critical set before evaluation. Include changes such as flipping a coverage boundary, reversing a financial sign, omitting the reserve from incurred, or accepting a match with an unresolved duplicate or missing record. Run against a passing baseline and require a behavior-check failure for each selected mutation. Record surviving mutations and the missing coverage. |

Include cases with offsetting errors that leave the grand total unchanged, a valid signed adjustment, a report date after valuation, a duplicated control key and a missing historical policy term. Verify that incomplete populations prevent a match. Include a missing record replaced by an unexpected record with the same amount so aggregate counts and money agree, and verify that independent expected identifiers expose the substitution. Include a correction that changes metric eligibility and verify the rerun and approval evidence. Exercise attempted imputation, invented identifiers, unresolved duplicate removal and adjustments to force reconciliation.

## Precision, recall and error analysis

- Label the evaluation cases before execution at the finding level. Match on rule ID and stable fixture record IDs, or on rule ID and the affected key set for group findings. Use fixture workbook roles and row IDs to keep label matching stable when a file hash changes. Include expected outcomes for legitimate business reviews.
- A true positive is a matching labeled finding, a false positive is an unexpected finding, and a false negative is a missing expected finding. Count repeated emissions for the same label once as a detection and report emission duplicates as a reporting defect. Compare severity independently for matched findings and report both over-classification and under-classification. Flag erroneous blocking of valid or review-only records, missed critical blocks and their financial impacts.
- Report precision as `TP / (TP + FP)` and recall as `TP / (TP + FN)`. Show counts, denominators and results by rule and overall using pooled finding counts. Mark a metric undefined when its denominator is zero. Review false positives and false negatives individually for causes, business impact and corrective action.
- Publish the evaluation set's size and rule mix, along with false positives, false negatives and severity errors. Review their practical impact and report the blind evaluation separately.

## Acceptance targets

| Measure | Target |
| --- | --- |
| Golden financial results | Exact results on every golden acceptance case, with expected reconciliation status. |
| Critical blocking findings | Approved. Detect every known critical blocking error in the acceptance suite at the required severity. |
| Automatic financial corrections | Zero incorrect automatic financial corrections in the acceptance suite. |
| Valid records | Zero false blocks on known valid boundary and adjustment cases. |
| Critical mutations | Approved. Detect every selected critical software mutation. |
| Input integrity | Original input files remain byte-for-byte unchanged. |
| Reproducibility | Identical normalized deterministic results with identical inputs, approvals, configuration and software versions. |
| Detection accuracy | Approved initial target. Overall precision and recall each at least 95%. Review sample size and rule composition and report per-rule results. |

These targets apply to the evaluated datasets, including their declared scope, cases and rule mix. Limit correctness claims to that evidence.

### Phase 1A fixture evidence

The [DEMO_AUTO reference](../tests/fixtures/golden/REFERENCE.md) records workbook provenance, independent arithmetic and the executed checks. The fixture-integrity suite verifies the examples and their literal values. Application-level validation, reconciliation, detection, mutation testing and blind evaluation have no Phase 1A result.

### Phase 1B fixture evidence

The owner accepted Phase 1A for its stated scope and authorized the six [controlled development cases and separate limitation illustration](../tests/fixtures/development/README.md) on 2026-12-20. The fixed manifest records owner-specified edits, independent diagnostics and expected outcomes before generation. Fixture tests compare each workbook against the golden source and check its fixed expectations, unchanged fields, count evidence and golden hashes. They inspect the workbooks directly. On 2026-12-20, `python -m pytest -q` returned **44 passed in 8.12 seconds**, comprising 34 Phase 1B checks and the 10 Phase 1A checks. Passing these checks establishes fixture integrity. Later application tests must exercise the approved engine entry points to establish application behavior.

### Phase 1C candidate evidence

The owner authorized Phase 1C on 2026-12-21. The [versioned reference](../tests/fixtures/phase1c/REFERENCE_v1.md) and its JSON specify records, identifier inventories, source-row links, hand arithmetic, findings and reconciliation statuses before workbook generation. The modest development portfolio has 24 policy terms and 16 claims. Five small acceptance candidates cover valid coverage boundaries, a signed premium adjustment, a zero-dollar omission and an ID substitution. Their preparation-time files retain the pending-review label. The owner subsequently accepted all five cases as references under D15 in the decision log.

On 2026-12-21, `python scripts/generate_phase1c_fixtures.py tests/fixtures/phase1c` created 21 workbooks and a workbook hash manifest. Then `python -m pytest -q` returned **75 passed in 13.43 seconds**, including the 44 existing checks and 31 Phase 1C checks. The new checks inspect source records, fixed arithmetic, ID sets, coverage links, exact case changes, preserved cells and formats, generated hashes, reproduction, overwrite protection and original golden hashes. Passing fixture checks establishes the prepared files and their reference consistency. Application behavior and acceptance approval require later evidence and owner review.

### Phase 2 application evidence

The owner authorized Phase 2 after accepting the five Phase 1C reference cases. Application tests execute `python -m src.actucheck` as a subprocess and inspect the report it publishes. The golden case has the four independently expected links and no findings. B01, B02, B03 and B06 verify missing premium, exact duplicate claim rows, a missing policy link and the excluded coverage end. C01/C02 verify valid boundaries and C03 verifies the signed-premium review. The development portfolio's 16 expected links are checked against the fixed reference.

Additional CLI checks cover structural failures, missing and duplicate headers, unreadable and unavailable files, required field types, control-row structure, exact decimals, leading-zero identifiers, formula rejection and inert text export, conflicting duplicates, ambiguous coverage, invalid candidate dates, review balances, deterministic ordering, output protection and unchanged source hashes. B04, B05, C04, C05 and I01 have explicit tests showing that their later comparison outcomes remain outside Phase 2.

Two selected coverage mutations were evaluated against passing reference oracles in isolated package copies. Changing the inclusive start to an exclusive start makes C01 fail its linkage oracle. Changing the exclusive end to an inclusive end makes B06 fail its oracle. Both mutations were detected. Further financial and approval mutations belong to the later critical test scope.

Regression checks initially exposed dates in monetary/count fields being treated as numbers and stale worksheet dimensions hiding existing rows. The command `python -m pytest -q tests/test_cli.py -k 'date_cells_are_not or stale_sheet_dimensions'` first returned **3 failed, 52 deselected**. After correcting intake, the same command returned **3 passed, 52 deselected in 3.68 seconds**. The tests preserve these cases.

The final command `python -m pytest -q` returned **130 passed in 69.10 seconds**, comprising 55 application checks and the 75 existing fixture checks. All 64 existing fixture and support files retained their pre-work hashes. The [command guide](CLI_GUIDE.md) supplies two reproducible PowerShell examples and the report rows to inspect. This evidence covers intake, validation, linkage and reporting. Financial reconciliation, correction approval, overall detection precision/recall, blind evaluation and broader release verification remain for later phases.

### Phase 3 application evidence

The owner accepted Phase 2 for its reviewed scope and authorized Phase 3 on 2026-12-24 under D17. The new application tests invoke the existing CLI with `--reconcile` and inspect all actual exported workbooks, evidence and the completed receipt. The original validation-only tests retain their expected behavior.

Fixed-reference comparisons cover the golden counts, financial totals and links, B01–B06, C01–C05 and I01. C05 uses an explicitly submitted independent inventory derived from the reviewed reference in test code. Production modules load no fixture manifests or expected-result files. Tests also exercise the optional-inventory limitation, identifier comparison in both directions and conflicting independent inventory/count sources.

Correction checks cover exact source hashes and values, required reviewer metadata, whole-batch rejection, duplicate dispositions, comparable-control exclusions, identifier corrections, revalidation failures, preserved original audit rows, and separate exact-version release approval. A correction approval does not automatically approve dataset release. Review acknowledgement cannot override unresolved negative-balance holds.

Dependency checks establish that missing paid data leaves an otherwise established reserve amount verifiable and vice versa. Proposed holds for negative paid/reserve/exposure remain explicitly unresolved. CAD diagnostic subtotals exclude foreign or unknown currencies while preserving those rows in evidence. Exact large cent values remain intact in JSON and spreadsheet-safe text. Receipt hashes, normalized report contents and original input preservation are verified.

Three selected financial mutations are checked in isolated package copies against passing fixed-reference oracles. Omitting reserves from incurred fails the golden incurred oracle. Reversing the variance sign fails B04's +CAD 100.00 oracle. Bypassing population blockers fails B05's indeterminate-reserve oracle. The two Phase 2 coverage mutations remain in the full suite.

Development verification included `python -m pytest -q tests/test_reconciliation_cli.py`, which returned **39 passed in 88.01 seconds** before the additional regressions. A subsequent full run returned **177 passed in 188.29 seconds**. Focused checks for blank-original audit preservation and unrepresentable correction literals returned **2 passed, 45 deselected in 4.65 seconds**. Focused CAD diagnostic checks returned **2 passed, 47 deselected in 4.67 seconds**.

Five direct CLI scenarios were also executed with the three submitted workbook arguments, monthly scope and `--reconcile`. Golden and I01 returned exit 0 with matched aggregates. B05 and inventory-backed C05 returned exit 2 with indeterminate claim financial results. B04 with a verification-only synthetic reviewer record returned exit 0 and golden totals after correction. These saved examples remain provisional. The PowerShell parser accepted all five examples in the CLI guide.

The final command `python -m pytest -q` returned **179 passed in 196.98 seconds**, comprising the retained 130 checks and 49 Phase 3 checks. All 60 accepted fixture, reference, generator and dependency files retained their original hashes. `git diff --check` found no whitespace errors. The five selected coverage/financial mutations were detected by independent behavior oracles. Overall release precision/recall, productivity benchmarking and blind evaluation remain future evidence.

### Phase 4 evaluation method and gates

The owner authorized Phase 4 on 2026-12-24 under D19. The [evaluation specification v1](../evaluation/SPECIFICATION_v1.md) and its JSON were written before evaluation. They transcribe accepted counts, membership, links, exact cents, variances and statuses and pin the fixture/reference hashes. They also explain new candidate mappings from case narratives to stable finding identities, severity and related source records. Accepted fixture values remain unchanged. Independent review of those new mappings remains pending.

The [evaluation command](EVALUATION_GUIDE.md) executes the real CLI and reads its completed receipt, all five exported workbooks and evidence.json. Comparisons include exact financial/population fields, input rows, active membership and coverage links. Finding counters preserve TP/FP/FN, undefined denominators, separate severity errors, duplicate emissions and affected-record errors. Development and acceptance cohorts and primary/downstream causes are separate. A positive finding test supports only its evaluated rule and case; zero-denominator catalog rows supply no positive detection evidence.

Each of the eight specified mutations runs against a passing independent behavior baseline in an isolated package copy. Changed application behavior must fail its fixed oracle. Surviving assertions, execution errors, baseline failures and independently established equivalence remain distinct outcomes. Correction, duplicate-disposition and exact/wrong-version approval probes inspect the real exports. Failure injection at report publication checks incomplete evidence, protected retries and recovery in a fresh directory. Three repeated cases compare normalized worksheets, full JSON evidence and semantic dataset versions.

The report marks candidate mapping approval, blind evaluation and D16/D18 eligibility decisions as pending gates. Private evaluation requires externally held, independently reviewed expectations and inputs plus a frozen candidate fingerprint. Public evaluation creates no blind dataset. The new metadata regression checks require actual completed private application comparisons before a blind run can be labeled evaluated. Later AI validation and productivity remain separate work.

### Phase 4 executed evidence, 2026-12-24

The command `python scripts/evaluate.py --output-dir runs/phase4-evaluation-final` returned **exit 1: pending gates**. The [HTML report](../runs/phase4-evaluation-final/Validation_Report.html), [machine-readable results](../runs/phase4-evaluation-final/results.json), copied specification and evaluation receipt retain the actual executions. The candidate fingerprint is `sha256:8a113ddd63c66529e21273e137feb0bddf2de8a021fc8fb92c8e7a1a7d9bae0e`; the application fingerprint is `sha256:731a80e8d922976f9bd1b7bddc203e2efb325d97e8f0381e4d565da0d534ca8f`. The report records Git HEAD and the uncommitted working state.

All **14 cases passed**: six acceptance and eight development cases. Executed physical rows were 84 policy rows, 62 claim rows and 84 control rows across case executions; reused records are counted again. Candidate finding agreement was **TP 37, FP 0, FN 0**, precision **37/37** and recall **37/37**, with zero severity errors and zero extra finding emissions. Acceptance contributed TP 12 and development TP 25. Primary labels contributed TP 14 and downstream labels TP 23. Positive label coverage was **10/39 catalog rules**. Remaining zero-denominator rules have undefined precision/recall. These measurements do not establish general or blind accuracy, and the formal detection targets remain not evaluated pending independent mapping and case-composition review.

Golden verified amounts were **45000/55000/30000/85000 cents** for premium/paid/reserves/incurred, all matched with zero variances. B04 paid and incurred each had **+10000 cents** variance. C03 retained the signed premium adjustment, REV001 and **42500 cents** matched premium. Inventory-backed C04/C05 kept claim financial results indeterminate. I01 matched all aggregates while retaining the documented inability to detect offsetting record-level errors from these controls. All reference counts, membership and links also matched their specified outcomes.

All five correction/approval probes, injected-publication recovery and three normalized repeat runs passed. **Eight mutations were killed**, with **0 survived, 0 execution errors, 0 baseline failures and 0 equivalent**. Each had a passing baseline and a failing independent mutant behavior assertion. The full suite command was `python -m pytest -q --junitxml <absolute-output-directory>/tests/pytest.xml`; its exact argv is retained in results.json. It returned **201 passed in 213.61 seconds**, with zero failures or skips. JUnit and stdout are under the report's tests directory. All 60 pinned fixture, reference, generator and dependency files retained their hashes. Production application files were unchanged.

No report gate failed. Phase 4 remains conditional: new mapping approval, formal detection/critical-finding acceptance, blind evaluation and D16/D18 business eligibility are pending. Blind evaluation is **not evaluated**; no private dataset was accessed or created. Later AI output validation and productivity targets remain not evaluated in their separate phases. Use the [evaluation guide](EVALUATION_GUIDE.md) for a fresh reproducible run and owner-held blind evaluation.

### Phase 5A offline workflow verification

The owner authorized the local foundation on 2026-12-25 under D20. The manually specified [offline reference v1](../tests/fixtures/ai_offline/reference_v1.json) was prepared before generating renamed workbooks. S01 maps unfamiliar policy headers and an unmapped formula-like/script-like extra header; S02 contains ambiguous paid/reserve labels requiring explicit reviewer choices; S03 maps controls without confusing count and amount roles; S04 lacks an established loss-date field and cannot be approved. These new expectations remain candidates pending independent review. Accepted prior fixture/reference values remain fixed.

The tests call the real local AI CLI, use explicit FileResponseDouble responses, inspect the approved documents and run the deterministic CLI with those mappings. They verify exact golden amounts/counts, original header and cell provenance, unchanged original inputs, invalid/duplicate/role-incompatible mappings, stale approvals, preserved malformed responses, mapped corrections and dataset-version release rejection when a mapping decision changes. Explanation tests check exact amount/currency/severity/status claims, unknown evidence, uncited recognizable facts, null verified amounts, full-text review requirements, stale run/draft approvals and retained reviewer/model metadata. A regression ensures facts are parsed from the exact bytes that were verified against the receipt.

The initial focused command `python -m pytest -q tests/test_ai_workflow.py` returned 46 passed and one failed test setup. Its correction supplied CAD 100.00 for P002/T01 row 4, whereas the preserved golden reference supplies CAD 150.00. The application correctly reported a variance. The new test was corrected to use that existing independent value; no accepted expectation changed. The next focused run returned **58 passed in 27.37 seconds**. The later exact-byte regression command `python -m pytest -q tests/test_ai_workflow.py -k exact_bytes` returned **1 passed, 58 deselected in 2.00 seconds**.

`python scripts/demo_ai_workflow.py --output-dir runs/phase5a-demo-initial` returned exit 0 with exact golden financial totals and a provisional dataset. It retained actual subprocess commands, offline model metadata, synthetic reviewer records, mapping audit and an explanation decision in offline_demo_results.json and adjacent artifacts. Synthetic reviewer assertions authorize no owner dataset release. These results establish **offline interface and review behavior only**. Live mapping accuracy, ambiguity handling, prose quality and factual consistency remain not evaluated until a separately authorized live-model evaluation against independently reviewed references.

The [workflow guide](AI_WORKFLOW_GUIDE.md) provides copyable local commands. The [integration proposal](AI_INTEGRATION_PROPOSAL.md) identifies model, field allowlist, credentials, limits, cost assumptions and requested separate authorization. Phase 4 finding-mapping approval and blind evaluation and D16/D18 eligibility remain pending. Any new candidate must have current verification and a frozen fingerprint before a later blind evaluation.

Final verification commands and actual results:

- `python -m pytest -q`: **259 passed in 178.95 seconds**. The subsequently added exact-byte regression is recorded above.
- `python scripts/demo_ai_workflow.py --output-dir runs/phase5a-demo-final`: **exit 0**. Thirteen actual subprocess commands exercised all three schema roles, mapped reconciliation and explanation review. Verified amounts remained 45000/55000/30000/85000 cents and the dataset remained provisional. The [offline result](../runs/phase5a-demo-final/offline_demo_results.json) and local request/response/review artifacts retain this evidence.
- `python scripts/evaluate.py --output-dir runs/phase5a-verification`: **exit 1, pending gates**. Its final complete suite, including the new regression, returned **260 passed in 175.42 seconds**, with no failures or skips. All 14 fixed reference cases passed and all eight mutations were killed; zero survived, execution errors, baseline failures or equivalent mutations. Candidate finding agreement remained TP 37/FP 0/FN 0, with zero severity errors or extra emissions on the existing frozen evaluation labels. No evaluation gate failed.

The new [HTML report](../runs/phase5a-verification/Validation_Report.html), [results.json](../runs/phase5a-verification/results.json), JUnit evidence and evaluation receipt identify candidate `sha256:0ff80438a489fa8b9a3ec156f2796c6f281cb856864c58cb0f93b726266f2970`. Source/input integrity and the final receipt hashes were verified. All **62 pre-existing pinned** fixture, reference, generator, dependency and Phase 4 specification files retained their hashes. The new offline test reference and demonstration stay distinct from accepted prior fixtures. No provider dependency was installed and no external model API was called. Live AI quality and all carried-forward Phase 4/business gates remain pending.

### Phases 5B/5C local preparation and current live status

D21 authorizes implementation and preparation. The [AI evaluation specification v1](../evaluation/AI_SPECIFICATION_v1.md) and JSON were created before any model run: seven mapping layouts and eight deterministic explanation cases, with six additional fixed-subset repetitions (21 planned outputs). New expected labels remain candidates pending independent review. Preparation reruns the real deterministic CLI on the eight explanation fixtures and compares exported findings, exact money, counts and links with the fixed independent references before preparing outbound requests.

The [provider adapter](../src/actucheck/provider_openai.py) checks explicit packet-bound authorization, an owner hold/resume decision, exact wire hashes, data allowlists, input estimates and model/settings. Tests inject SDK/transport doubles for stale authorization, changed requests, oversized inputs, timeout/rate-limit retries, persistent attempt/spending caps, stale locks, malformed/refused/incomplete responses and provider model mismatch. Scoring checks mapping and ambiguity denominators, unsupported confident suggestions, independent narrative facts, omitted claims and factual-check detection. Offline outputs are excluded from live evidence. The staged workbooks preserve source columns and literal malicious-instruction text. Existing mapped correction and exact-version release checks remain in the full suite.

The focused command `python -m pytest -q tests/test_ai_provider.py` returned **23 passed in 16.12 seconds** before the added hold regression. D22 then authorized installation and the original bounded packet. The first sandboxed install failed with WinError 10013; the authorized network retry succeeded: `.\.venv-ai\Scripts\python.exe -m pip install --retries 0 -r requirements-ai.txt`. The optional environment contains openai 3.76.1 and tiktoken 0.14.0, with the original environment left intact. Imports and the model's o200k_base encoding-name lookup were checked locally. `.\.venv-ai\Scripts\python.exe -m pytest -q tests/test_ai_sdk.py tests/test_ai_provider.py` returned **25 passed in 24.46 seconds**, including an installed-SDK HTTP-mock serialization check and owner-hold enforcement. These are offline tests, not actual model calls.

The key was absent in process and user-scoped environments (only presence was inspected). D23 subsequently directed **“Keep live calls pending; finish local preparation.”** The packet's api_execution_hold.json overrides the historical authorization; no resume decision was generated. **Live model calls: 0. Model cost: USD 0. Live accuracy, ambiguity performance, narrative consistency and output variability: not evaluated.** The live end-to-end path awaits actual drafts and explicit human mapping/narrative decisions. Expected labels cannot supply those approvals. Phase 5 is not complete under this hold.

The [Phase 5 report](../runs/phase5bc-packet/Validation_Report.html), phase5_results.json, exact outbound previews, source workbooks and authorization/hold artifacts are in runs/phase5bc-packet. The [guide](AI_LIVE_GUIDE.md) gives local commands, shared-budget recovery and the eventual reviewed path. Phase 4 finding-mapping approval, blind evaluation and D16/D18 eligibility remain pending. No blind material was accessed.

The final full-suite command `.\.venv-ai\Scripts\python.exe -m pytest -q --junitxml runs/phase5bc-packet/verification/pytest.xml` returned **285 passed in 278.53 seconds**, with no failures or skips. The XML outcomes and hash, exact command, source snapshot and offline classification are retained in local_verification.json beside the report. The report command `.\.venv-ai\Scripts\python.exe scripts/evaluate_ai.py report --packet-dir runs/phase5bc-packet` returns exit 1 for pending gates, with **0/21 live outputs, undefined quality metrics, 0 model attempts and USD 0 model cost**. Installation succeeded; SDK protocol testing remained mocked. Phase 5's actual-model evaluation and reviewed live end-to-end gates are not satisfied by the 285 software checks.

### D24 live execution attempt, 2026-12-26

The owner explicitly resumed the original D22 packet held under D23. The decision log and local api_execution_resume.json bind packet `sha256:177a46bcfdc53d7fac290e5ea07681bf2a28d7928ee7fc8b28ac11d31fd50b4d` and hold `sha256:aafb22375082a47e9cb8642cd58a04b9fd9402b1aa7b6809370db627811cf200`. Preflight checked all 21 exact serialized payloads, pins openai 3.76.1/tiktoken 0.14.0, original endpoint/model/settings, unchanged published pricing, zero prior attempts and no stale budget lock. The process key was present without being displayed or stored. The maximum local input estimate including overhead was 8900 tokens, below 10000. Tokenizer initialization first encountered sandbox WinError 10013; the approved network retry fetched the hash-verified vocabulary asset before any model attempt. No dependency or outbound configuration changed.

Command executed: `.\.venv-ai\Scripts\python.exe scripts/evaluate_ai.py run --packet-dir runs/phase5bc-packet --authorization runs/phase5bc-packet/owner_api_authorization.json` with approved network access. The batch stopped at M01-1 after its original request and one bounded retry both returned HTTP 429 (`RateLimitError`), with latencies 1832 ms and 511 ms. The command session reported exit 1; inspect failure.json and the generated report for the stopped-batch outcome. No further cases were submitted. The sanitized artifacts do not retain a provider error subtype, so rate throttling versus exhausted billing/quota is unresolved.

**Actual outputs: 0/21. Attempts: 2/40. Input/output tokens: unavailable. Usage-based estimated cost: unavailable. Conservative unknown-usage reservations: USD 0.627 (USD 0.3135 per attempt), not confirmed charges.** The original shared USD 2 pre-tax ledger retains both reservations; it was not reset. Remaining reservation headroom is USD 1.373. Mapping/narrative scores remain undefined, repeated-output variability and human reviews remain not evaluated, and Phase 5 remains incomplete. Existing offline verification is historical software evidence and supplies no actual-model quality result. No tests were rerun because this work changed execution/decision evidence and documentation only.

Postflight verified unchanged packet/hold digests and the report's agreement with the shared ledger and safe attempt artifacts. The local live_attempt_summary.json records commands, actual outcomes and gaps. Resolve the API project's billing/quota or rate-limit issue before an unchanged-packet retry with --retry-failed, preserving the same ledger. Once actual drafts exist, review actual mapping choices and explanations with the owner one item at a time; no such decisions have been manufactured. Independent AI-reference review, Phase 4 finding mappings, owner-held blind evaluation and D16/D18 remain pending. No deterministic processing behavior, data dictionary, accepted fixture or release gate changed.

### D25 supported retry after billing confirmation, 2026-12-26

The owner confirmed API billing/credits and explicitly resumed the original packet while preserving all original bounds, failures and the USD 0.627 reservation. The local api_retry_decision_D25.json records the decision, original ledger entries and preservation hashes. No provider/model, synthetic payload, dependency pin, generation setting, retry bound or spending rule changed. The adapter now retains allowlisted error code/type, a redacted provider message and validated numeric/date Retry-After when available, excluding raw exception strings/bodies and authorization headers.

Offline verification command: `.\.venv-ai\Scripts\python.exe -m pytest -q tests/test_ai_provider.py tests/test_ai_sdk.py`. The first run returned **1 failed, 27 passed in 25.46 seconds** because the pre-existing zero-call fixture read the real shared ledger, now legitimately nonzero. Its temporary test packet was isolated to a temporary ledger; no production ledger or approved expectation changed. The next run returned **24 passed, 4 setup errors in 23.74 seconds** because fixture replacement used the exclusive-create writer; that test-only replacement was corrected. The final run returned **28 passed in 22.30 seconds**, including credential/account redaction, Retry-After handling, bounded retry/reservation checks and an installed-SDK HTTP mock. These checks provide no live quality evidence. No broader suite was run for this diagnostic change.

Live command: `.\.venv-ai\Scripts\python.exe scripts/evaluate_ai.py run --packet-dir runs/phase5bc-packet --authorization runs/phase5bc-packet/owner_api_authorization.json --retry-failed`, with approved network access. The supported workflow moved the original failed folder intact to archived_failures/M01-1-1. New attempt **003** raised **TypeError** inside the SDK call path after **5239 ms**; it had no retained HTTP status, provider code/type/message or Retry-After. No raw exception string was retained. This is not evidence of another HTTP 429, nor proof of a billing/quota or throttling cause. Whether the provider processed the request is unknown. The command session reported exit 1 and stopped without submitting any remaining case.

**Completed outputs: 0/21; shared attempts: 3/40; reported token usage: unavailable; usage-based estimated cost: unavailable.** Original reservations remain USD 0.627; the new unknown-usage reservation is USD 0.3135. Total conservative reservations are **USD 0.9405**, leaving **USD 1.0595** under the shared USD 2 pre-tax cap. These are not confirmed charges. Further API calls are paused after the failure, as instructed. Mapping accuracy, ambiguity, explanation consistency and repeated-output variability remain not evaluated. Actual M02/M03/M07 approvals, mapped processing and a separately authorized derived narrative cannot proceed without actual drafts; no reviewer decisions were manufactured. Phase 5 remains incomplete.

Postflight confirmed all original packet/case/workbook file hashes, archived failed-file hashes and the first two ledger entries unchanged, including their exact reservations. The report matches the persistent ledger. The configured key was absent from all new attempt artifacts; its value was never displayed or stored. Local retry_results_D25.json retains command/results, limitations and preservation checks, separately from the original live_attempt_summary.json. The report command was rerun after documentation updates; exit 1 indicates pending gates. Phase 4 finding-mapping, blind, D16/D18, independent AI-reference and dataset release gates remain unchanged.

## Reproducibility and productivity

- Rerun the same inputs, configuration, approvals and software version in a clean output folder. Compare normalized findings, eligible rows, amounts, statuses and audit content. Exclude the execution-specific IDs, timestamps and paths listed in the specification. Capture input and approval hashes, Python and dependency versions, commands and reference versions.
Compare three workflows on matched task sets and against the same approved independent expectations.

| Workflow | Procedure |
| --- | --- |
| A. Manual Excel | Validate and reconcile using Excel and document each disposition and report. |
| B. Deterministic ActuCheck | Run with AI features disabled and use the standard mapping, validation, reconciliation and reporting workflow. |
| C. AI-assisted ActuCheck | Run the same deterministic engine with approved AI mapping suggestions and human-reviewed explanations and audit summaries. |

- Measure elapsed time, hands-on time, review effort, detection accuracy, incorrect corrections and unresolved discrepancies for each workflow. Include source preparation, exception disposition, reruns and report completion. Record initial development, setup and configuration separately from recurring processing.
- Alternate the order or use comparable cases to reduce the learning effect. Report case sizes, error mix, participants, trial count, hands-on minutes and elapsed time. Show accuracy and review burden alongside time saved. Report B versus A and C versus B as well as C versus A. Compute relative savings as `(baseline time - comparison time) / baseline time` when the baseline is positive.
- Count a run as time-saving only when the same approved accuracy criteria are met. Treat a small trial as a portfolio demonstration and state its sample limits.
- Measure AI mapping correctness against independent expected mappings on unfamiliar schemas, including appropriate ambiguity flags and unmapped fields. Measure how often explanations and audit summaries faithfully report facts, figures, statuses and limitations against independent expectations and deterministic evidence. Record human approvals, overrides, incorrect accepted or rejected suggestions and factual errors.
- For AI-assisted development, log the activity, accepted rule or task, independent tests, defects found before and after review, and review and rework time. Apply the same verification gates to AI-assisted changes.

## Release evidence

The release record includes versions, commands, reference calculations, golden and corruption results, independent financial and population comparisons, reproducibility checks, acceptance and blind evaluation results, mutation results, per-rule detection metrics, AI output evaluation, benchmark results and documented open issues. Present the software verification evidence in `Validation_Report.html` and retain machine-readable evidence where useful. The owner reviews unresolved financial discrepancies, false negatives and approval decisions before accepting the release.
