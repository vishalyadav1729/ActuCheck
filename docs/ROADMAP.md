# Roadmap

The Phase 0 planning stop and owner review are confirmed. Later milestones, scope boundaries and acceptance criteria are **proposed**. Each phase builds on the approved requirements and evidence from the preceding phase.

| Phase | Deliverables | Acceptance criteria |
| --- | --- | --- |
| **0. Project planning** | Review the starting repository and provide the seven planning documents with a local architecture, data model and decision log. | Documents cover the brief and identify unapproved requirements and accounting choices. The owner has a review checklist. Phase 0 ends at documentation delivery. |
| **1. Foundation and independent reference cases** | After owner approval, set up the minimal Python package, dependencies, CLI skeleton, pytest workflow, canonical workbook templates and first synthetic golden and corrupted fixtures. Derive expected links, findings and totals independently in SQL or Excel. | A documented command runs the test scaffold. The owner confirms the workbook format, accounting bases and reference case derivations. Fixtures include valid adjustments and cutoff boundaries and carry known expected outcomes. |
| **2. Intake, validation and linkage** | Read the three workbook roles, capture provenance, validate schema, values, keys and dates, identify duplicates and link claims to policy terms. Export findings. | CLI integration tests show traceable findings for malformed and ambiguous rows, exact coverage-boundary behavior, and correct handling of clean and valid-but-unusual cases. Input hashes agree before and after runs. |
| **3. Reconciliation and approved cleaning** | Implement exact aggregation and control matching, approval-bound corrections, revalidation and audit artifacts. | Golden totals and variances match the independent reference exactly. Missing controls and incomplete populations produce indeterminate results. Corrections require a current approval, preserve original inputs and show before and after evidence. |
| **4. Independent verification and portfolio demonstration** | Complete boundary, corruption, regression and reproducibility checks. Measure precision, recall and productivity, and document the demo workflow and limitations. | Release gates in the validation plan are met or explicit deviations are approved. The demo reproduces from documented commands and shows time and accuracy using the same review criteria for both workflows. |
| **5. Optional user interface and AI assistance** | Evaluate a Streamlit interface, AI-assisted mapping and narrative drafts, or SQLite persistence if run history warrants it. | The interface produces the same deterministic results as the CLI. AI suggestions remain subject to the approved human workflow, and reviewed narratives agree with deterministic outputs. The owner approves any external API use. |

## Phase 0 approval checklist

1. Confirm the [decision log](DECISION_LOG.md) entries for the claim snapshot and its historical coverage, payment and reserve bases, reporting cutoff, duplicate disposition, legitimate negatives and exact reconciliation.
2. Confirm the proposed local CLI architecture, correction workflow and independent verification approach.
3. Record approved choices in the decision log, update affected requirements and authorize Phase 1.

Phase 1 starts with an approved data contract and independent reference calculations. Those early fixtures establish the expected results before validation, linkage and reconciliation rules are implemented.
