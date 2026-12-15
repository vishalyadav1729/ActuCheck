# Project specification

## Requirement status

**Confirmed** identifies a requirement in the project brief. **Proposed** identifies a design or acceptance detail for owner review. The proposed accounting conventions and their alternatives are tracked in the [decision log](DECISION_LOG.md).

| ID | Confirmed requirement |
| --- | --- |
| C01 | The MVP uses synthetic personal auto data from policy, claims and independent financial control workbooks in Excel. |
| C02 | Validate schemas and record values, detect duplicates and insurance inconsistencies, reconcile data across files and report exceptions. |
| C03 | Preserve original inputs, make cleaning traceable, and require human approval for ambiguous mappings and consequential corrections. An unusual transaction can be valid. |
| C04 | Use deterministic Python for approved rules and financial calculations. AI can assist with interpretation, suggestions, documentation and reporting. Financial changes require human approval. |
| C05 | Keep data validation and software verification distinct. Establish expected results independently, preserve an audit trail and measure productivity alongside accuracy. |
| C06 | This phase is planning only. The owner reviews and approves requirements before application logic is implemented. |

## Proposed architecture

Use one local Python package with a command-line entry point, a versioned schema and rules, and tests that call both package functions and the CLI. Start with a single-user run for one portfolio, currency and reporting period.

```text
Excel workbooks + run settings + approved corrections
  -> intake and typed records with source references
  -> validation and policy/claim linkage
  -> approved corrections on a derived copy, followed by revalidation
  -> financial aggregation and reconciliation
  -> exception, reconciliation and audit files in a local run folder
```

- Use openpyxl to inspect cells and retain sheet and row provenance. Use pandas for tabular checks or joins where it simplifies the code. Keep money in exact integer minor units after parsing and use Python integer arithmetic for totals.
- Keep ingestion, rules, reconciliation and reporting in a few ordinary modules. Run the same validation and reconciliation functions from any future Streamlit view.
- Use local JSON and CSV output first. Use independent SQL or Excel as a verification reference. Consider SQLite as application storage if persistent run search or review warrants it. Defer the LLM API and UI until the deterministic workflow has passed verification.

## Proposed functional requirements

| ID | Proposed behavior and acceptance evidence |
| --- | --- |
| F01 | Accept explicitly selected `.xlsx` inputs and worksheet names for the three workbook roles. Require a run portfolio label, period and currency. Record input file hashes and schema and mapping versions. Report unreadable workbooks, missing sheets, and missing or conflicting headers as blocking input issues. |
| F02 | Use canonical headers or an approved header mapping. Report missing values, type or format failures, unknown enum values, and ambiguous or duplicate headers with row or column evidence. Report extra columns and exclude them from the validated dataset unless mapped. Required cells must contain literals. |
| F03 | Validate the business keys, full-row repeats, date order, period and valuation alignment, and claim coverage under the rules in the dictionary. Return findings with rule IDs, severity, source evidence and a plain-language explanation. Route potentially legitimate business exceptions to review. |
| F04 | Resolve each claim to one accepted policy-term row for the run using its policy ID and loss date. Report missing, invalid or ambiguous matches. Preserve evidence for claims and candidate terms, and guard against joins that multiply financial rows. |
| F05 | Permit safe parsing and formatting under versioned rules. Apply a consequential correction only from a human-approved record bound to the input hash, sheet, row, field and original value. Reject stale or conflicting corrections, retain original values and rerun affected checks before reconciling the derived data. |
| F06 | For each required metric, show the eligible computed amount, independent control amount, signed variance (computed minus control), tolerance, status, and relevant row counts and blockers. Match the controls on period, currency, valuation where applicable and metric basis using the run's declared portfolio. Preserve control row evidence. |
| F07 | Distinguish verified matches, variances and results that cannot be established. Under the proposed exact tolerance, a comparable zero difference matches. Missing or ambiguous controls, incompatible bases or incomplete relevant source populations yield an indeterminate result even when an available subtotal equals the control. |
| F08 | Export exception and reconciliation tables and an audit manifest containing input and output references, versions, settings, findings, inclusion decisions and corrections. Link each finding, correction and exclusion to its source. Retain evidence for blocked runs that reach intake. |
| F09 | Once explicitly enabled in a later phase, suggest column mappings and draft report text from verified results. Require a person to approve ambiguous mappings and review narrative output against the deterministic findings. |

### Findings and reconciliation outcomes

- A **blocking** finding prevents a reliable result at its point of impact. For example, a malformed paid amount blocks the paid and derived incurred metrics, and a missing claims sheet blocks all claims metrics.
- A **review** finding is a plausible business exception. A valid signed amount remains eligible, with the review flag recorded. Record unresolved review items in the run summary so the owner can distinguish a numeric match from completed review.
- An **informational** finding explains a handling choice such as an unused column.
- Check shared eligibility conditions such as key, scope and required claim linkage before the fields used in each metric. For each metric, report **matched**, **variance**, or **indeterminate**. A provisional subtotal can be shown for diagnostics with its exclusions and affected scope. A run with any required variance, indeterminate metric or unresolved required review remains open. When row eligibility or scope is unclear, block the affected metric and explain why.

## Proposed non-functional requirements

| ID | Proposed requirement |
| --- | --- |
| N01 Reproducibility | With the same workbook bytes, approved corrections, configuration and software version, repeat runs yield the same normalized results and finding order. Run IDs, timestamps and environment-specific paths are execution metadata. |
| N02 Auditability | Persist an input manifest with hashes and workbook roles, run scope, version and schema/rule/mapping identifiers, corrections with before and after values and reviewer details, coverage and eligibility outcomes, and references to report artifacts. Keep source row IDs traceable through transformations. |
| N03 Integrity and recovery | Open source workbooks for reading. Publish a final run status only after required artifacts have been written successfully. Keep failed or incomplete attempts distinguishable from completed runs. A retry produces a new run or reuses a result only after verifying its inputs and configuration. |
| N04 Data handling | Use local synthetic inputs, literal cell values and designated workbook sheets. Keep secrets out of Git and run artifacts. Test spreadsheet-facing exports with formula-like text and provide a safe rendering that preserves the audit evidence. |
| N05 Maintainability | Keep deterministic rules and reporting independent of the interface. Give each rule a documented purpose, inputs and finding behavior. Record the supported Python and dependency versions and repeatable verification commands during Phase 1. |
| N06 Usability and performance | Provide a documented command, a readable run summary and actionable findings. Measure elapsed time and human review time on declared workbook sizes. Agree any runtime or size targets after a baseline is measured. |
| N07 Verification | Demonstrate the result against independently derived expected totals and exceptions. Exercise boundary cases, regressions and reproducibility, and report precision, recall and productivity results before claiming improvements. |

Field semantics and inclusion rules are in the [data dictionary](DATA_DICTIONARY.md). Verification and release evidence are in the [validation plan](VALIDATION_PLAN.md).
