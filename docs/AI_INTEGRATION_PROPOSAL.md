# Phase 5A integration proposal

**For owner review, 2026-12-25. External integration is not authorized.** Phase 5A implements local interfaces and explicit test doubles. Actual AI quality remains not evaluated. Phase 4 finding-mapping approval, blind evaluation and D16/D18 business eligibility decisions remain pending.

## Proposed provider and model

Use OpenAI's Responses API with the specific snapshot **gpt-5.4-mini-2026-03-17**, text-only requests and strict structured outputs. Its official page currently lists Responses and Structured Outputs support and a modest token price. This is a proposed bounded demonstration model; its quality on ActuCheck is unmeasured. Recheck availability, account access and rates at authorization. The [model documentation](https://developers.openai.com/api/docs/models/gpt-5.4-mini) identifies the snapshot and pricing. The [quickstart](https://developers.openai.com/api/docs/quickstart) documents initial setup.

Keep prompts, response schemas and local business validation versioned. Handle refusals, incomplete output and API failures as unusable suggestions requiring review. A schema-conforming result can still be factually wrong; retain local semantic checks and human review. See [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs).

Serialize source labels and evidence as untrusted JSON data, separate from system instructions. Do not accept model tool calls or executable transformations. Keep model text outside workbook execution and deterministic financial logic.

## Exact proposed outbound data

Only explicitly approved synthetic requests would be sent. The first proposed batch uses S01–S04 mapping layouts and explanation runs for golden, B01–B05, C03 and C05. Additional adversarial variants and repeats must remain within the approved attempt budget. Prepare and review their expectations before live execution. No private blind data is included.

| Request | Exact permitted fields |
| --- | --- |
| Common | Contract version, task kind, request hash, static instructions and response-format definition. |
| Mapping | `source_schema.version`, workbook role, selected synthetic worksheet name, canonical-dictionary hash, ordered source column numbers/names; `schema_sha256`; `canonical_fields`. All source labels are listed in [reference_v1.json](../tests/fixtures/ai_offline/reference_v1.json). No data-row values or identifier samples. |
| Explanation envelope | `dataset_version`, artifact filename/hash pairs, `evidence_sha256`. |
| Run fact | Synthetic portfolio label, period start/end, valuation date, CAD, dataset version/status and validation status. |
| Finding facts | Evidence ID/kind; deterministic rule ID, severity and existing deterministic explanation; source role, input SHA-256, selected worksheet, Excel row/column and canonical field. Related sources have the same fields. |
| Financial facts | Metric, basis, currency, control/verified/variance/diagnostic integer cents or null, status, diagnostic complete-row count, active row count and review state. Source/control references have the source fields above. |
| Population facts | Metric, basis, status, physical/active/distinct/control/verified counts, count variance/raw variance, identifier status; the same source/control references. |

Explanation requests omit absolute paths, original workbook cells, row identifier lists, mapping/correction/release approval documents, reviewer identities and credentials. The mapper also omits workbook bytes and formulas. The selected runs may contain synthetic record identifiers inside deterministic finding explanations; those explanation strings are included in the approved payload for inspection. Mapping evidence text and model output are untrusted suggestions. Before enabling any adapter, show and approve the exact serialized outbound request and its hash; reject any unlisted field. Local workflows do not currently transmit these payloads.

## Credentials, retention and limits

After authorization, install a pinned `openai` SDK version in the project's local environment with reviewed dependency changes. Keep the key in the process environment as `OPENAI_API_KEY` or an owner-managed secret store, using a restricted project credential. Do not put it in commands, Git, model messages, logs or audit files. Disable SDK debug logging and redact authorization headers from operational errors. Official [production guidance](https://developers.openai.com/api/docs/guides/production-best-practices) covers key handling.

Propose foreground requests, `store: false`, no tools, file uploads, remote retrieval, conversations or background processing. API data is not used for model training by default unless the account opts in. Abuse-monitoring logs can retain content for up to 30 days, with stated exceptions; `store: false` does not establish zero retention. Account-specific controls need confirmation. See [official data controls](https://developers.openai.com/api/docs/guides/your-data).

Proposed client limits: **40 attempted calls total**, including retries; **10,000 input tokens and 3,000 output tokens per call**, including instructions and output schema; one concurrent call, 30-second timeout, at most one retry for a transient failure, counted toward the same cap. Use non-reasoning mode, no billable tools and an explicit client-side USD 2 budget ledger. Stop before submitting a request whose maximum charge would exceed the budget. Truncated evidence must never be silently summarized into a supposedly complete request. Oversized requests require a reviewed partition or rejection. These live limits are design proposals, not implemented live controls.

Disable implicit SDK retries (`max_retries=0`); perform only the counted retry above. Include a reviewed compatible token counter in the later dependency proposal and reject requests whose bound cannot be established. Confirm project budget settings as a second control alongside the client ledger.

Published standard text rates are USD 0.75/million input and USD 4.50/million output tokens. Assuming uncached input, the token-bound estimate is `40 × (10,000 × 0.75 + 3,000 × 4.50) / 1,000,000 = USD 0.84`. A typical 20-call batch at 3,000 input/1,000 output tokens estimates USD 0.135. Prices exclude tax and currency conversion; these are estimates, not incurred charges. The [official model pricing](https://developers.openai.com/api/docs/models/gpt-5.4-mini) supplies the rates. The USD 2 cap is proposed headroom, not permission to spend.

## Live evaluation and required decisions

Freeze reviewed mapping labels, ambiguity/unmappable labels, narrative facts and source references before live testing. Freeze model snapshot, prompt, contract, code and outbound hashes. Report mapping pair TP/FP/FN and precision/recall with denominators, missing required fields, incorrect role mappings, missed ambiguity and incorrect forced mappings on unmappable columns. Score ambiguous A/B balances separately from clear labels. Confidence scores remain uncalibrated.

For narration, compare every structured fact with exact deterministic amounts, currency, status, severity and source IDs. Count unsupported facts and omissions separately. Have an independent reviewer inspect all free prose for contradictions, unsupported causal claims and clarity. Record drafts rejected, corrected and approved and human review effort. Proposed live gates are zero unsupported consequential claims, zero unreviewed mapping use and explicit treatment of every declared ambiguity. These live targets and sample composition await owner review. Offline workflow passes provide no model accuracy score. Private blind evaluation and later productivity measurement remain separate.

Specific authorization requested **before** implementation or external calls:

1. Approve the provider, snapshot, data-field allowlist, exact outbound request previews and retention handling.
2. Authorize installing a reviewed, pinned provider SDK and its dependency changes.
3. Authorize at most 40 calls and USD 2, using your chosen API project/credential and the limits above.
4. Approve the independent live evaluation reference and reviewer before making quality claims.

Review of Phase 5A alone authorizes none of these external actions. No key is needed to inspect or run the local demonstration.
