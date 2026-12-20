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

On 2026-12-20, the owner accepted Phase 1A for its stated scope and authorized Phase 1B. The project contains [blank templates](templates), the accepted [DEMO_AUTO golden reference](tests/fixtures/golden/REFERENCE.md), and [controlled development cases](tests/fixtures/development/README.md) with fixture-integrity checks. The golden reference remains fixed. Further implementation requires owner authorization.

## Project documents

- [Project specification](docs/PROJECT_SPECIFICATION.md) defines the requirements, proposed architecture and run behavior.
- [Data dictionary](docs/DATA_DICTIONARY.md) defines row grain, fields, keys, relationships and financial bases.
- [Validation plan](docs/VALIDATION_PLAN.md) explains how to verify software behavior, reconciliation accuracy and productivity.
- [Roadmap](docs/ROADMAP.md) lays out the work and acceptance criteria by phase.
- [Decision log](docs/DECISION_LOG.md) records owner approvals, proposed details and alternatives.
- [Development instructions](AGENTS.md) govern AI-assisted changes, evidence and human approval.
