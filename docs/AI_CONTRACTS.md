# Local AI contracts v1

Phase 5B retains these business contracts and adds [provider wire schemas](../src/actucheck/provider_formats.py). Live metadata also records prompt_version, generation_settings, latency_ms, input_token_estimate, cost_nano_usd and cost_kind. Generation settings specify output bound, reasoning effort, storage/background flags, SDK/manual retries and timeout. SDK responses and failures remain in local provider artifacts. execution_mode distinguishes live_model from offline_transport_test. The owner's current execution hold is documented in the [live guide](AI_LIVE_GUIDE.md).

The authoritative local validators are [ai_contracts.py](../src/actucheck/ai_contracts.py), [ai_mapping.py](../src/actucheck/ai_mapping.py), [ai_explanations.py](../src/actucheck/ai_explanations.py) and [ai_workflow.py](../src/actucheck/ai_workflow.py). They use the Python standard library and existing openpyxl only. There is no network adapter or provider dependency. A future provider must satisfy `LocalResponseProvider.respond(request) -> (response, metadata)` and the same local validators.

All documents are UTF-8 JSON objects. Integer `version: 1` and the exact task `kind` are required. Unknown fields, duplicate properties, NaN/Infinity and unsupported versions are rejected. Local submitted JSON is limited to 2 MB. Money claims are exact integer cents or null, never floating-point or formatted decimal amounts. Hashes identify content; they authenticate no reviewer.

`digest` is SHA-256 of ASCII-escaped, sorted, compact JSON with finite numbers. A request's `request_id` hashes every other request field. Schema/evidence hashes bind their complete respective objects. Object key order does not affect a digest; ordered source columns do. A response must echo the exact request ID and schema/evidence hash.

## Mapping request and response

| Kind | Exact fields in addition to version/kind |
| --- | --- |
| `mapping_request` | `request_id`, `source_schema`, `schema_sha256`, `canonical_fields` |
| `mapping_response` | `request_id`, `schema_sha256`, `mapping_version`, `suggestions`, `unmapped_columns`, `unmapped_fields` |

`source_schema` has integer version 1, workbook_role, worksheet, canonical_schema_sha256 and ordered columns `{column, name}`. Names are exact unique literal headers; positions are positive Excel column numbers. Blank headers are excluded; positions of named columns remain exact. `canonical_fields` is the role-specific name/type dictionary. Every canonical header is required, including control headers whose row values can be conditionally blank. No data values are sampled.

Every response suggestion has exactly:

```json
{
  "source_column": 9,
  "source_name": "Balance A",
  "canonical_field": null,
  "evidence": ["The label does not distinguish cumulative paid from ending reserve."],
  "ambiguous": true,
  "alternatives": ["paid_loss_to_date", "case_reserve"],
  "confidence": 0.99
}
```

Every named column needs exactly one suggestion. Canonical targets/alternatives must belong to the specified workbook role. Confidence is null or a number in [0,1], explicitly uncalibrated. `unmapped_columns` is the sorted list of null-target or ambiguous columns. `unmapped_fields` is the sorted list of canonical fields without an unambiguous suggestion. Duplicate proposed targets are a review issue; final mappings cannot contain them. Model evidence is an assertion for inspection, not source approval.

`mapping_review` requires draft_sha256, explicit approve/reject decision, mapping_version, choices, reviewer, approved_at, rationale and evidence_ref. Time requires an explicit timezone. Each choice identifies source_column, exact source_name, canonical_field or null, and a nonblank rationale. Approval requires complete source-column accounting and every required canonical target exactly once. A reviewer can resolve ambiguity or retain an unmapped extra column using source evidence. No value conversion, arithmetic, inferred default, identifier invention or financial correction is expressed by a mapping.

`approved_mapping` embeds the immutable draft and review plus approval_sha256. Intake verifies the retained response and checks, explicit approval, exact schema and dictionary binding, mapping version, target validity and content hash. Schema approval can be reused for different data rows under the identical source schema; each run still hashes and validates its own input values. A changed label, position, worksheet, role, dictionary, mapping choice or approval record invalidates the applicable binding. Changing approved mapping content also changes the derived dataset version. Reviewer identity is a local assertion, without login authentication or digital signature.

## Explanation request and response

| Kind | Exact fields in addition to version/kind |
| --- | --- |
| `explanation_request` | `request_id`, `dataset_version`, `artifact_sha256`, `facts`, `evidence_sha256` |
| `explanation_response` | `request_id`, `evidence_sha256`, `draft_text`, `evidence_refs`, `claims` |

Requests are built from completed Phase 3 run receipts after checking every artifact's hash. Facts are `{evidence_id, kind, values, sources}`. Kinds are run, finding, financial and populations. Values are named exact scalars; source entries contain role, sha256, worksheet, row, field and column. Absolute paths and original source values are omitted. The [proposal](AI_INTEGRATION_PROPOSAL.md#exact-proposed-outbound-data) lists the exact supported fields. A null verified amount stays null; a diagnostic subtotal is a separately named field. A matched aggregate does not prove all records are correct.

An example factual claim is:

```json
{"evidence_id": "financial:paid_loss_to_date", "field": "variance_cents", "value": 10000}
```

Every claim must cite an available fact in evidence_refs and match its named value and type exactly. Claims about money, currency, rule, severity, status and counts use the same comparison. Unknown refs, unsupported fields and inconsistent claims are flagged. Repeated claims and malformed envelopes are invalid responses. Conservative text checks flag recognizable uncited currencies, amounts, statuses, severities and rule IDs. They do not establish the truth or completeness of arbitrary prose: omitted facts, causality, negation and other unsupported statements still require human inspection. All prose remains `draft_awaiting_human_review`.

`explanation_review` requires draft_sha256, decision, text_reviewed, facts_reviewed, reviewer, approved_at, rationale and evidence_ref. Approval requires true factual/full-text review flags, no structured or recognized-text issues, and a fresh request rebuilt from the exact unchanged run artifacts. An accepted decision is `human_approved_draft`; it cannot approve corrections, business eligibility or dataset release. Rejection remains a retained decision.

## Draft and audit format

`ai_draft` embeds request, response, model_metadata, response_valid, issues, status and free_text_verification. Rebuilding checks must reproduce the retained draft. Metadata permits provider, model, execution_mode, live_ai_quality, provider_request_id and usage with nonnegative integer input_tokens/output_tokens. Available metadata is retained; no credential field is supported. Phase 5A uses only `FileResponseDouble` and marks it offline_workflow_test/live_ai_quality not_evaluated.

Draft folders contain draft.json, review_template.json and escaped Draft_Review.html. Invalid JSON additionally retains raw_response.txt; malformed responses never become executable mappings. Review folders retain submitted_review.json and review_outcome.json, with approved_mapping.json or explanation_decision.json when applicable. Rejected submissions retain their error and submitted evidence. Existing output files/folders are protected from overwrite.

Mapped processing adds Mappings sheets to the exception/audit workbooks and schema_mappings in evidence.json. Original column names, approved choices, source positions, request/response, metadata and reviewer decision remain traceable to actual workbook hashes and physical rows. Incompatible approvals produce blocking MAP001. Unmapped extra columns remain INT007 and are excluded from canonical processing. Ordinary canonical commands continue without mapping documents. Source formulas remain invalid data and spreadsheet-readable text remains inert.
