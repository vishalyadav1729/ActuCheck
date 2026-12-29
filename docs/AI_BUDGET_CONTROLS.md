# Persistent API budgets and offline review

**Current D44 accounting (2026-12-29):** The owner explicitly amended the **total** allowance to USD 0.56 against the unchanged six-attempt baseline and authorized exactly seven unchanged D43 payloads, one attempt each/no retries. Version-2 controls bind the [versioned amendment](../runs/phase5-shared-budget/amendments/D44/amendment.json), archived version-1 controls/checkpoint and original 21-entry prefix. USD 2 shared/USD 5 outer/40 attempts and USD 0.9405 unknown reservations are unchanged. Old evidence below is historical.

All seven outputs were received in attempts 022–028; new reported-usage estimate USD 0.070179. Current cumulative estimate USD 0.19299825 plus unknown reservations USD 0.9405 equals USD 1.13349825 accounted. Shared remaining USD 0.86650175; outer remaining USD 3.86650175 before unverified fees. Allowance used USD 0.18110475 / remaining USD 0.37889525, counting every attempt 007–028. Maximum pre-attempt reservation remains USD 0.3135. Confirmed charges/taxes/fees are unverified, not zero. The completed execution window is closed with a fresh `authorized_sequence_complete_review_pending` halt; numerical headroom grants no further authorization. See [actual accounting and review limitations](../runs/phase5-live-D44/EXECUTION_REPORT.md).

The guard accepts the explicit bound amendment only; it does not automatically raise controls or reset the baseline. A halt resume must bind the exact active halt and controls; a later halt invalidates that resume. Original holds and resumes are archived, not erased. Any future amendment or live scope still requires explicit owner authorization.

**Current D42 read-only accounting (2026-12-29T03:22:56.131826+00:00):** 21 attempts; usage estimates USD 0.12281925; unknown-usage reservations USD 0.9405; accounted USD 1.06331925. Six-attempt allowance baseline unchanged: USD 0.11092575 used / USD 0.30907425 remaining. The next mandatory USD 0.3135 reservation does not fit (USD 0.00442575 shortfall); API halt remains active. The new D41 dataset narrative is prepared but unsubmitted/unauthorized. Confirmed charges and taxes/fees remain unverified, not zero. No limits, ledger entries or reservations changed. See [the exact current-budget report](../runs/phase5-d41-followup-D42/COST_AND_BUDGET.json). Earlier D35/D34 accounting below is historical, not today's remaining balance.

**Current D35 authorization:** The owner authorizes at most one exact corrected-M03 pilot attempt and resumes only the sixteen unchanged unsubmitted D30/D31 entries. Preserve all packet/wire hashes, historical decisions, six-attempt USD 0.42 baseline, USD 2 shared/USD 5 outer caps, forty attempts and USD 0.9405 unknown reservations. Usage-backed output-validation failures may be retained/scored while unrelated authorized cases continue; financial/auth/billing/unknown-usage/scope failures stop. No later mapped narrative or human approval is authorized. Pre-paid implementation/tests and actual execution evidence are retained under runs/phase5-live-D35; consolidated review pack under runs/phase5-human-review-D35. Earlier status entries below are historical.

The owner resumed offline implementation and explicitly confirmed the **six-attempt D31 baseline** for the USD 0.42 allowance. Count every later project attempt, including retries, other packets and separately authorized narratives. This does not authorize any API call or raise a limit. The final provider invoice being unavailable is not, by itself, a reason to stop local work or estimate-based budget checks.

## Preserved baseline

D31's authorization is retained at `runs/phase5bc-remaining-D30/owner_api_authorization_D31.json`, timestamp `2026-12-27T02:39:55.889886+00:00`. Its preservation baseline contains attempts 001–006. Their entries exactly match the current ledger prefix. The original USD 0.42 was described as a token-bound estimate in AUTHORIZATION_REVIEW.md; the owner's explicit D34 confirmation now fixes its allowance baseline and scope without inventing an earlier cap approval.

| Allowance-counted attempt | Actual retained output | Usage-based estimate, USD |
| --- | --- | ---: |
| 007 | M01 | 0.00482925 |
| 008 | M02 repetition 2 | 0.00527025 |
| 009 | M02 repetition 3 | 0.00506775 |
| 010 | M03, rejected for consistency failure | 0.00543525 |
| Total | Four calls after D31 authorization | **0.0206025** |

All four calls started after that authorization; failures and rejections still count. The allowance has **USD 0.3993975** remaining. Earlier reservations are not moved into or released from the allowance: the three USD 0.3135 unknown-usage reservations predate its approved baseline and remain charged against the shared and outer ceilings.

| Applicable limit | Accounted usage estimates and reservations, USD | Remaining, USD |
| --- | ---: | ---: |
| Shared USD 2 pre-tax cap | 0.972996 | 1.027004 |
| Overall USD 5 ceiling | 0.972996, plus any supplied fees | 4.027004 before unverified fees |
| Incremental USD 0.42 allowance after attempt 006 | 0.0206025 | 0.3993975 |

Ten of forty attempts are used. Shared usage estimates total USD 0.032496; unresolved reservations total USD 0.9405. Confirmed charges and taxes/fees remain unverified, not zero. No purchase, top-up, auto-reload, spending increase, reservation release or API call occurred during this work.

## Enforcement and persistence

`provider_budget.py` supplies controls for the existing shared ledger. The default external SDK path requires that exact registered project ledger; changing packets cannot select a new ledger to escape limits. Offline doubles may use isolated temporary ledgers. The production controls and checkpoint are retained at `runs/phase5-shared-budget/budget_controls.json` and `budget_checkpoint.json`. The controls fix all four limits, the six baseline entries, the ten opening entries, original rate assumptions and the owner's exact baseline confirmation. The prior ledger file and entries remain unchanged.

Before **each attempt**, including a retry, the adapter accounts for all existing estimates and unknown reservations plus the maximum next-attempt reservation against every applicable budget. That reservation remains **USD 0.3135** at the retained full-context rate assumptions. It also checks the forty-attempt limit. Applicable known fees count against the overall ceiling and, conservatively, the incremental allowance; the shared cap is pre-tax. The tightest applicable limit governs.

For an attempt with confirmed pre-tax billing evidence, accounting uses the greater of its estimate/reservation and confirmed amount, avoiding double counting and unsupported releases. Confirmed charges are reported separately with their covered attempt numbers. Missing invoices do not become confirmed zero charges. Optional sanitized `billing_evidence.json` has `confirmed_attempt_charges` entries with `attempt`, integer `nano_usd`, and `evidence_ref`, plus `known_fees` entries with integer `nano_usd` and `evidence_ref`. Amounts must be supported, references should exclude credentials and account identifiers, and known fee entries must exclude any fee already included in a confirmed charge. No invoice fetch or billing import is performed here. Once checkpointed, that billing evidence cannot be removed to restore capacity. Truly unaccountable or contradictory evidence still blocks calls; invoice unavailability alone does not.

The checkpoint is written before the ledger update. Any interrupted pair, missing evidence, truncation, rollback, changed baseline or changed controls blocks execution. An interrupted operation is not repaired automatically. Only the current newly reserved attempt may settle using its valid retained usage; the ten historical opening entries are immutable. Over-bound usage is retained at its usage estimate and latches a stop rather than being discarded.

A budget failure records durable `budget_halt.json`, including the reason, available accounting and unfinished work. A restart does not clear it. The driver prints budget stop details and stops the batch. Resolving a latched financial halt requires explicit owner instruction and inspection; deleting files or silently regenerating a ledger is not a supported recovery. The coding agent must notify the owner in this conversation and obey the mandatory project halt when a real limit/accounting failure occurs. Offline tests use temporary halt files only.

No new project-level API resume exists. Before eventual execution, the owner must authorize the exact packet, satisfy its existing packet/hold checks, and explicitly resume that packet against the immutable budget-controls hash. The adapter requires `project_api_resume.json` in the shared ledger directory, with valid review metadata, `decision: approve`, `resume_api: true`, the exact `controls_sha256` and `packet_sha256`. A template is not an authorization. Current sixteen-request pause and earlier holds remain preserved.

## Revised M03 pilot ready for authorization review

The v3 builder/normalizer is now integrated locally behind the explicit `by_column_v3` packet format. It retains the unchanged strict validator. The old proposal import remains compatible. Existing v1/v2 wire construction is unchanged. No retained v2 response is converted or repaired. Provider acceptance and actual model effectiveness remain untested.

The [new pilot packet](../runs/phase5bc-m03-v3-D34-final/packet_manifest.json) is separate from original M03 and excludes the sixteen unsubmitted requests. Its packet digest is `sha256:e09e98198a727a2430c201332ad5f2203ba47532a0183a651b561660e83df6df`. The [exact outbound JSON](../runs/phase5bc-m03-v3-D34-final/cases/M03/outbound.json) still has the reviewed D32 wire digest `sha256:8564ce3b6c018dd1e807534cc29dc9b72f7d7b9b9456b661404ca18879e2da0b`. Same OpenAI provider, model, endpoint, synthetic header/dictionary input, output cap and dependencies. Independent source-layout answers, row values and evaluation expectations are excluded from that wire.

One pilot output is proposed, with at most two attempts under the existing transient-retry policy and tighter budget checks. At the cached local 5,114-token input estimate including allowance, estimates are USD **0.0083355** with 1,000 output tokens or USD **0.0173355** at the full output cap. The per-attempt 10,000/3,000 token bound remains USD 0.021; none of those planning estimates substitutes for the USD 0.3135 pre-attempt reservation.

Current allowance spending plus one full reservation is USD **0.3341025**, leaving USD **0.0858975** while that reservation remains unresolved. Thus an unknown-usage failure would prevent the retry: USD 0.0206025 + USD 0.3135 + USD 0.3135 = USD **0.6476025**, above USD 0.42. Even successful calls can eventually leave too little headroom for another maximum reservation; a packet may stop before all planned outputs. No increase is implied. If the pilot settles at the planning estimate, allowance remaining would be USD 0.391062; at the full-output estimate, USD 0.382062. These are estimates at retained rates, not confirmed charges or guarantees.

See the [pilot authorization review](../runs/phase5bc-m03-v3-D34-final/AUTHORIZATION_REVIEW.md) and [human review queue](../runs/phase5-budget-D34/HUMAN_REVIEW_QUEUE.md). All approval templates remain pending. The new packet report correctly has zero actual outputs. Required live evaluation, human mapping/reference decisions, mapped processing and separately authorized narration remain incomplete; Phase 4 finding-mapping, blind, D16/D18 business and release gates remain separate.

## Verification

The full offline suite returned 371 passed in 327.07 seconds. Final production changes then passed 94 focused tests in 83.32 seconds; the last narrative/ledger-binding tests passed 26 in 23.03 seconds after isolating a shared test fixture. No final skips or failures remain in those runs; these overlapping suites must not be added together as independent tests. Initial fixture failures and exact commands are documented in [the validation plan](VALIDATION_PLAN.md). Preservation checks verify 444 earlier files, ten unchanged ledger entries and 42 legacy wire hashes. The final held pilot's source/test fingerprint matches the local candidate; D32's exact wire and original failed M03 are unchanged. No live quality or provider acceptance is inferred, and no API call was made. All work remains local/uncommitted.
