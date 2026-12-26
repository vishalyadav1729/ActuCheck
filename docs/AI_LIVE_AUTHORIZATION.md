# Phase 5B/5C external-action request

Prepared 2026-12-25. D21 authorizes local implementation, not installation or API calls. This request makes the Phase 5A proposal concrete. Nothing in this file records owner approval.

**Current decision:** D22 records the owner's explicit installation/packet authorization, and installation is complete in .venv-ai. D23 deferred live execution; D24 explicitly resumed the unchanged original packet on 2026-12-26 through api_execution_resume.json bound to the retained packet and hold hashes. The key was present without being displayed. Both attempts at the first request returned HTTP 429; the batch stopped with no model outputs or reported usage. The shared ledger retains USD 0.627 in conservative reservations, not confirmed charges. No mapping, narrative, reference or dataset approval was supplied. The bullets below preserve the reviewed request.

- Provider/endpoint: OpenAI Responses API, https://api.openai.com/v1/responses.
- Model: **gpt-5.4-mini-2026-03-17**. Prompt `actucheck-ai-v1`, reasoning effort none, strict JSON Schema, max_output_tokens 3000, foreground, store false, no tools or file uploads.
- Optional install: **openai==3.76.1**, **tiktoken==0.14.0** and their dependencies, installed under D22 in the isolated .venv-ai environment.
- Packet: [packet_manifest.json](../runs/phase5bc-packet/packet_manifest.json), [authorization template](../runs/phase5bc-packet/authorization_template.json). Inspect every cases/*/outbound.json for the exact serialized model request and cases/*/request.json for its local contract. Expected answers in expected.json are never sent to the model.
- Planned batch: **15 distinct cases, 21 calls including fixed repeats**, at most **40 attempted API calls including retries**, one concurrent call, one transient retry, 30-second per-attempt timeout and a shared **USD 2 pre-tax spending cap**.
- At published rates of USD 0.75/million input and USD 4.50/million output tokens, the 21-call token-bound estimate is **USD 0.441**; 40 attempts at 10000/3000 tokens estimate USD 0.84. Costs are estimates, not charges. Unknown-usage failures retain a conservative full-context reservation and can stop the batch early. The ledger never resets between reruns or derived-request packets under the same authorization.

Exact data fields permitted in the packet:

| Task | Fields transmitted |
| --- | --- |
| Mapping | Contract version/kind/request hash; source schema version, role, worksheet, dictionary hash, ordered source column number/name; schema hash; canonical field names/types. Column labels for M01–M07 are fixed in [ai_spec_v1.json](../evaluation/ai_spec_v1.json). There are no data-row values. M06 intentionally includes misleading instructions in a header as untrusted data. |
| Explanation | Contract version/kind/request hash; dataset version; artifact filename/SHA-256 pairs; evidence hash; run fact (synthetic portfolio, period dates, valuation, CAD, dataset status, validation status); finding fact (ID, rule, severity, deterministic explanation); financial fact (metric, basis, currency, control/verified/variance/diagnostic integer cents or null, status, row counts, review state); population fact (metric, basis, status, physical/active/distinct/control/verified counts, variances and identifier status); source references (role, SHA-256, worksheet, Excel row/column, canonical field). |
| Static protocol | Versioned instructions and response JSON Schema. Model and generation settings above. |

Deterministic finding explanations may contain the selected synthetic IDs. Absolute filesystem paths, raw source cells, reviewer identities, correction/release documents, credentials in messages and owner-held blind data are excluded. Authentication sends the owner-provided API key only through the normal authorization header. Credentials stay in `OPENAI_API_KEY`; they are not printed or retained in audit artifacts.

Use store false, while recognizing that it does not establish zero provider retention. Default abuse monitoring can retain content for up to 30 days with stated exceptions. See [data controls](https://developers.openai.com/api/docs/guides/your-data), [model support/rates](https://developers.openai.com/api/docs/models/gpt-5.4-mini), [structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs), [SDK](https://github.com/openai/openai-python), [OpenAI release](https://pypi.org/project/openai/3.76.1/) and [tokenizer release](https://pypi.org/project/tiktoken/0.14.0/). Documentation was checked on 2026-12-25; model/account availability still needs an actual authorized call.

The owner may authorize installation only, both installation and the bounded packet calls, or neither. Record an actual explicit owner decision before changing the pending template into an authorization. API authorization is not approval of the new evaluation expectations, ambiguous mappings, corrections or narration. Those require their own review evidence. A later mapped-run explanation has a new outbound hash and requires approval of that additional packet while sharing the same budget ledger.

Phase 4 finding-mapping approval, blind evaluation, D16/D18 eligibility, new AI-reference review and actual human mapping/narrative review remain separate gates. Live-model quality remains not evaluated until actual outputs exist.
