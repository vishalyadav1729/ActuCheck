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

Phases 5B/5C implementation/preparation are authorized under D21, with pinned SDK/tokenizer installed under D22. D27 resumed the original packet using transport fix cd68731. Controlled attempt 004 produced a usable M01 output; attempt 005 produced an incomplete M02 mapping, and the driver stopped. There are 2/21 received outputs, only one usable, and five shared attempts. Reported usage is 2015 input/1180 output tokens with USD 0.00682125 estimated cost; the original USD 0.9405 unknown-usage reservation remains intact, leaving USD 1.05267875 under the shared cap. Calls are paused after the M02 contract failure. The [live evaluation guide](docs/AI_LIVE_GUIDE.md) documents actual results, source-layout review and preserved evidence. Phase 5 remains incomplete; human reviews, independent reference approval and existing Phase 4/business gates remain pending.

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
