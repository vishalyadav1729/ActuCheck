# Project specification

## Requirement status

**Confirmed** identifies a requirement from the brief or Phase 0 review. **Approved** identifies an explicit owner decision. **Proposed** identifies a detail for further review. The [decision log](DECISION_LOG.md) records the owner's architecture and accounting approvals of 2026-12-17.

| ID | Confirmed requirement |
| --- | --- |
| C01 | The MVP uses synthetic personal auto data from policy, claims and independent financial and population controls in Excel. |
| C02 | Validate schemas and record values, detect duplicates and insurance inconsistencies, reconcile data across files and report exceptions. |
| C03 | Preserve original inputs, make cleaning traceable, and require human approval for ambiguous mappings and consequential corrections. An unusual transaction can be valid. |
| C04 | Use deterministic Python for financial calculations, transformations, reconciliation and approved business rules. Financial changes require human approval. |
| C05 | Keep data validation and software verification distinct. Establish expected results independently, preserve an audit trail and measure productivity alongside accuracy. |
| C06 | The owner accepted Phase 2 for its reviewed scope and authorized Phase 3 on 2026-12-24. Add approved corrections, population checks and exact-cent financial reconciliation while preserving accepted fixtures and validation-only command behavior. |
| C07 | The final portfolio release requires AI-assisted interpretation of unfamiliar schemas with column-mapping suggestions, plus plain-language exception explanations and audit summaries. Ambiguous or consequential suggestions require human review. Arbitrary AI-generated code is prohibited in workbook processing. External API integration requires explicit authorization. |

## Approved architecture and planned workflow

Use one local Python package with a command-line entry point, a versioned schema and rules, and tests that call both package functions and the CLI. Each core MVP run covers one synthetic personal auto portfolio, one calendar month and CAD with exact cents and zero reconciliation tolerance.

```text
Excel workbooks + run settings + approved corrections
  -> intake and typed records with source references
  -> validation and policy/claim linkage
  -> approved corrections on a derived copy, followed by revalidation
  -> financial aggregation and reconciliation
  -> exception, reconciliation and audit files in a local run folder
```

- Use openpyxl to inspect cells and retain sheet and row provenance. Use pandas for tabular checks or joins where it simplifies the code. Keep money in exact integer CAD cents after parsing and use Python integer arithmetic for totals.
- Keep ingestion, rules, reconciliation and reporting in a few ordinary modules. Run the same validation and reconciliation functions from any future Streamlit view.
- Use JSON or CSV for machine-readable evidence and add the specified user-facing reports incrementally. Use independent hand calculations, SQL or Excel as a verification reference. Consider SQLite if persistent run search or review warrants it. Add the required AI features after deterministic verification through the existing mapping and reporting steps. External API integration remains subject to explicit authorization.

## Proposed functional requirements

| ID | Proposed behavior and acceptance evidence |
| --- | --- |
| F01 | Accept explicitly selected `.xlsx` inputs and worksheet names for the three workbook roles. Require a portfolio label, a calendar-month period and CAD. Record input file hashes and schema and mapping versions. Report unreadable workbooks, missing sheets, and missing or conflicting headers as blocking input issues. |
| F02 | Use canonical headers or an approved header mapping. Report missing values, type or format failures, unknown enum values, and ambiguous or duplicate headers with row or column evidence. Report extra columns and exclude them from the validated dataset unless mapped. Required cells must contain literals. |
| F03 | Validate the business keys, full-row repeats, date order, period and valuation alignment, and claim coverage under the rules in the dictionary. Return findings with rule IDs, severity, source evidence and a plain-language explanation. Route potentially legitimate business exceptions to review. |
| F04 | Resolve each claim to one accepted policy-term row for the run using its policy ID and loss date. Report missing, invalid or ambiguous matches. Preserve evidence for claims and candidate terms, and guard against joins that multiply financial rows. |
| F05 | Permit safe parsing and formatting under versioned rules. Apply a consequential correction only from a human-approved record bound to the input hash, sheet, row, field and original value. Reject stale or conflicting corrections, retain original values and rerun affected checks before reconciling the derived data. Missing financial values and identifiers require source evidence. Ambiguous duplicates require a documented disposition. Prohibit imputations, invented identifiers and adjustments made solely to clear a variance. |
| F06 | For each required metric, show the eligible computed amount, independent control amount, signed variance (computed minus control), tolerance, status, and relevant row counts and blockers. Match controls on period, CAD, valuation where applicable and basis within the declared portfolio. Compare unique in-scope policy-term and claim counts with independently supplied expected counts. For acceptance cases with independent expected identifiers, compare key sets and report missing and unexpected identifiers. Preserve control row evidence. |
| F07 | Distinguish verified matches, variances and results that cannot be established. Under the approved zero tolerance, a comparable zero difference matches. Known missing or unexpected records, count mismatches, unresolved duplicates or eligibility, and missing or incompatible population controls make dependent monetary results indeterminate even if a subtotal equals the control. |
| F08 | Deliver the user-facing outputs below and retain useful machine-readable CSV or JSON artifacts, including an audit manifest. Link findings, corrections and exclusions to their source. Retain evidence for blocked runs that reach intake. |
| F09 | For unfamiliar schemas, return proposed column mappings and flag ambiguous or unmapped fields. Use the reviewed mapping in deterministic processing. Draft plain-language exception explanations and audit summaries from verified deterministic evidence. Require human review for ambiguous or consequential suggestions and review narration against that evidence. Allow AI to submit suggestions and text through defined inputs and outputs only. |

### Findings and reconciliation outcomes

Reconcile monthly earned premium, cumulative paid indemnity, closing outstanding indemnity case reserves and cumulative reported incurred. Report the measurement basis with each metric. Keep calendar-period incurred movement, budget variance analysis and a monthly loss ratio outside the proposed scope. A monthly premium denominator requires a period-aligned incurred numerator for that ratio.

- A **blocking** finding prevents a reliable result at its point of impact. For example, a malformed paid amount blocks the paid and derived incurred metrics, and a missing claims sheet blocks all claims metrics.
- A **review** finding is a plausible business exception. A valid signed amount remains eligible, with the review flag recorded. Record unresolved review items in the run summary so the owner can distinguish a numeric match from completed review.
- An **informational** finding explains a handling choice such as an unused column.
- Check shared eligibility conditions such as key, scope and required claim linkage before the fields used in each metric. Report each control as **matched**, **variance**, or **indeterminate**. Compare counts and expected identifier sets independently of financial values. A count difference with an established population is a variance. When duplicate disposition or population eligibility remains unresolved, report an indeterminate count with observed counts for diagnosis. Block dependent monetary metrics while completeness is unresolved and label available subtotals provisional.
- Matching counts and totals can coexist with replacement records, offsetting errors or invalid field values. Use independently expected identifiers where provided and retain row-level checks, linkage evidence and findings even when aggregate controls match. A run with any required variance, indeterminate result or unresolved required review remains open.

## Planned user-facing outputs

| Output | Purpose |
| --- | --- |
| `Cleaned_Policies.xlsx` | Derived policy-term records with source references and approval status. |
| `Cleaned_Claims.xlsx` | Derived claim snapshots with source references and approval status. |
| `Exception_Report.xlsx` | Findings, severity, source evidence and review status. |
| `Reconciliation_Report.xlsx` | Financial and count controls, differences, completeness findings and reconciliation status. |
| `Audit_Trail.xlsx` | Run settings, input references, changes, approvals and dispositions. |
| `Validation_Report.html` | Software verification evidence, independent comparisons, detection metrics and release-target results as available. |

Deliver the outputs incrementally. Label cleaned datasets **provisional** while applicable blocking data or population findings or consequential corrections remain unresolved. Label them **approved** only after the applicable checks pass and a reviewer records approval for that dataset version. Keep prior versions traceable and report monetary discrepancies independently of dataset approval. Retain CSV or JSON when useful for automated verification and audit.

## Proposed non-functional requirements

| ID | Proposed requirement |
| --- | --- |
| N01 Reproducibility | With the same workbook bytes, approved corrections, configuration and software version, repeat runs yield the same normalized results and finding order. Run IDs, timestamps and environment-specific paths are execution metadata. |
| N02 Auditability | Persist an input manifest with hashes and workbook roles, run scope, version and schema/rule/mapping identifiers, corrections with before and after values and reviewer details, coverage and eligibility outcomes, and references to report artifacts. Keep source row IDs traceable through transformations. |
| N03 Integrity and recovery | Open source workbooks for reading. Publish a final run status only after required artifacts have been written successfully. Keep failed or incomplete attempts distinguishable from completed runs. A retry produces a new run or reuses a result only after verifying its inputs and configuration. |
| N04 Data handling | Use local synthetic inputs, literal cell values and designated workbook sheets. Keep secrets out of Git and run artifacts. Test spreadsheet-facing exports with formula-like text and provide a safe rendering that preserves the audit evidence. |
| N05 Maintainability | Keep deterministic rules and reporting independent of the interface. Give each rule a documented purpose, inputs and finding behavior. Record the supported Python and dependency versions and repeatable verification commands during Phase 1. |
| N06 Usability and performance | Provide a documented command, a readable run summary and actionable findings. Measure elapsed time and human review time on declared workbook sizes. Agree any runtime or size targets after a baseline is measured. |
| N07 Verification | Demonstrate the result against independently derived expected totals and exceptions. Exercise boundary cases, regressions, critical mutations and reproducibility. Report rule-level detection metrics and benchmark the manual Excel, deterministic and AI-assisted workflows against independent expectations. |

Field semantics and inclusion rules are in the [data dictionary](DATA_DICTIONARY.md). Verification and release evidence are in the [validation plan](VALIDATION_PLAN.md).

## Phase 2 command and artifacts

The [local command guide](CLI_GUIDE.md) documents the repository-root entry point, XLSX and worksheet arguments, monthly scope, output path, exit codes and report inspection. Each run publishes `Exception_Report.xlsx` with Findings, Claim_Links, Inputs and Run sheets, plus full canonical cell evidence in `evidence.json`. The input hashes identify the exact bytes parsed. Findings use the versioned rule catalog and sort consistently. Spreadsheet-facing strings are inert text.

Successful coverage links rely on valid keys, coverage dates and run scope. Monetary-field validity remains separately observable. Structural failures retain evidence for the other workbook roles and produce a blocked exception report when the output location is available.

## Phase 3 processing and release

The existing command enables Phase 3 with `--reconcile` and optional `--expected-inventory`, `--corrections` and `--release-approval` JSON inputs. Population comparisons distinguish observed physical/distinct counts from verified counts and compare explicitly supplied expected identifiers in both directions. Financial comparisons retain independent metric dependencies, exact cents, source references, blockers and diagnostic subtotals.

Reviewer actions are batch-checked against original input identities and values, then applied to a derived record copy. Revalidation and linkage run again before comparison. Original rows, original findings and before/after values remain in audit evidence. Exclusions require independently comparable submitted controls.

The run additionally publishes the four planned cleaned, reconciliation and audit workbooks. Dataset versions cover canonical contents, source hashes, scope, rule version and review decisions. Datasets remain provisional until exact-version release approval passes its gates. A completed `run_receipt.json` is the publication marker for all artifact hashes. Processing completion, validation outcome and dataset approval are separate states.

Negative-balance eligibility holds are explicitly proposed under D18. Their affected metric remains indeterminate with unresolved-review state and diagnostic amounts pending owner decision.

## Phase 4 evaluation and evidence

The owner authorized Phase 4 on 2026-12-24 under D19. The separate [evaluation command](EVALUATION_GUIDE.md) invokes the production CLI and reads the exported workbook tables, evidence and completion receipt. Production processing continues to use submitted data and optional inventories; fixture manifests and evaluation expectations stay in verification code.

The [versioned evaluation specification](../evaluation/SPECIFICATION_v1.md) fixes numeric expectations, finding identities, severities, source records, downstream dependencies and input hashes before execution. Accepted fixture values remain unchanged. New stable-rule mappings remain candidates until independently reviewed. Development and acceptance cohorts, primary and downstream findings, and uncovered catalog rules are reported separately.

Validation_Report.html and results.json record software/environment versions, commands, input/reference hashes, exact financial/population/link comparisons, TP/FP/FN and metric denominators, severity errors, duplicate emissions, isolated mutation outcomes, approval/recovery checks, normalized reproducibility and actual test evidence. A zero precision or recall denominator is undefined. Passing aggregate comparisons do not resolve I01's documented record-level limitation. Evaluated cases support only explicitly bounded accuracy claims.

The evaluator distinguishes failed gates from not-evaluated gates. New mapping approval, privately held blind evaluation and unresolved business eligibility remain pending. The private evaluator requires an exact frozen candidate fingerprint, reviewed external expectations and externally held input/output paths. A completed execution report supplies evidence; it does not approve a dataset or automatically complete all project acceptance gates. AI validation and productivity remain later work.

## Phase 5A local AI interfaces and review

Authorized 2026-12-25 under D20. The [versioned contracts](AI_CONTRACTS.md) separate mapping suggestions from evidence-bound explanations. The [local AI CLI](AI_WORKFLOW_GUIDE.md) reads explicit offline response files, saves unapproved drafts, supports inspection and records explicit reviewer decisions. There is no network adapter or provider-specific dependency. Offline results establish workflow behavior only; actual AI quality remains pending live evaluation and separate authorization.

Mappings bind the workbook role, selected worksheet, original header names/positions, canonical dictionary, mapping version, request/response and reviewer record. The optional per-role mapping arguments accept only approved documents, reject stale or incompatible schemas with MAP001 and retain original header/cell lineage in the audit bundle. Data rows remain subject to all deterministic rules. Mapping approval authorizes no financial or population corrections. Its content participates in mapped dataset versions, preserving exact-version release gates. Canonical commands remain supported without mapping arguments.

Explanation requests are built from completed deterministic run artifacts verified against their receipt. Responses cite exact evidence IDs and scalar claims. Amounts, currency, severity and status are checked deterministically. Unsupported/inconsistent claims require a corrected draft. Conservative text checks do not prove arbitrary free prose; every explanation requires explicit full-text and factual human review. Narration approval confers no dataset release or business-rule approval. Requests, responses, metadata, review decisions and source references remain local audit evidence.

The [integration proposal](AI_INTEGRATION_PROPOSAL.md) identifies the provider/model, outbound synthetic allowlist, credentials, request/cost bounds and independent live evaluation. Dependencies and external calls require separate owner authorization. Phase 4 finding-mapping approval, blind evaluation and D16/D18 negative-balance eligibility remain pending. The historical Phase 4 report is tied to its original frozen software candidate.

## Phase 5B/5C provider and actual-output evaluation

D21 authorizes local implementation. D22 authorizes the pinned provider installation and original bounded synthetic packet; D23 subsequently held live execution. D24 explicitly resumes that same packet against the retained packet/hold hashes on 2026-12-26. The first request and its retry returned HTTP 429, stopping the batch without model outputs or reported usage; USD 0.627 remains conservatively reserved in the shared ledger. The optional OpenAI Responses adapter uses environment credentials, exact packet hashes, data-only strict schemas, recorded model/prompt/settings, bounded retries and a persistent shared attempt/spending ledger. Unknown usage retains a full-context reservation. Provider failures preserve deterministic receipts and artifacts. A key alone cannot override the owner's execution hold.

The [candidate AI specification](../evaluation/AI_SPECIFICATION_v1.md) was written before any model execution. The [usage guide](AI_LIVE_GUIDE.md) documents actual-output scoring, repeated fixed inputs, owner decisions and the live mapping-to-narrative path. Offline SDK/transport tests remain separate from live quality evidence. Model outputs never authorize mappings or corrections. Only explicitly reviewed mappings reach deterministic intake; every free-text explanation remains subject to factual and full-text review. New payload hashes require applicable authorization and share the original budget rather than resetting it.

Actual model outputs, latency, usage estimates, per-case errors, omissions, ambiguity and unsupported-claim detection belong in the Phase 5 Validation_Report.html/phase5_results.json. Zero live outputs yield undefined metrics and not-evaluated gates. New reference acceptance, real human review, Phase 4 finding-mapping approval, blind evaluation and D16/D18 remain pending. No owner-held blind material is included.

Provider exception artifacts additionally retain selected provider error code/type, a redacted message and a validated Retry-After value when supplied. Raw exception strings, response bodies and authorization headers are excluded. Credentials and recognizable account identifiers are redacted from messages. Missing details remain null; a generic local rate_limit category does not establish the underlying cause. This diagnostic capture changes no outbound payload, generation setting, retry limit or budget rule.

D25 subsequently authorizes the original packet's supported retry after owner billing confirmation. Attempt 003 stopped with an SDK-call TypeError and no available provider status/body, leaving 0/21 outputs, no reported usage and USD 0.9405 conservatively reserved across three attempts. Original packet/case/workbook hashes, archived failed artifacts and both original reservations remain intact. Further calls are paused; actual quality, human mapping decisions, mapped processing and the separately authorized derived narrative remain pending.

D26 authorizes offline SDK diagnosis and the smallest justified fix, with no API resumption. The initialized SDK now advertises only gzip/deflate response compression. This avoids a locally reproduced incompatibility between httpx2 2.18.2 and inherited Brotli 1.0.9, whose process() rejects output_buffer_limit. Model, endpoint, JSON bodies, dependency requirements, retries and spending bounds remain unchanged. Attempt 003's missing traceback/message/response headers prevent proof of its historical cause; its provider processing remains unknown and its reservation remains intact. Installed-SDK HTTP-mock regression and all-21-payload serialization checks are offline evidence only.

D27 resumes the original packet with the verified transport fix. The evaluation driver supports a controlled --max-new-outputs pause and stops on invalid structured output or missing usage evidence. Reports retain malformed outputs in the prepared scoring denominator, count accompanying application failures and distinguish received outputs from usable outputs. Usage-based cost estimates, unknown-usage reservations and remaining shared budget are reported separately. Actual execution produced valid M01 and incomplete M02; calls stopped at M02. M02 listed an unmapped extra column but omitted its required suggestion. No input/contract/reference was relaxed to accept it. Original USD 0.9405 reservations remain intact. M02 owner review is pending; M03/M07, mapped processing and the additional narrative remain blocked. Dataset release and prior business/verification gates are unchanged.

D28 records the owner's explicit rejection of that incomplete actual M02 draft. A separate [candidate response-format proposal](AI_MAPPING_FORMAT_PROPOSAL.md) replaces the generic array with required source-column properties, binds each identity and still requires explicit null values for unmapped extras. It remains offline and outside the live adapter. Normalization only reformats a complete response before invoking the unchanged strict validator; it never fills missing entries or selects fields. The candidate changes prompt/schema and needs its own exact outbound authorization. Original responses, accepted fixtures, scores, usage, ledger, dictionary and strict validation behavior are preserved. Correct individual field suggestions do not establish usable whole-response output or human approval.

D29 supplies that separate authorization for one exact revised M02 pilot. The reviewed v2 wire builder and normalizer are shared from provider_mapping_v2; the provider selects this protocol only for a matching versioned packet and hash-bound authorization. The initial integration permits one mapping entry, one output and at most two attempts under the unchanged bounded transient-retry policy. New ledger entries carry their packet hash; a new output directory cannot reset the pilot's bound. Raw provider text/envelope and version-2 response are retained separately from normalized version-1 suggestions, with request/wire/raw/normalized hash bindings. No entries/nulls/choices are invented; the original strict validator remains unchanged. Original v1 packet behavior, source lineage, financial rules and human-approval gates remain authoritative. This pilot completed with a valid ten-column response, explicit null extra and nine correct business pairs, plus one extra-column ambiguity false positive. No mapping was approved and no broader batch was resumed.

D30 approves only the displayed revised M02 column choices and authorizes local remaining-packet preparation. The remaining evaluator supports an explicitly bounded revised cohort with v2 mapping wires and unchanged v1 explanation wires. Scheduled output multiplicities permit only the authorized fixed repetitions; per-wire and packet-wide attempt/output limits persist in the existing global ledger. Reused actual outputs are bound to their source packet, exact request/wire and draft hashes; their actual human decisions are read from original review artifacts. They count toward cohort scoring/variability without copying, rewriting or re-executing the approved draft. Missing scheduled outputs keep human-review gates pending. Original failed scores and reference labels remain immutable. No changed request executes until the owner separately approves the held packet; mapped-dataset narration requires a later additional authorization.

D31 authorizes the exact prepared remaining packet, excluding the mapped-dataset narrative and all human/reference approvals. It stopped after three usable new outputs and one M03 normalization failure. Actual retained keyed mapping outputs rejected before draft creation remain execution errors and contribute the frozen whole-malformed-response misses; they must not silently disappear from recall because a normalized draft could not be created. Raw data and strict validation remain unchanged. Reports distinguish received actual output, usable draft and failed model output. No inventory is recomputed to rescue a response without a separately reviewed protocol decision. Original six ledger entries/reservations, earlier failures and approved pilot remain preserved. Human M03/M07 and narrative/reference gates remain pending.

## Separate public-data demonstration

Synthetic data is the foundation for core development and independent verification. A later, separate demonstration may use appropriately licensed, anonymized public insurance data. Candidate sources include the CASdatasets French private motor files `fremotor1prem0304a`, `fremotor1freq0304a`, and `fremotor1sev0304a`, and `freMTPL2freq` and `freMTPL2sev`. Before use, verify licensing, field definitions, granularity and accounting bases. Apply only supported rules and identify unavailable inputs and unsupported checks. Phase 1A excludes public dataset downloads, redistribution and integration.

D32 records only the owner rejection of exact retained M03 and an explicit pause on the remaining sixteen requests, overriding prior execution consent until a new pause-bound resume. Failed-output reviews may record rejection only, bound to packet/request/wire/raw-response digests, without mapping choices. The original malformed score and usage stay unchanged. A separately reviewed offline v3 proposal removes model-generated redundant inventories and computes them from explicit per-column null/ambiguity state before the unchanged strict validator; it accepts no retained v2 output and supplies no financial choice. It is not a live supported packet format or outbound authorization. See [the proposal](AI_M03_CONSISTENCY_PROPOSAL.md).

D34 explicitly resumes offline work and confirms six pre-D31 attempts as the USD 0.42 incremental allowance baseline. Count all later project attempts across packets, retries and separately authorized narratives; attempts 007?010 already count USD 0.0206025. The ledger's ten opening entries and USD 0.9405 unknown reservations remain unchanged. Persistent controls/checkpoint enforce the allowance, USD 2 pre-tax shared cap, USD 5 outer ceiling and forty attempts, reserving the full next-attempt amount before submission. Invoice unavailability alone does not block offline work or supported estimate-based checks; supplied confirmed billing and known fees count conservatively without duplicate charges. Mismatched/rolled-back/interrupted accounting fails closed and a financial budget failure latches a persistent halt. Exact packet/hold and project-controls-bound API resumes remain required; none is created by offline consent.

D34 integrates the exact D32 v3 builder and normalization path behind a separately authorized packet format, without changing the reviewed wire, existing v1/v2 serialization, strict validator, field decisions or financial processing. A separate one-output M03 pilot is held pending explicit outbound authorization. Future derived mapped-narrative packets explicitly use the explanation v1 protocol, a single-output/two-attempt bound and no inherited mapping/reuse schedule, while preserving the same budget/allowance. Narrative payload generation still requires the approved mapped dataset and separate outbound authorization. No actual mapped narrative, financial mapping or reference approval is manufactured. See [persistent controls](AI_BUDGET_CONTROLS.md).
