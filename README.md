# ActuCheck

AI-assisted insurance data validation, reconciliation and audit engine with independent software verification, automated quality controls and human oversight.

## Business problem

Personal auto policy, claims and finance teams often work from separate Excel extracts. A repeated row, mismatched reporting period or omitted claim can change a total that appears plausible. Manual checks take time and can be difficult for a second reviewer to reproduce. ActuCheck aims to make those checks repeatable and show how each exception, correction and reconciliation result was produced.

## Objectives

- Automate routine workbook validation, preparation and cross-file reconciliation.
- Detect missing, inconsistent, duplicate and logically invalid records while allowing legitimate insurance exceptions to be reviewed.
- Preserve source workbooks and record the evidence behind every approved correction.
- Recalculate and reconcile financial totals using deterministic Python, then verify the implementation independently.
- Measure time saved on the same tasks and against the same accuracy criteria, including the time spent reviewing exceptions.
- Use AI to assist with interpretation, documentation and reporting. Consequential decisions remain with a human reviewer.

## Scope and planned capabilities

The confirmed MVP uses synthetic personal auto data from policy, claims and independently prepared financial control workbooks in Excel.

The planned first release uses a local Python command line to check workbook schemas and values, match claims to coverage, reconcile submitted amounts and export exception, reconciliation and audit evidence. The approved scope is one synthetic portfolio, one calendar month and CAD in exact cents. It will reconcile independent record counts alongside financial totals and distinguish provisional cleaned data from approved data. The final portfolio release requires AI-assisted interpretation of unfamiliar schemas, column-mapping suggestions, plain-language exception explanations and audit summaries. Approved rules, transformations and calculations remain deterministic. Streamlit follows verification and benchmarking. External API use requires explicit authorization.

## Development status

D41 ran the [reviewed local end-to-end workflow](runs/phase5-reviewed-D41/e2e_processing_result.json) with MAP-A006/MAP-A011/MAP-A015. Both driver/application exited 0; CAD 450/550/300/850, five policy terms, four claims and four exact claim-policy links match the accepted golden reference. The sole finding is informational INT007 at Policies Export!J1. The dataset remains provisional; no API call, correction, reference approval or release. See [manual paths and inspection cells](runs/phase5-reviewed-D41-verification/MANUAL_INSPECTION.md).

D40 records the owner's [MAP-A015 Controls processing-mapping approval](runs/phase5-human-decisions-D40/MAP-A015/approval_receipt.json). The [timestamped current status](runs/phase5-human-decisions-D40/CURRENT_STATUS.md) supplies a complete AI description and shows five completed/119 pending decisions. The existing M03 manual-comparison rationale and approval receipt are preserved; visual observations and software binding checks remain distinct. References, financial-value changes and release remain unapproved. No API calls; budgets and halt unchanged.

D39 records the owner's [MAP-A011 processing-mapping approval](runs/phase5-human-decisions-D39/MAP-A011/approval_receipt.json) against the exact D38 draft/schema/reviewed version. Original flags, scores and rejection remain intact. The [current decision table](runs/phase5-human-decisions-D39/CURRENT_DECISIONS.md) has four completed/120 pending; [M07 / MAP-A015 is prepared for review](runs/phase5-human-decisions-D39/M07_REVIEW.html) and remains pending. References, values and dataset release are not approved. No API calls; halt and budgets unchanged.

D38 supplies the [M03 Claims-definition correction packet v3](runs/phase5-human-review-D38/REVIEW.html) and [combined M03 reference/MAP-A011 choices](runs/phase5-human-review-D38/08_M03_REFERENCE_AND_MAPPING_CHOICES.md), retaining D37 unchanged. Stable IDs and all existing decisions are preserved; new choices remain pending. Frozen file/snapshot bindings are verified. A final current-source recheck is pending release of an exclusively locked corrected-pilot Claims workbook; see [current delivery status](runs/phase5-review-corrections-D38/current_delivery_status.json). No API calls; halt unchanged.

D37 corrects the [reference guide](docs/AI_REFERENCE_REVIEW_GUIDE.md) and delivers a [new standalone human-review packet v2](runs/phase5-human-review-D37/REVIEW.html), retaining D36 unchanged. M03 source lineage is verified row by row; M04 flags, M06 processing blocks and M07 blank-cell semantics are clarified without changing frozen references or scores. The missing ChatGPT attachment comparison remains pending. No API calls or new approvals; financial halt unchanged.

D36 prepares the [complete offline human-review pack](runs/phase5-human-review-D36/REVIEW.html) and [decision table](runs/phase5-human-review-D36/DECISIONS.md): 72 mapping labels, 8 explanation references, 26 finding labels, 12 actual mapping responses and 6 actual explanations. Three prior decisions remain completed; all 121 other items are pending. API execution remains halted under the unchanged allowance guard. No new human approval is recorded. Earlier status entries below are historical.

**Current D34 status:** Offline work is explicitly resumed. The owner confirmed the six-attempt D31 allowance baseline and all-later-project-call scope. Attempts 007?010 count USD 0.0206025 against USD 0.42, leaving USD 0.3993975. Persistent controls enforce that allowance, the unchanged USD 2 shared cap, USD 5 outer ceiling and forty attempts before each maximum reservation. All USD 0.9405 unknown reservations remain intact. Missing final invoices alone do not stop offline work or estimate-based checks; known supported billing/fees count separately without double counting. No API call is authorized or made, and the sixteen-request pause remains. The M03 v3 path is implemented/tested locally with the exact reviewed D32 wire and a separately held pilot for authorization review. See [budget controls and review preparation](docs/AI_BUDGET_CONTROLS.md). Earlier status entries below are historical.

**Current D32 owner decision (2026-12-27 UTC):** The owner rejected actual M03 for its consistency-contract failure, approving neither financial mapping. The exact hash-bound rejection is retained with no field choices. All sixteen remaining requests are explicitly paused, with an additive guard that overrides the earlier D31 resume before SDK initialization. No new API call was made. Original responses, failed scores, usage, all ten ledger entries and the USD 0.9405 unknown-usage reservation remain unchanged; USD 1.027004 remains within the shared USD 2/40-attempt limits. The [offline consistency proposal](docs/AI_M03_CONSISTENCY_PROPOSAL.md) removes only redundant model-generated inventories for future v3 output, deriving them before the unchanged strict validator. It does not repair retained v2 M03, integrate the candidate live or authorize revised outbound bytes. Human M03/M07 mappings, independent references, remaining evaluation, mapped processing and separately authorized narration remain pending; Phase 5 is incomplete. Earlier entries below are historical.

D31 explicitly authorized the remaining packet. It stopped after four new attempts: M01 and M02 repetitions 2/3 succeeded; M03 returned contradictory unmapped inventories and failed strict normalization. Sixteen requests remain unsubmitted. The revised cohort has five received outputs including the approved pilot, four usable, with candidate-reference precision 36/36 and recall 36/45 including the malformed response. All M02 field choices/ambiguity flags agree across three outputs; wording/confidence varies. No explanations were called. Ten shared attempts now leave USD 1.027004 under the original cap; the USD 0.9405 reservation and original evidence remain intact. Calls stopped under D31; D32 subsequently records the rejection and explicit pause. Phase 5 remains incomplete.

D30 records the owner's approval of the revised M02 pilot's ten mapping choices; its ambiguity false positive remains unchanged. The remaining revised cohort is prepared as 20 new calls plus reuse of that approved pilot, with exact request hashes and cost assumptions in runs/phase5bc-remaining-D30/AUTHORIZATION_REVIEW.md. The packet is held pending explicit outbound authorization; no new calls were made. An [independent reference-review guide](docs/AI_REFERENCE_REVIEW_GUIDE.md) lists the candidate labels and source calculations still needing separate review. M03/M07 approval, mapped processing and the separately authorized narrative remain pending.

D29 authorized one separately hash-bound revised M02 pilot. It completed and stopped after one new attempt: provider schema accepted, all ten columns present, column 10 explicitly null and nine business mappings matching the reference. The extra column has one ambiguity false positive; the new draft awaits owner review. Pilot usage was 2587 input/696 output tokens, estimated USD 0.00507225. Six shared attempts now leave USD 1.0476065 under the original cap, with all USD 0.9405 prior reservations intact. Original M02 rejection/scores are preserved separately. No broader batch or mapping approval followed; Phase 5 remains incomplete.

Earlier D28 work recorded rejection of original M02 and prepared a [separate response-format proposal](docs/AI_MAPPING_FORMAT_PROPOSAL.md), passing 111 offline checks. D29 supplied authorization for only the completed pilot described above. Original responses, scores, usage and strict validation remain preserved; the original broader batch stays paused.

Historical original-packet execution under D27 produced 2/21 received outputs, one usable: controlled attempt 004 succeeded for M01, while attempt 005 produced incomplete M02 and stopped. That original report and its USD 0.00682125 usage estimate remain preserved separately from the D29 pilot. Phases 5B/5C implementation/preparation are authorized under D21, with pinned SDK/tokenizer installed under D22. The [live evaluation guide](docs/AI_LIVE_GUIDE.md) records actual results and current shared-budget totals. Phase 5 remains incomplete; human reviews, independent reference approval and existing Phase 4/business gates remain pending.

The owner authorized Phase 5A on 2026-12-25. The [local AI workflow](docs/AI_WORKFLOW_GUIDE.md) provides versioned mapping/explanation contracts, explicit reviewer decisions, approved schema mapping at intake and evidence checks for draft narratives. Offline demonstrations use explicit file-response test doubles and supply no live-model quality evidence. The [integration proposal](docs/AI_INTEGRATION_PROPOSAL.md) awaits separate authorization for provider dependencies and external requests. Phase 4 finding-mapping approval, blind evaluation and D16/D18 eligibility decisions remain pending.

The owner accepted Phase 2 for its reviewed scope and authorized Phase 3 on 2026-12-24. The [local command](docs/CLI_GUIDE.md) adds approved corrections, independent population checks and exact-cent reconciliation with `--reconcile`. It retains validation-only behavior, source evidence and the accepted [golden reference](tests/fixtures/golden/REFERENCE.md), [Phase 1B cases](tests/fixtures/development/README.md), and [Phase 1C reference cases](tests/fixtures/phase1c/REVIEW_GUIDE.md). Derived datasets remain provisional until exact-version release approval.

The owner authorized Phase 4 on 2026-12-24. The [evaluation guide](docs/EVALUATION_GUIDE.md) provides one command that executes the CLI, compares exported reports with the [versioned evaluation reference](evaluation/SPECIFICATION_v1.md), runs eight isolated mutations and the full test suite, and publishes Validation_Report.html with machine-readable results. New finding mappings remain candidates pending independent review. Blind evaluation and unresolved business eligibility decisions remain open gates.

## Project documents

- [Project specification](docs/PROJECT_SPECIFICATION.md) defines the requirements, proposed architecture and run behavior.
- [Data dictionary](docs/DATA_DICTIONARY.md) defines row grain, fields, keys, relationships and financial bases.
- [Validation plan](docs/VALIDATION_PLAN.md) explains how to verify software behavior, reconciliation accuracy and productivity.
- [Roadmap](docs/ROADMAP.md) lays out the work and acceptance criteria by phase.
- [Decision log](docs/DECISION_LOG.md) records owner approvals, proposed details and alternatives.
- [Development instructions](AGENTS.md) govern AI-assisted changes, evidence and human approval.
