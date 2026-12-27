# Phases 5B/5C usage and current evidence

**Latest preparation, D30 (2026-12-26):** The owner approved the revised M02 pilot's exact ten mapping choices against its draft/source schema. The CLI recorded the approval in runs/phase5bc-m02-pilot-D29/responses/M02-1/review/approved_mapping.json; the ambiguity false positive and original scores remain unchanged. A held remaining packet is ready at runs/phase5bc-remaining-D30. Its AUTHORIZATION_REVIEW.md and outbound_index.json show every scheduled request/hash and cost assumption. **20 new calls** plus the reused approved M02 pilot yield a 21-output revised cohort. M01 is rerun once for protocol consistency, M02 needs repetitions 2/3, M03-M07 one each, and E01-E08 one each plus E04/E06 repetitions 2/3. All eight explanation request bodies are unchanged from the original packet. The original failed results remain separate.

The remaining packet uses the same shared USD 2 pre-tax/40-attempt ledger, at most 34 new attempts including existing bounded retries, and leaves USD 0.9405 reservations untouched. Current available budget is USD 1.0476065. New-call estimates: USD 0.18322275 at local input estimates/1000 output tokens each, USD 0.36322275 at local inputs/full output caps, or USD 0.42 at the 10000/3000-token bounds for all twenty calls before retries. These are planning estimates, not charges; unknown-usage reservations can stop the batch early. No cap increase or reset is permitted. No mapped-dataset narrative call is included.

Command used for local preparation: `.\.venv-ai\Scripts\python.exe scripts/evaluate_ai.py prepare-remaining --parent-packet runs/phase5bc-packet --pilot-packet runs/phase5bc-m02-pilot-D29 --output-dir runs/phase5bc-remaining-D30` (exit 0). The template remains pending/authorize_api=false and api_execution_hold.json requires an actual packet/hold-bound owner resume decision. A configured credential supplies no execution consent. Do not run the held packet before that authorization. The current report includes the reused pilot and its explicit approval only, not newly executed cases. M03/M07 review, actual mapped processing and separately authorized narration remain pending.

The [independent reference guide](AI_REFERENCE_REVIEW_GUIDE.md) lists 72 mapping labels, eight explanation cases and 26 candidate finding crosswalk labels with exact source amounts/counts/statuses/rows/severities. Original accepted arithmetic, newer candidate interpretations and separate Phase 4/business gates are distinguished. Agreement with model/application output is not independent proof. No reference approval was generated. Offline tests returned 121 passed; after final missing-output review-status correction the 40 focused checks passed. No new API calls occurred. Historical D29 execution follows.

**Latest execution, D29 (2026-12-26):** The owner authorized one controlled revised M02 pilot using the unchanged D28 outbound preview. Current official Structured Outputs requirements were checked before execution: root object, all properties required, closed objects, nested nullable unions and size/enum limits passed. The separate packet is runs/phase5bc-m02-pilot-D29, with exact request/schema/wire/packet authorization bindings and the same global ledger/caps. Original packet, rejected M02, all original scores and the D28 preview remain byte-for-byte preserved. Source now supports the reviewed column-keyed format only through a matching explicit packet format/prompt version and one-output/two-attempt policy; original v1 requests are unchanged.

Attempt **006** completed in **4989 ms** and the driver stopped after the one output. The provider accepted the exact schema; raw response passes its JSON Schema and all **10** source columns are present. Column **10 explicitly has canonical_field null**. All **9 business-field mappings match** the prepared independent reference (precision/recall 9/9, no forced incorrect target). There is **one ambiguity false positive**: the model marked column 10 ambiguous=true whereas the reference expects an unambiguous unmapped extra. The actual flag and frozen reference remain unchanged. Raw response and normalized suggestions are separately retained with digest bindings. The new draft is pending owner review; no approval or dataset release was created.

Pilot usage is **2587 input/696 output tokens**, estimated **USD 0.00507225** at pinned uncached rates. The shared ledger now has **6/40 attempts**, USD 0.0118935 in reported-usage estimates plus unchanged **USD 0.9405** unknown-usage reservations, totaling USD 0.9523935 estimated/reserved and leaving **USD 1.0476065** under the original USD 2 pre-tax cap. Prior usage/processing remains unknown; attempt 003's classification was not changed. The first five entries and every original packet/proposal artifact were verified unchanged. No credentials or authorization headers were printed/retained. These costs are estimates, not an invoice.

Pilot command: `.\.venv-ai\Scripts\python.exe scripts/evaluate_ai.py run --packet-dir runs/phase5bc-m02-pilot-D29 --authorization runs/phase5bc-m02-pilot-D29/owner_api_authorization.json --max-new-outputs 1`. Exit 1 denotes a controlled stop with review gates pending. The pilot's Validation_Report.html, phase5_results.json and pilot_results_D29.json report its evidence separately; the original report/scores were not regenerated or relabeled as success. The new draft is responses/M02-1/draft/Draft_Review.html under the pilot directory. Broader batches, M03/M07, mapped processing and explanations remain pending. **117 relevant offline tests passed** before execution. Historical D28 and earlier results follow.

**D28 owner review and local proposal (2026-12-26):** The owner explicitly rejected actual M02-1 because source column 10 lacks its required null suggestion. The existing mapping-review command recorded rejection under responses/M02-1/review with no approved mapping or field choices. All actual response/provider bytes, prepared scores, usage and ledger entries remain unchanged. Its nine returned pairs still match the independently preserved source layout; the whole draft remains invalid and the frozen scorer still records nine misses. The [offline format proposal](AI_MAPPING_FORMAT_PROPOSAL.md) uses required column_N properties and fixed identities; it changes the prompt/schema, has a new hash and is not integrated into the original live adapter. **111 offline checks passed**. Provider acceptance and live reliability remain not evaluated. Calls stay paused; no budget or spending reservation changed. Historical D27 execution details follow.

**Latest execution, D27 (2026-12-26):** The owner resumed the original packet using verified transport fix cd68731. The supported --retry-failed workflow preserved attempt 003's folder at archived_failures/M01-1-2. --max-new-outputs 1 paused after controlled attempt 004: M01 produced valid structured output with retained usage. The subsequent run retained M01, requested M02 and stopped at attempt 005 because its structured mapping omitted the required suggestion for source column 10, although unmapped_columns listed 10. Its provider JSON Schema is valid; its application contract is not. The original request, payloads and independent expectations were not changed or relaxed. No M03/M07 or explanation requests were made.

The report now retains malformed drafts in scoring while also counting their application failures, and distinguishes received/evaluated outputs from usable outputs. Current results: **2/21 received, 1 usable, 1 malformed/application failure; 5/40 shared attempts**. Prepared-reference mapping precision is **9/9 (100%)**, recall **9/18 (50%)**; the frozen scorer counts the entire malformed M02 draft as nine misses. Its nine returned pairs do agree with independent layout evidence, but that diagnostic fact neither changes the score nor permits approval. Ambiguous-case handling, explanations and repeated-output variability remain not evaluated. Reported usage covers only attempts 004/005: **2015 input and 1180 output tokens**, estimated **USD 0.00682125** at pinned uncached rates. The first three entries and **USD 0.9405** reservations remain untouched; total estimates plus reservations are **USD 0.94732125**, leaving **USD 1.05267875** under the USD 2 cap. These are estimates/reservations, not an invoice. Attempt 003's processing remains unknown.

Calls are paused after M02's failure. The actual M02 draft and independent source-layout table have been presented for owner rejection or pending review; no approval may bypass the malformed response. No owner review decision has yet been recorded. M03/M07 review, mapped processing and the separately authorized mapped-dataset narrative remain blocked by missing valid actual drafts/approvals. execution_summary_D27.json, M02_contract_diagnosis_D27.json and mapping_source_layout_evidence_D27.json retain actual evidence. The focused provider/SDK suite returned **32 passed in 26.85 seconds**, and after the failure-report regression fix **32 passed in 26.51 seconds**. All original immutable inputs, prior failure files and ledger entries were verified preserved. Historical results follow.

For a controlled single-output run, add --max-new-outputs 1 to the supported run command. The driver stops if the response contract is invalid or reported usage is absent, retaining the draft/error and ledger. This option changes no packet, model, dependency pin, retry or spending limit. A completed model response is still subject to application checks and explicit human review.

**D26 offline fix (2026-12-26), calls still paused:** Attempt 003 retained no traceback or exception message. Installed-SDK mocks reproduced a compressed-response failure: httpx2 2.18.2's BrotliDecoder.decode passes output_buffer_limit=524288 to inherited Brotli 1.0.9's Decompressor.process, which raises `TypeError: process() takes no keyword arguments`. OpenAIResponseProvider.initialize now supplies default_headers={"Accept-Encoding": "gzip, deflate"}; no model, JSON payload, endpoint or dependency requirement changed. The new regression uses production initialization, the installed SDK and an in-process HTTP mock that selects an advertised response encoding; it failed before the fix and passes afterward. The focused suite returned **29 passed in 26.58 seconds**. An offline initialized-SDK replay matched all 21 authorized JSON hashes. All 160 protected artifact files, three ledger entries and USD 0.9405 reservation are unchanged. There were zero API calls. Historical Content-Encoding and processing for attempt 003 remain unknown; this reproduction cannot prove its historical cause. Evidence is in typeerror_offline_reproduction.json and typeerror_fix_verification.json. Live review/processing remain blocked by absent actual drafts.

**Latest result, D25, 2026-12-26:** The owner confirmed billing and credits and authorized the unchanged original packet's supported --retry-failed workflow. The original M01-1 failure folder moved intact to archived_failures/M01-1-1. New attempt 003 stopped with a TypeError raised inside the SDK call path. No HTTP status, provider error code/type/message or Retry-After was available; the artifact records null for those fields. Whether the request was processed is unknown. There are still **0/21 outputs** and no reported token usage or usage-based cost estimate. Three ledger attempts retain **USD 0.9405** in unknown-usage reservations (original USD 0.627 plus USD 0.3135); **USD 1.0595** remains under the shared USD 2 cap and 37 attempts remain under the attempt cap. Reservations are not confirmed charges. Further API calls are paused after the failed retry. No actual mapping/narrative decisions or mapped processing have occurred. See retry_results_D25.json and the regenerated Phase 5 report. The history below preserves D24's earlier outcome.

D21 authorized local implementation. D22 separately authorized the pinned dependency installation and the exact bounded packet. D23 then directed **“Keep live calls pending; finish local preparation.”** D24 explicitly resumed that original packet on 2026-12-26 against the retained packet and hold hashes. The installed pins, exact payloads, provider/model, endpoint, limits and published prices were unchanged. The process API key was present; only presence was inspected.

D24's live command attempted M01-1 twice (the original request plus its single transient retry); both returned HTTP 429 and the batch stopped with no outputs or reported usage. Those two unchanged historical attempts still reserve **USD 0.627**. Their failure artifacts retain only the safe HTTP status/category, not the provider's error subtype; rate throttling versus billing/quota exhaustion was not established. D25 then authorized the retry described above. Preserve every reservation and the same ledger; spending increases or changed outbound scope require explicit owner approval.

The provider adapter, strict response schemas, persistent spending ledger, evaluation packet, human-review integration and report commands are implemented. Offline tests, including an in-process HTTP mock using the installed SDK, supply no actual-model quality evidence. Phase 5 is not complete while required live and human-review evidence is absent.

## Local preparation and report

The existing packet is `runs/phase5bc-packet`. It contains 15 independently specified candidate cases and 21 planned outputs, including three repetitions each of M02, E04 and E06. Exact outbound JSON is under cases/*/outbound.json. Expected answers stay local. Seven synthetic unfamiliar workbooks are under workbooks/. The eight explanation requests came from actual deterministic runs that first passed the independent fixed comparisons.

Rebuild a fresh packet locally if needed:

```powershell
$packet = "runs/phase5bc-" + (Get-Date -Format "yyyyMMdd-HHmmss")
python scripts/evaluate_ai.py prepare --output-dir $packet
python scripts/evaluate_ai.py stage-workbooks --packet-dir $packet
```

A new packet has a new authorization hash. Do not copy an old authorization onto it or reset its shared budget. The prepared original packet remains unchanged after approval.

Regenerate the current HTML/JSON report without any model call:

```powershell
$packet = "runs/phase5bc-packet"
.\.venv-ai\Scripts\python.exe scripts/evaluate_ai.py report --packet-dir $packet
```

Open Validation_Report.html and phase5_results.json. Zero live outputs produce undefined quality metrics and not-evaluated variability. Case failures, missing outputs and offline transport tests are separate categories. The report lists per-case errors, numerators/denominators, latency, shared attempt count and usage-based estimates or conservative unknown-usage reservations. These costs are not an invoice.

The versioned [AI specification](../evaluation/AI_SPECIFICATION_v1.md) covers clear/unfamiliar, ambiguous, missing, extra, competing, incompatible and malicious-instruction headers; matched/variance/indeterminate findings; signed premium, duplicates and incomplete populations. New expectations require independent review. To record such a review, save reference_review.json with explicit approve/reject, reviewer, timezone-aware approved_at, rationale, evidence_ref and reference_sha256 matching packet_manifest.json's specification_sha256. This does not automatically approve Phase 4's separate finding mappings.

## Resume only after another owner decision

The historical owner_api_authorization.json and api_execution_hold.json are retained. A missing key or a newly configured key cannot remove the hold. D24's explicit owner decision is now recorded in api_execution_resume.json with approve, resume_api true, reviewer, approved_at, rationale, evidence_ref, packet_sha256 and hold_sha256. Both hashes match the retained packet and hold. No approval of actual model suggestions is implied.

Keep the key in OPENAI_API_KEY in the environment inherited by the process. Configure it locally through a secure prompt or Windows environment settings; do not paste it into chat, tracked files or command arguments. A key set in a different shell may not be inherited by the existing session. Review current provider documentation, account access and prices before the eventual live batch.

Only after the hold has a valid explicit resume decision and credentials are configured:

```powershell
$packet = "runs/phase5bc-packet"
.\.venv-ai\Scripts\python.exe scripts/evaluate_ai.py run `
  --packet-dir $packet --authorization "$packet/owner_api_authorization.json"
```

This is the live command. The D24 resume satisfies the historical owner hold gate. A deliberate retry adds --retry-failed to archive the failed folder while retaining its budget. D25 used this workflow and then paused after the new call-path failure described above; do not rerun merely because the earlier resume artifact exists. Successful calls write actual drafts and provider envelopes to responses/CASE-REPETITION, with prompt/model/settings, timings, usage and review templates. There is no automatic mapping or narrative approval. Model text is untrusted. Follow the existing [human workflow](AI_WORKFLOW_GUIDE.md) using actual live draft directories, not demonstration responses. Present one actual mapping choice or explanation at a time and record only the owner's explicit decisions.

D25 used that supported retry path and stopped with the SDK-call TypeError; the current blocker is therefore an undiagnosed call-path failure, not an established repeat HTTP 429. New failures now allowlist provider error code/type, redacted provider message and validated Retry-After. Raw bodies, exception strings and authorization headers are excluded; omitted details cannot be recovered after failure. Offline checks cover credential/account redaction, numeric/date retry values and unchanged conservative budget accounting. Final focused result: **28 passed in 22.30 seconds**. A temporary test fixture was isolated from the live ledger without changing production packet hashes or accepted expectations.

The adapter checks exact outbound hashes and allowlisted fields before client initialization. SDK retries are disabled; one counted transient retry is allowed. The shared 40-attempt/USD 2 ledger is durable before submission. It initially reserves the full documented model context cost (USD 0.3135 per attempt at pinned rates), then settles to an estimate from reported usage. Unknown failures retain the reservation and can stop the batch early. The intended 10000-token input check is a local tokenizer estimate with overhead allowance; actual reported overages stop further use. The reservation protects the budget when that estimate is imperfect. Cached-input savings are not assumed.

Rate limits, timeouts, refusals, malformed/incomplete responses and provider failures retain artifacts and stop the batch clearly. Existing deterministic results are never rewritten by AI processing. A retry after inspection uses --retry-failed; failed folders move to archived_failures and the same budget continues. Completed outputs are retained. A stale budget lock requires inspection; never remove a lock or reset a ledger merely to obtain more attempts.

## Actual end-to-end review path

1. Inspect actual model drafts for M02, M03 and M07 repetition 1. Use the existing mapping-review command against workbooks/M02/Policies.xlsx, workbooks/M03/Claims.xlsx and workbooks/M07/Controls.xlsx. Selected worksheets are “Policies Export”, “Claims Export” and “Controls Export”. Save each reviewed result under responses/CASE-1/review. Resolve Balance A/B only from independent source-layout evidence; model confidence provides no authority.
2. Process only those approved live mappings:

```powershell
$packet = "runs/phase5bc-packet"
.\.venv-ai\Scripts\python.exe scripts/evaluate_ai.py process-reviewed `
  --packet-dir $packet --output-dir "$packet/e2e" `
  --policies-mapping "$packet/responses/M02-1/review/approved_mapping.json" `
  --claims-mapping "$packet/responses/M03-1/review/approved_mapping.json" `
  --controls-mapping "$packet/responses/M07-1/review/approved_mapping.json"
```

3. Inspect the original workbook hashes, mapping source columns, record lineage, four links, five policy terms/four claims, and 45000/55000/30000/85000 verified cents. Corrected amounts/dates/keys/population membership still require existing input-bound correction approvals. AI suggestions supply none. Existing mapped-correction and stale-release regression tests remain in the full suite.
4. Prepare the exact narrative request for that reviewed mapped dataset:

```powershell
.\.venv-ai\Scripts\python.exe scripts/evaluate_ai.py derived-packet `
  --parent-packet $packet --run-dir "$packet/e2e/run" `
  --output-dir "$packet/e2e/narrative_packet"
```

The new payload includes a new dataset version, so this derived packet needs its own explicit outbound authorization; it shares the original budget ID and ledger. The original batch approval does not cover the new hash. After that authorization, use the same run command on the derived packet. Review its actual E2E-1 draft with explanation-review, using the exact mapped run directory and saving the decision under its responses/E2E-1/review folder. Regenerate the parent report to capture that path.

Report approval/rejection/overrides from actual review artifacts. Full free prose still needs human review even if structured claims pass. Independent reference approval and reviewed live end-to-end evidence are required before component completion. Phase 4 finding-mapping approval, private blind evaluation and D16/D18 remain separate pending project gates.

## Verification and installation

The optional pins are in requirements-ai.txt, separate from deterministic requirements.txt. The owner-authorized installation used an ignored `.venv-ai` environment with system-site-packages to reuse existing openpyxl/pytest without modifying the original environment. The pinned SDK/tokenizer import successfully; the tokenizer recognizes the model's o200k_base encoding. No tokenizer asset download or model call is required for the local HTTP-mock check.

```powershell
.\.venv-ai\Scripts\python.exe -m pytest -q `
  --junitxml runs/phase5bc-packet/verification/pytest.xml
```

Driver exits: 0 for successful local preparation/staging/processing, 1 for reports/completed batches with human or reference gates pending, 2 for a stopped or failed batch/comparison, and 3 for setup or authorization errors. A recorded human rejection remains a review decision, not an approved dataset. Local review metadata records assertions rather than authenticated digital signatures.

Prior offline result: **285 passed in 278.53 seconds**, including the installed SDK HTTP-mock test, with no failures or skips; this suite was not rerun for D24's execution/documentation-only work. The current report has two HTTP 429 attempts, no model outputs and USD 0.627 reserved for unknown usage. Whole-response variability uses normalized JSON object keys; ordering/prose changes still count as output variation and do not automatically establish a change in factual meaning. No variability result is reported before repeated live outputs exist.
