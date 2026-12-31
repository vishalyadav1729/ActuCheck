# M03 consistency diagnosis and offline proposal — D32

**Current D34 status:** Offline work is explicitly resumed. The owner confirmed the six-attempt D31 allowance baseline and all-later-project-call scope. Attempts 007–010 count USD 0.0206025 against USD 0.42, leaving USD 0.3993975. Persistent controls enforce that allowance, the unchanged USD 2 shared cap, USD 5 outer ceiling and forty attempts before each maximum reservation. All USD 0.9405 unknown reservations remain intact. Missing final invoices alone do not stop offline work or estimate-based checks; known supported billing/fees count separately without double counting. No API call is authorized or made, and the sixteen-request pause remains. The M03 v3 path is implemented/tested locally with the exact reviewed D32 wire and a separately held pilot for authorization review. See [budget controls and review preparation](AI_BUDGET_CONTROLS.md). Earlier status entries below are historical.

The owner rejected actual M03-1 for violating the existing consistency contract. This supplies no financial mapping approval. The exact rejection is retained in [failure_review.json](../runs/phase5bc-remaining-D30/responses/M03-1/failure_review.json), bound to packet, request, wire and raw-response hashes, with an empty choices list. The raw response, failed score, reported usage and spending ledger remain unchanged. A new additive execution pause overrides the earlier D31 resume. All sixteen unsubmitted requests remain paused; no new API call is authorized or performed here.

## Exact failure

The original prompt requires null/ambiguous columns in `unmapped_columns` and fields without an unambiguous target in `unmapped_fields`. The response schema requires those arrays but cannot enforce their agreement with eleven separate suggestions. The unchanged strict validator enforces that relationship.

| Column | Retained tentative target | Retained ambiguous flag | Strict interpretation |
| --- | --- | --- | --- |
| 9, Balance A | paid_loss_to_date | true | unresolved; tentative target is not established |
| 10, Balance B | case_reserve | true | unresolved; tentative target is not established |

Both retained inventory arrays are empty. The required sets are columns `[9, 10]` and fields `["case_reserve", "paid_loss_to_date"]`. A column is unresolved when its target is null **or** its ambiguity flag is true; a field is established only by a non-null, unambiguous suggestion. The model's tentative targets do not override its ambiguity flags. This is a schema-valid but semantically inconsistent model output, not a transport failure. Correct individual suggestions do not make this whole response usable; its existing whole-response failure score is preserved.

## Existing contract permits uncertainty

The existing v2 contract accepts explicit null for each balance, `ambiguous: true`, role-compatible alternatives containing both financial fields, and the two corresponding unresolved inventories. This was exercised with a separately constructed offline fixture, not a repaired copy of M03. See [valid v2 uncertainty](../runs/phase5bc-m03-remediation-D32/offline_valid_uncertainty_v2.json). Therefore the failure does not establish an impossible contract or justify guessing either financial meaning.

## Proposed future format

The offline v3 candidate removes only the two redundant model-generated inventories. All eleven fixed column keys, source identities, required explicit nullable targets, evidence, ambiguity flags, alternatives and confidence remain required. Python derives the two inventories from those complete suggestions, then runs the **unchanged strict validator**. The prompt describes that derivation and retains the instruction to express competing meanings with explicit null and ambiguity. No financial target is filled, swapped or inferred by normalization.

The candidate accepts only new version-3 responses without inventories. It rejects retained version-2 M03, missing columns, invalid identities, invalid flags, invalid role targets and extra inventory properties. It is not connected to the live adapter. Original v1/v2 request serialization, packet hashes, validator and financial execution are unchanged. This is a proposal for future responses, not authorization to repair old output or resume the batch. Provider acceptance and actual model behavior remain untested.

Exact review artifacts:

- [Full proposed outbound JSON](../runs/phase5bc-m03-remediation-D32/outbound_proposed.json), including instructions, unchanged input, schema and settings.
- [Proposed response schema](../runs/phase5bc-m03-remediation-D32/response_schema_proposed.json), [manifest and estimates](../runs/phase5bc-m03-remediation-D32/proposal_manifest.json).
- [Offline v3 uncertainty fixture](../runs/phase5bc-m03-remediation-D32/offline_valid_uncertainty_v3.json) and [normalized offline example](../runs/phase5bc-m03-remediation-D32/offline_v3_normalized_example.json). Neither is an actual model response or approval.

Original request hash remains `sha256:de74814913e5c97f4b62e31ef3054aae438fd4d59064bc6ebbad4b55655f0199`. Original wire hash remains `sha256:5b1181fd907389c29990718095cdd734c13281b8d82e32ea6dd68331477d2599`. The exact revised wire hash is **`sha256:8564ce3b6c018dd1e807534cc29dc9b72f7d7b9b9456b661404ca18879e2da0b`**. Only instructions, structured-format name and structured-format schema change. Provider OpenAI, model `gpt-5.4-mini-2026-03-17`, Responses endpoint, source-header/dictionary input, output cap, reasoning/settings and dependency requirements do not change. Changed outbound bytes require a separate exact authorization before any call; D31 does not authorize this candidate.

## Source evidence kept separate

The wire builder takes only the existing source-header/dictionary request. It reads no reference file, workbook row or human evidence. Both financial columns have the same target and alternative domains. [Human-only source-layout evidence](../runs/phase5bc-m03-remediation-D32/human_source_layout_NOT_FOR_MODEL.json) separately preserves the original golden workbook headers and four unchanged source data rows: column 9 originally represents cumulative paid and column 10 closing reserve. Those independently preserved assignments can support a later owner decision, but no such decision is recorded here. Neither those assignments nor sample row values appear in the proposed model input. No approval follows from agreement with an AI output.

## Cost and limits

For review, this is **one proposed M03 request**, not a replacement authorization for the sixteen paused requests. Cached local tokenization gives 5,114 input tokens including the existing 1,024-token allowance, versus the 10,000-token limit. At the retained rate assumptions, one attempt estimates USD **0.0083355** with 1,000 output tokens, or USD **0.0173355** with the full 3,000-output cap. The 10,000/3,000 token-bound estimate remains USD **0.021** per attempt; the existing one-transient-retry policy would allow at most two attempts, USD **0.042** at that token bound. Each unknown-usage attempt would retain the existing USD **0.3135** conservative reservation. These are application estimates, not invoice amounts or guaranteed actual token counts. Rates were not refreshed through a network request during this offline work.

The unchanged shared ledger has **10/40 attempts**, reported-usage estimates USD **0.032496**, unknown-usage reservations USD **0.9405**, and USD **1.027004** available under the USD **2 pre-tax** cap. Attempt 003's processing remains unknown. No reservation was released, spending increased, budget reset or dependency installed.

## Offline verification and remaining gates

Regression coverage exercises valid ambiguous responses under the existing and proposed contracts; all seven prepared source layouts; reversed tentative ambiguous targets without correction; mandatory explicit human resolutions before financial approval; missing/null/identity/flag/role/evidence/confidence failures; rejection of the inconsistent legacy output and extra inventories; unchanged model input; exact installed-SDK serialization through an in-process HTTP mock; hash-bound failed-output rejection; and the later owner pause overriding earlier resume authority. Mock transport uses a fake key and forbids network connections. Offline fixtures and mock responses supply no live AI-quality evidence.

The relevant suite returned **142 passed in 90.73 seconds**. Focused verification of the final prompt/report edits returned **24 passed in 29.59 seconds**, with no skips; results are retained in the local regression XML and verification evidence. The preservation check verifies **428 protected files**, all ten existing ledger entries, unchanged metrics, original raw-response rejection by both normalizers, no M03 approved mapping, no pause-resume decision and no SDK initialization under the current pause. The preceding report is archived in `runs/phase5bc-m03-remediation-D32/prior_report_before_D32` before regeneration. Current report status remains incomplete, with one approved M02 pilot and one rejected M03 response; no financial M03 choice was recorded.

Before execution, the owner must review the exact revised outbound candidate and separately authorize its scope and budget. Future integration would need exact hash binding and the existing limits. M03/M07 human mapping review, remaining actual evaluation, independently reviewed reference labels, mapped deterministic processing and separately authorized narrative/review remain pending. Phase 4 finding-mapping, blind evaluation, D16/D18 business and dataset-release gates remain separate. Work remains local and uncommitted.
