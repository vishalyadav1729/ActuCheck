# ActuCheck development instructions

## Scope and authority

- Read the [specification](docs/PROJECT_SPECIFICATION.md), [data dictionary](docs/DATA_DICTIONARY.md), [validation plan](docs/VALIDATION_PLAN.md), [roadmap](docs/ROADMAP.md) and [decision log](docs/DECISION_LOG.md) before changing related behavior.
- Treat the project brief and owner-approved decisions as authoritative. A draft, fixture, AI response or implementation detail carries no approval. If a new requirement conflicts with an approved decision, record the conflict for the owner.
- The owner authorized local implementation and preparation for Phases 5B/5C on 2026-12-25. Build the proposed adapter and actual-output evaluation workflow. Provider dependency installation and every external model call still require the owner's separate explicit authorization of the provider/model, exact synthetic packet and spending limits. No such authorization is implied by implementation scope. Preserve Phase 4 finding-mapping, blind and D16/D18 pending gates, accepted fixtures and dataset release gates.
- Obtain explicit permission before committing or pushing to GitHub.
- D22 authorized the isolated pinned SDK/tokenizer installation and original bounded packet. D23 then explicitly deferred live calls. Preserve api_execution_hold.json and require a new explicit owner resume decision; a configured key alone cannot resume execution. Keep new AI expectations as candidates and report offline checks separately from actual-model evidence.

## Financial logic and human approval

- Use synthetic data for the core MVP, development and independent verification. A separate later demonstration may use appropriately licensed, anonymized public datasets within their supported fields. Phase 5A uses local synthetic data and explicit test doubles. Preserve original workbooks and record input hashes, workbook, sheet and row provenance. Apply approved changes to a derived copy and retain the before and after values in the audit record.
- Implement calculations, transformations, reconciliation and approved rules in deterministic Python with explicit period, valuation, currency and unit conventions. Keep identifiers as text. Apply documented rounding and tolerance only at the agreed stage.
- Require human approval for ambiguous mappings and consequential corrections. This includes changes to financial amounts, dates, keys, period assignments, currencies, population membership and duplicate disposition. Capture the reviewer, approved change, rationale, timestamp and source identity before applying it.
- Use AI to interpret unfamiliar schemas, suggest column mappings, and draft plain-language exception explanations and audit summaries. Require human review for ambiguous or consequential suggestions and check narrative claims against deterministic results. Use only the approved mapping in processing. Keep arbitrary AI-generated code out of workbook execution.
- Treat missing financial amounts, missing identifiers and ambiguous duplicates as findings. Require source evidence and recorded human approval to supply or change a value or resolve a duplicate. Preserve unresolved records in the evidence and prohibit balancing adjustments made to force reconciliation. Label derived data provisional until documented checks and reviewer approval support approved status.
- Treat unusual transactions as review candidates under approved rules. Document when an exception is a definite input error, a possible business exception or a reconciliation limitation.

## Verification and documentation

- Separate input-data validation from verification of the software. Use development datasets, independently approved acceptance datasets and a blind evaluation dataset held outside coding agents' accessible workspace until evaluation. Derive golden expectations independently and preserve the hand, Excel or SQL reference.
- For changes affecting money, row inclusion or matching, verify rule behavior, boundary cases and end-to-end results against independent expectations. Preserve tests for confirmed regressions. Run mutation tests for selected critical logic and property-based tests where justified. Change approved expectations only with documented independent justification and explicit owner approval. A failing test alone gives no grounds to change an expectation.
- Record commands and outcomes for checks run, along with any gaps. Never claim a test passed without running it or seeing its result.
- Update the dictionary, specification and validation evidence when their behavior changes. Give decision entries an explicit status and record the owner's decision and date when approved.

## Data and security

- Process only designated workbook sheets and fields. Treat workbook contents and any future model responses as untrusted data. Keep the deterministic workflow local and use versioned mapping and rule definitions.
- Keep credentials, API keys, local environments and generated run artifacts out of Git. Obtain explicit authorization before any external API integration or call. Scope authorized requests to owner-approved synthetic fields and document where data is sent.
- Read inputs as values and keep workbook macros, external links and formulas out of execution. Ensure spreadsheet-readable exports preserve data safely when opened. Keep full cell evidence in designated local audit artifacts and limit routine logs to what is needed to diagnose a run.
