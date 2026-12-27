# Decision log

**Confirmed** records a constraint from the brief or Phase 0 review. **Approved** records an explicit owner decision. **Proposed** records a recommendation for further review. The project owner, Vishal Yadav, recorded the initial approvals on 2026-12-17 in *ActuCheck — Owner Approval and Phase 1A*. Later entries record their decision date and source.

## D01 — Phase 0 scope and implementation gate

**Confirmed.** Use synthetic personal auto data and the three Excel workbook roles. Deliver planning documents in Phase 0. Application implementation, dataset generation and dependency installation start after owner approval. Git commits and GitHub pushes require explicit permission.

**Approved 2026-12-17.** Start Phase 1A with the project foundation, canonical workbook templates, the specified golden fixture and fixture-integrity checks. The owner will review the workbooks before authorizing further implementation. See the [roadmap](ROADMAP.md).

## D02 — Local deterministic Python workflow

**Approved 2026-12-17.** Use the local deterministic Python architecture. Use openpyxl and pytest for Phase 1A, with independently specified reference results.

**Proposed implementation details.** Build the CLI with versioned rules and use pandas selectively where warranted. Write audit evidence and CSV or JSON reports to local run folders and deliver user-facing workbooks and the HTML validation report incrementally. Add Hypothesis if specific test properties justify it.

**Alternatives considered.** A Streamlit-first workflow adds interface work before rule behavior is established. SQLite as primary storage adds schema and lifecycle work before persistent history is needed. The planned components cover local intake, review, reconciliation and reporting. Evaluate additional components against a demonstrated need.

**Further review.** Confirm detailed report and approval requirements. Schedule Streamlit after benchmarking and review any SQLite need later.

## D03 — Claim grain and valuation inventory

**Approved 2026-12-17.** Use one consolidated row per claim per closing valuation, with stable claim IDs for the portfolio. Include relevant open, closed and previously reported claims in the declared closing inventory. Use one policy-term row per reporting period and include historical terms needed for linkage. Use the canonical keys and match the reference case on policy ID and loss date.

**Alternatives considered.** Claim coverage or claimant rows retain more granularity and require additional identifiers and allocation rules. Claim transaction rows support payment movement but need transaction identifiers, posting dates and a reserve balance source. The snapshot gives the smallest data model that supports the proposed valuation controls.

**Further review.** Confirm source-specific reopened claim handling and inventory completeness for later cases.

## D04 — Financial basis and control metrics

**Approved 2026-12-17.** Reconcile monthly earned premium as a period flow, paid indemnity and reported incurred as cumulative measures, and outstanding indemnity case reserves as a closing balance. Reported incurred equals cumulative paid indemnity plus outstanding case reserve. Use gross indemnity, exclude recoveries, reinsurance, loss adjustment expenses and IBNR, and preserve legitimate signed payment reversals and premium adjustments under documented rules. Use independent controls of the same basis as each metric. Monthly loss ratios, calendar-period incurred movement and budget variance analysis are outside the current scope.

**Alternatives considered.** Net-paid controls require compatible recovery amounts and definitions. Transaction-period payments and incurred movement require posting data or separately specified snapshot movement. A broader incurred measure would require expanded components and controls. The proposed basis fits a single claim valuation and uses source-supplied period premium.

## D05 — Reporting periods and coverage boundaries

**Approved 2026-12-17.** Run one synthetic personal auto portfolio, one calendar month and CAD at a time. Reporting and coverage intervals are start-inclusive and end-exclusive. Use the last calendar day of the reporting month as the claims valuation date, through close of that day. Retain earlier losses in the declared closing inventory. Attribute premium and exposure to the source's reporting period.

**Alternatives considered.** Inclusive end dates are possible with an explicit conversion rule. Accident-period, report-period and transaction-period views need their own definitions, populations and controls. The proposed boundary gives adjacent periods a single shared cutoff with unambiguous date membership.

**Further review.** Define detailed late, backdated and cancellation cases before implementing their treatment.

## D06 — Duplicate definitions and disposition

**Approved 2026-12-17.** Require human approval for duplicate disposition. Distinguish full-row repeats from conflicting records on the same declared key. Preserve the source rows and hold dependent metrics indeterminate while disposition is unresolved. The canonical policy key allows a policy ID to recur across distinct terms.

**Alternatives considered.** Automatically dropping full-row repeats saves review time but can hide an incorrect key or an erroneous merge. Keeping all keyed duplicates can inflate totals. The proposed workflow retains the evidence and lets an owner confirm which records are in scope.

**Further review.** Confirm permitted dispositions and their evidence before implementing application of approved changes.

## D07 — Signed amounts and review

**Approved 2026-12-17.** Preserve legitimate signed premium adjustments and payment reversals under documented rules. Distinguish negative payment transactions from negative cumulative paid balances and reserve releases from negative ending reserve balances. Flag unusual balances for investigation and require human approval for consequential changes.

**Alternatives considered.** Rejecting every negative would discard legitimate reversals and adjustments. Accepting every negative without a finding would conceal unusual balances. The proposed workflow preserves arithmetic while making doubtful signs visible.

**Further review.** Establish field-specific eligibility and review rules for signed values and exposure adjustments before implementation.

## D08 — Currency, precision and tolerance

**Approved 2026-12-17.** Use CAD and compare exact integer cents with zero tolerance. Use comparable controls whose period, population, currency, basis and applicable valuation agree. An exclusion that changes the population requires equivalent independent control scope before verification. Phase 1A retains the owner-supplied exposure values at six decimal places in vehicle-years.

**Alternatives considered.** A documented tolerance could accommodate different approved rounding approaches. Currency conversion adds rates, valuation conventions and new controls. The exact comparison is interpretable if all inputs follow a shared basis and precision.

## D09 — Correction approval and independent validation

**Approved 2026-12-17.** Require human approval for consequential corrections and final dataset release. Require mutation testing of selected critical logic, detection of every known critical blocking error in the acceptance suite, and initial overall precision and recall each of at least 95%. The owner retains the blind evaluation dataset outside the coding agent's accessible workspace.

**Proposed implementation details.** Key corrections to the source version and original value, retain before and after values and rerun applicable rules. Preserve unresolved evidence and require source evidence for missing amounts or identifiers. Prohibit changes made solely to force reconciliation. Use repeatable checks and the three-workflow productivity benchmark as release evidence.

**Alternatives considered.** Editing input workbooks loses transformation provenance. Using application output to create golden expectations can reproduce its faults in the tests. Explicit corrections and independent references preserve the evidence needed for review.

**Further review.** Confirm the approver workflow, evidence retention, specific critical mutations and evaluation case mix in the [validation plan](VALIDATION_PLAN.md). Change approved expectations only with documented independent justification and explicit owner approval.

## D10 — Population completeness

**Approved 2026-12-17.** Require independent expected policy-term and claim counts in the control workbook. Count historical linkage-only policy terms and every claim in the declared closing inventory. Compare independently expected identifiers in suitable synthetic acceptance cases. Keep affected financial reconciliation indeterminate when population completeness or eligibility is unresolved.

**Alternatives considered.** Financial totals alone miss zero-dollar omissions and offsetting errors. Counts catch some population problems and can still agree when an expected record is replaced by another. Use row-level rules, linkage checks and expected identifier sets to test those cases.

**Further review.** Confirm the source-specific evidence for counts and acceptance identifier sets in later cases.

## D11 — Required AI capabilities

**Approved 2026-12-17.** AI-assisted schema mapping and exception reporting remain required for final release. External AI API access remains deferred until separately authorized.

**Confirmed.** The final portfolio release requires AI-assisted interpretation of unfamiliar schemas and mapping suggestions, plus plain-language exception explanations and audit summaries. Financial calculations, transformations, reconciliation and approved rules remain deterministic. Ambiguous or consequential suggestions require human review. Keep arbitrary generated code out of workbook processing. External API integration requires explicit authorization.

**Proposed.** Pass structured schema observations to the mapping feature and verified findings and results to the reporting feature. Use the existing approval and reporting workflow. Test actual AI feature outputs against independently expected mappings, ambiguity labels and narrative facts.

**Review.** Confirm the integration approach before Phase 5 and authorize external API use separately if selected.

## D12 — Separate public-data demonstration

**Approved 2026-12-17.** Keep core development and independent verification synthetic. Permit a separate later demonstration with appropriately licensed, anonymized public insurance datasets after checking field coverage and measurement definitions. Apply only supported rules and document unavailable and unsupported checks. Phase 1A excludes public dataset downloads, redistribution and integration.

## D13 — Phase 1A acceptance and Phase 1B authorization

**Approved 2026-12-20 by the project owner, Vishal Yadav.** In *ActuCheck — Phase 1B: Controlled Development Cases*, the owner accepted the committed golden workbooks, fixed reference values, hashes and fixture-integrity tests for their stated scope. Preserve those golden files and create separate copies for the six specified development cases and one offsetting-error illustration. Keep controls unchanged. Record the exact changes and independently specified outcomes in the [development manifest and guide](../tests/fixtures/development/README.md).

The cases demonstrate missing premium, an exact claim duplicate, a missing policy link, a computable payment variance, an omitted claim and an excluded coverage-end date. The offsetting illustration records an aggregate-control limitation whose identification would require independent record-level evidence. Stop after Phase 1B for owner review.

## D14 — Phase 1C fixture preparation

**Approved 2026-12-21 by the project owner, Vishal Yadav.** Prepare a modest synthetic development portfolio and five small acceptance candidates covering an inclusive coverage start, the day before an exclusive coverage end, a valid signed premium adjustment, an omitted zero-dollar claim and a substituted claim ID. Preserve all Phase 1A and 1B fixtures and expected results. Write a versioned reference with identifiers, links, findings, severity, counts, arithmetic and reconciliation outcomes before generating acceptance workbooks.

**Pending independent owner review.** The new [reference and Excel review guide](../tests/fixtures/phase1c/REVIEW_GUIDE.md) are candidate expectations. Their numerical values, labels, signed-adjustment interpretation and release remain subject to the owner's independent review. The owner retains the blind dataset outside the coding workspace. Phase 1C ends with the fixtures, reference, guide and fixture-integrity tests. Keep changes local and uncommitted.

## D15 — Phase 1C reference acceptance and Phase 2 authorization

**Approved 2026-12-21 by the project owner, Vishal Yadav.** The owner independently reviewed and accepted all five Phase 1C candidates as reference cases and authorized local workbook intake, validation, coverage linkage and exception reporting. This entry records the acceptance while preserving the versioned fixture files and their original preparation metadata.

Implement the canonical schemas, literal-cell validation, exact-cent parsing, source hashing, traceable findings and a local command with application tests through its normal entry point. Phase 3 covers approved corrections, count and financial comparisons and reconciliation outcomes. Keep this work local and uncommitted. External AI API access remains deferred.

## D16 — Remaining balance and population decisions

**Pending owner decision for Phase 3.** Determine financial eligibility from source evidence for negative cumulative paid balances, negative ending reserves and negative exposure adjustments. Phase 2 preserves these values and issues review findings under the [rule catalog](DATA_DICTIONARY.md#phase-2-rule-catalog). The accepted C03 signed premium adjustment retains its sign and its review finding.

Duplicate disposition and resolution of overlapping or invalid candidate terms require source-supported human decisions. The CLI retains the affected physical rows and candidate evidence. These unresolved cases remain visible in the exception report.

## D17 — Phase 2 acceptance and Phase 3 authorization

**Approved 2026-12-24 by the project owner, Vishal Yadav.** Phase 2 is accepted for its reviewed scope. Implement approved corrections, independent population checks, financial reconciliation and the four additional workbooks through the existing CLI. Preserve accepted fixtures, expected results and existing validation-only behavior. Production processing uses submitted inputs and optional inventories.

Require input-bound correction approvals, source evidence, explicit duplicate dispositions, comparable controls for population exclusions and explicit approval of the exact derived dataset version before release. Keep processing completion separate from dataset approval. Changes remain local and uncommitted.

## D18 — Proposed unresolved-review dependencies

**Proposed for owner review, 2026-12-24.** Hold negative cumulative paid balances as unresolved reviews for paid and incurred. Hold negative ending reserves for reserve and incurred. Hold negative exposure adjustments for earned premium. Keep the affected reconciliation status indeterminate, retain diagnostic subtotals and preserve independent population results when keys and scope are established. An independent reserve amount can be verified when only paid is missing or held, provided shared population and eligibility checks pass.

This conservative hold is implementation handling pending the owner's eligibility decision. It records no approval to include, exclude or change an unusual balance. Final dataset approval cannot override an unresolved hold.

## D19 — Phase 4 authorization and evaluation reference status

**Approved 2026-12-24 by the project owner, Vishal Yadav.** Begin comprehensive software verification and a reproducible HTML validation report. Establish a versioned evaluation specification before execution, run the real CLI, report finding-level detection metrics and exact comparisons, exercise eight specified mutations, and prepare an owner-run blind evaluator after freezing the candidate version.

**Pending independent review.** New mappings from accepted case narratives to stable rule IDs, physical source records and downstream findings are candidate evaluation expectations. Preserve accepted numerical values and explain mapping decisions in the evaluation specification. D16/D18 business eligibility decisions remain pending. Blind evaluation remains not evaluated until independently held data has actually been tested.

## D20 — Phase 5A local AI foundation

**Approved 2026-12-25 by the project owner, Vishal Yadav.** Implement versioned local mapping and explanation interfaces, explicit human-reviewed schema mappings, evidence-bound draft explanations, local audit artifacts and offline workflow tests with explicit test doubles. Keep existing deterministic commands working and preserve accepted fixture/reference values. Keep changes local and uncommitted.

**Pending separate authorization.** Installing provider-specific dependencies, integrating credentials and making external model calls are outside this authorization. Review the integration proposal before any such work. Offline test-double results provide no actual AI-quality evidence. Phase 4 finding-mapping approval, blind evaluation and D16/D18 eligibility decisions remain pending. The owner's positive review of Phase 4 work does not supply the missing mapping or blind evidence.

## D21 — Phases 5B/5C implementation and evaluation preparation

**Approved 2026-12-25 by the project owner, Vishal Yadav.** Implement the proposed provider adapter, failure/spending controls, human-review integration and versioned actual-output evaluation preparation. Preserve deterministic results and source lineage. Use actual model outputs only after separately recorded external-action authorization. Keep work local and uncommitted.

**Pending external-action authorization.** Present the exact synthetic packet, provider/model, optional dependency pins, cost estimate and shared spending cap before installation or any model API request. Neither this entry nor a generated authorization template supplies that consent. New evaluation expectations are candidates pending independent review. Phase 4 finding-mapping approval, blind evaluation, D16/D18 eligibility and live AI quality remain pending.

## D22 — Bounded provider installation and packet calls

**Approved 2026-12-25 by the project owner, Vishal Yadav.** In response to the explicit packet authorization question, the owner selected: “Authorize installation and the bounded packet API calls.” Install openai==3.76.1 and tiktoken==0.14.0 with their dependencies in an isolated local environment. Call OpenAI's gpt-5.4-mini-2026-03-17 only for the prepared 15-case/21-call packet, with at most 40 attempts including retries and a shared USD 2 pre-tax cap. Exact field/payload previews are retained in runs/phase5bc-packet and the external-action request.

This authorizes neither changed outbound packets nor owner mapping/narrative approvals. Independent AI-reference review, the actual end-to-end human decisions, Phase 4 finding-mapping approval, blind evaluation and D16/D18 eligibility remain pending. No API key is supplied or stored in this decision entry.

## D23 — Owner defers live calls

**Owner instruction recorded 2026-12-25.** After being told that OPENAI_API_KEY was absent, the owner selected: “Keep live calls pending; finish local preparation.” Complete the authorized isolated dependency installation and local verification, but do not execute live calls in this turn. Retain D22 as historical authorization and place an explicit execution hold on its packet. Resume only after another explicit owner decision bound to that hold and packet. Installing or discovering a key alone does not resume calls. Actual-model evaluation and human end-to-end review remain not evaluated.

## D24 — Resume the original D22 packet

**Approved 2026-12-26 by the project owner, Vishal Yadav.** The owner explicitly authorized resuming the original D22 packet held under D23, using the original OpenAI provider, gpt-5.4-mini-2026-03-17 model and exact synthetic payloads within the same shared USD 2 pre-tax and 40-attempt limits. Check credential presence without displaying it, execute the live evaluation, report actual results, usage and estimated cost, then review actual mappings and explanations with the owner one item at a time. Explain any authorized configuration change before making calls.

The retained packet digest is `sha256:177a46bcfdc53d7fac290e5ea07681bf2a28d7928ee7fc8b28ac11d31fd50b4d`; the retained D23 hold digest is `sha256:aafb22375082a47e9cb8642cd58a04b9fd9402b1aa7b6809370db627811cf200`. The local `runs/phase5bc-packet/api_execution_resume.json` records this explicit decision against both digests. Preserve the hold and original authorization. Preflight verified all 21 exact wire payloads, original dependency pins, endpoint, model/settings and unchanged published rates; the process key is present. A required tokenizer vocabulary cache download encountered sandbox WinError 10013 and succeeded on the approved network retry before any model attempt.

This resumes only the original packet and shared ledger. It supplies no mapping, explanation, independent-reference, correction or dataset approval, and authorizes no derived outbound packet. Independent AI-reference review, human end-to-end decisions, Phase 4 finding-mapping approval, blind evaluation and D16/D18 remain separate pending gates. No commit or push is authorized.

## D25 — Retry after owner confirms billing availability

**Approved 2026-12-26 by the project owner, Vishal Yadav.** After a local-only diagnostic pause, the owner confirmed API billing and credits for the organization owning the ActuCheck key and explicitly resumed the original Phase 5 packet. Use the supported --retry-failed workflow, preserving its exact hashes, archived failed attempts and shared ledger, including the USD 0.627 conservative reservation. Retain OpenAI gpt-5.4-mini-2026-03-17, original synthetic payloads, shared USD 2 pre-tax application cap and 40-attempt cap. Stop on a failed bounded request and report available sanitized error code/type/message/Retry-After details. Never print or retain credentials or authorization headers. No increase in spending or outbound scope is authorized.

Report actual outputs, attempts, reported token usage, estimates and remaining budget; score against prepared candidate references. Review actual M02, M03 and M07 mappings individually with source-layout evidence and record only explicit owner decisions. Process only approved mappings and verify counts, links and independent financial totals. A derived outbound narrative packet requires separate owner authorization before its API call, followed by actual explanation review and a final evidence-based report. Keep changes local and uncommitted; all existing reference, business, blind and release gates remain in force. The original packet digest remains `sha256:177a46bcfdc53d7fac290e5ea07681bf2a28d7928ee7fc8b28ac11d31fd50b4d` and D23 hold digest remains `sha256:aafb22375082a47e9cb8642cd58a04b9fd9402b1aa7b6809370db627811cf200`.

**Execution outcome:** --retry-failed preserved the original failure folder in archived_failures/M01-1-1. Attempt 003 ended with TypeError inside the SDK call path and no retained HTTP status, provider body or Retry-After. Request processing and token usage are unknown; no output was produced. The shared ledger retains three attempts with USD 0.9405 conservatively reserved, including the original USD 0.627; USD 1.0595 remains under the cap. Further API calls stopped as instructed. Mapping review, mapped processing, additional outbound authorization and explanation review remain blocked by absent actual drafts. No approvals were manufactured.

## D26 — Offline diagnosis and bounded transport fix

**Approved 2026-12-26 by the project owner, Vishal Yadav.** Inspect attempt 003 and the installed SDK locally, establish a reproducible cause before changing code, apply the smallest justified fix, and add an installed-SDK regression through an in-process HTTP mock that fails before the fix. Verify the actual serialized requests still match the authorized packet. Preserve every attempt, packet hash and ledger entry, including USD 0.9405 in reservations. Attempt 003's processing remains unknown. Keep API calls paused and changes local/uncommitted; do not release reservations, reset the ledger, increase spending or print/retain credentials or authorization headers.

**Offline result:** No traceback or exception message was retained for attempt 003. The installed SDK accepts every authorized request keyword. Offline HTTP mocks reproduce `TypeError: process() takes no keyword arguments` in httpx2._decoders.BrotliDecoder.decode when it passes output_buffer_limit to inherited Brotli 1.0.9's Decompressor.process. Restricting the SDK's Accept-Encoding header to gzip, deflate avoids this incompatibility. No model, JSON payload, endpoint or dependency requirement changed. This establishes the local compressed-response defect, not proof of attempt 003's missing historical Content-Encoding. All 21 serialized payloads match the original hashes; 160 protected artifact files and all three ledger entries remain unchanged. The regression failed before the fix; the relevant suite then returned 29 passed. No API call or resumption is authorized by this offline work.

## D27 — Resume using verified transport fix cd68731

**Approved 2026-12-26 by the project owner, Vishal Yadav.** Resume the original synthetic Phase 5 packet using the transport fix in commit cd68731b7db0df27b81b395d4769e6b7b6b5fb63, retaining the original provider/model/payload scope, shared USD 2 pre-tax cap and 40-attempt limit. Preserve all previous attempts and the USD 0.9405 reservation; attempt 003's processing remains unknown. First perform a controlled retry using the supported archive/retry workflow and verify a usable structured response with retained usage before continuing the remaining batch. Stop further calls on failure, retain sanitized diagnostics and diagnose locally before proposing another retry. Increased spending or changed outbound scope requires explicit owner approval.

Evaluate actual outputs against the prepared candidate references, then review actual M02/M03/M07 mappings individually with source-layout evidence, recording only explicit owner decisions. After the necessary approvals, verify the full deterministic workflow's provenance, coverage links, populations and exact financial totals. Present the derived narrative packet's outbound scope and shared-budget impact for separate authorization before its API call, then review actual prose and regenerate the Phase 5 report. Keep all work local/uncommitted and preserve Phase 4, independent-reference, blind, D16/D18 and release gates. This decision supplies no mapping, narrative or dataset approval.

Preflight retains packet `sha256:177a46bcfdc53d7fac290e5ea07681bf2a28d7928ee7fc8b28ac11d31fd50b4d` and hold `sha256:aafb22375082a47e9cb8642cd58a04b9fd9402b1aa7b6809370db627811cf200`. The driver adds --max-new-outputs for a controlled pause and stops on invalid structured output or absent reported usage. These local execution checks do not alter payloads, dependencies, retry/spending bounds or the verified transport fix.

**Execution result:** Controlled attempt 004 produced usable M01 with retained usage; the subsequent run stopped on attempt 005's incomplete M02 response. M02 omitted the required suggestion for extra source column 10 while listing it in unmapped_columns. JSON Schema validity does not satisfy the application inventory contract. Its actual output remains unmodified. Two outputs were received (one usable); five attempts are recorded. Reported usage is 2015 input/1180 output tokens, estimated USD 0.00682125. The original three entries/USD 0.9405 reservations remain intact; USD 1.05267875 remains under the shared cap. Calls are paused. M02 review was presented without recording a decision; M03/M07 and explanation requests were not executed. No mapping approvals, deterministic mapped processing or derived narrative authorization were manufactured.

## D28 — Reject incomplete M02 and review an offline format proposal

**Owner rejection and local-work authorization recorded 2026-12-26, Vishal Yadav.** The owner explicitly rejects actual M02-1 because source column 10 lacks its required explicit null suggestion. Record only this rejection and preserve original response, scores, usage and ledger. Diagnose and test locally a response format that accounts for every source column, keeping the strict validation rule and the distinction between individually correct suggestions and an unusable whole response. Show the proposed request/schema and offline regression evidence before any API call. This instruction authorizes no external execution or changed outbound packet.

The existing mapping-review command recorded rejection against actual draft `sha256:8237be6adca20035ef6834a9ffa93a6f2e4ff0cbd4c2159c5c8c6235528f61d6` with the owner's stated reason and no field choices; it produced no approved mapping. The separate [format proposal](AI_MAPPING_FORMAT_PROPOSAL.md) uses required column_N properties, fixed source identities and explicit nullable canonical_field values, followed by the unchanged strict validator. Its new prompt/schema wire hash requires new explicit outbound authorization and is not integrated into the original live adapter. The original v1 packet remains byte-for-byte unchanged. Offline tests returned 111 passed; provider acceptance/live reliability remain not evaluated. All scores, usage and five ledger entries remain unchanged, including USD 0.9405 in unknown-usage reservations and attempt 003's unknown processing outcome. API calls remain paused and all prior gates remain pending.

## D29 — One controlled revised M02 pilot

**Approved 2026-12-26 by the project owner, Vishal Yadav.** The owner explicitly authorizes one controlled M02 pilot using the exact D28 outbound candidate, after checking current provider Structured Outputs requirements and integrating its normalization path with the unchanged strict validator. Retain OpenAI gpt-5.4-mini-2026-03-17 and the original endpoint, shared ledger, USD 2 pre-tax total cap and 40-attempt limit. Existing bounded retry policy allows at most one transient retry for this pilot. Stop after it; preserve failures and diagnose locally before proposing another call. Preserve all previous attempts, USD 0.9405 reservations, original M02 rejection/scores and attempt 003's unknown processing outcome. Present actual pilot results and draft for owner review; supply no mapping approval.

The exact revised wire hash remains `sha256:884e9d92d22275d06b54f47658751e927acb4eb6cd254274f9af1ded2b23c928`; request hash is `sha256:1835da4e2b4d373aea4cf52102119f9f42ca5cd9f81cf5eb7960314f41f04cc9`. The separate single-entry pilot packet is `sha256:a6c63593442384bf64575b6a581290067aadbb4470eaa2834795b4306a3c39ed`, retained in runs/phase5bc-m02-pilot-D29 with a new explicit hash-bound owner authorization and parent reference. It shares the original ledger; its one-output/two-attempt bound is durable across process restarts. Neither the original packet nor D28 preview was edited. Current provider documentation checks passed for the exact schema; 117 relevant offline tests passed before execution. No model, outbound candidate, endpoint, price, dependency pin, global retry policy, financial rule or reference changed. Independent reference approval, other actual mappings, explanations and earlier Phase 4/business/release gates remain separate.

**Execution result:** Exactly one new attempt (006) completed and the driver stopped. Schema accepted; all ten columns present; column 10 explicitly null; nine business-field mappings match the prepared independent reference. The actual extra-column ambiguous=true flag differs from expected false and counts as one ambiguity false positive. Preserve that flag and the original reference. Pilot usage is 2587 input/696 output tokens, estimated USD 0.00507225; six shared attempts now leave USD 1.0476065 after USD 0.0118935 usage estimates plus unchanged USD 0.9405 reservations. All first-five ledger entries, original packet/report/rejection/scores and D28 preview remain unchanged. Attempt 003's processing remains unknown. The new draft was presented for review without supplying a human decision. No broader batch, deterministic mapped run or narrative call was executed. Phase 5 remains incomplete.

## D30 — Approve revised M02; prepare remaining packet for authorization

**M02 mapping approved and local preparation authorized 2026-12-26 by Vishal Yadav.** The owner explicitly approves the revised pilot's ten displayed choices: nine stated canonical fields and null for extra column 10. The approval binds exact draft `sha256:cf4854ce096e92cf8cbe4747165ee57973bd247b73b26f77edb54e85bee25ffe` and source schema `sha256:c84bff9bd871acdfb7dfce8f14eea5682b2bc92b3539c4dbc067bfb3c7e3907e`. The existing CLI recorded approved_mapping.json (approval digest `sha256:c74d1091b6bb0f5da7f57f9259587e2304f8acb2505a9aaf29576ef380f52640`). Preserve the actual ambiguous=true extra-column flag and its one false positive; mapping approval does not revise model scores or approve source values/release.

**Changed outbound execution pending explicit authorization.** Prepare and show the remaining revised packet, exact scope, planned calls and cost. Do not make changed requests before that decision. The proposal is **20 new calls**: M01 once under v2 for a uniform mapping cohort; M02 repetitions 2/3; M03-M07 once; E01-E08 once plus E04/E06 repetitions 2/3. Reuse the approved actual revised M02 pilot as repetition 1 by immutable packet/request/wire/draft references. Preserve the old v1 M01 and rejected original M02 as historical results, not revised-cohort replacements. Explanation wires remain exactly unchanged; later mapped-dataset narration is excluded and will require separate authorization.

The held packet in runs/phase5bc-remaining-D30 has digest `sha256:4a29ca09f679b625f7b8031a6b10bede6678815efec6f23432c12a426ba30b19`; hold digest is `sha256:1daf29fa283e0ded87e6a99c001ddd8f5d15526fa5442166b6f542525b4bd751`. It shares the existing USD 2 pre-tax/40-attempt ledger: six attempts used, USD 0.9405 reservations preserved, USD 1.0476065 available. At most 34 new attempts including bounded retries remain. Local-input/1000-output-token planning estimate is USD 0.18322275; local-input/full-output estimate USD 0.36322275; twenty-call token-bound estimate USD 0.42 before retries. Unknown usage retains the existing full-context reservation and may stop execution early. No spending increase or ledger reset is authorized.

The owner requests actual M03/M07 review one workbook at a time, approved mapped processing with provenance/links/counts/exact totals, separately authorized mapped-dataset narrative plus human review, and independent examination of candidate references without treating model agreement as proof. The [reference review guide](AI_REFERENCE_REVIEW_GUIDE.md) enumerates the unchanged pending labels and independent derivations. No M03/M07, reference, narrative or release decision is supplied by D30. Prior Phase 4, blind and D16/D18 gates remain separate. No new API call has been made during preparation; all changes remain local/uncommitted.

## D31 — Execute the exact remaining 20-call packet

**Approved by Vishal Yadav; recorded 2026-12-27T02:39:55Z (2026-12-26 in America/St_Johns).** The owner explicitly authorizes the exact packet documented in runs/phase5bc-remaining-D30/AUTHORIZATION_REVIEW.md. Retain the shared USD 2 pre-tax total cap, 40-attempt limit, previous usage and USD 0.9405 unknown-usage reservation. Do not reset the ledger or increase spending. Execute only the authorized evaluation, retaining actual outputs/usage/costs/failures and stopping if the next conservative reservation cannot be covered. Keep the approved M02 pilot and earlier failed results separate. This decision excludes the later mapped-dataset narrative and supplies no reference, new mapping, explanation or dataset-release approval.

Preflight verified exact packet `sha256:4a29ca09f679b625f7b8031a6b10bede6678815efec6f23432c12a426ba30b19`, retained hold `sha256:1daf29fa283e0ded87e6a99c001ddd8f5d15526fa5442166b6f542525b4bd751`, all 20 request/wire hashes, the unchanged provider/model/pins/limits, approved reused pilot bindings, six original ledger entries and USD 1.0476065 available budget. Only credential presence was inspected. owner_api_authorization_D31.json and api_execution_resume.json record the explicit authorization/resume; owner_outbound_binding_D31.json binds all outbound hashes. Preserve the original hold, templates, old reports/scores and unknown processing for attempt 003. After execution, report actual results and conduct remaining human reviews without inferring decisions from this API consent.

**Stopped execution result:** Attempts 007-009 produced usable M01/M02-2/M02-3. Attempt 010 returned a complete schema-valid M03 response but contradicted its own ambiguity flags: Balance A/B are ambiguous while both unmapped inventories are empty. The strict normalizer correctly rejected it and the authorized packet's stop-on-failure workflow halted; 16 scheduled requests were not submitted. No raw response, inventory, validator, expected label or mapping choice was repaired. An offline-confirmed reporting gap omitted this pre-draft failure from mapping recall; the reporter now applies the existing whole-malformed-response rule and retains it as an execution error, without creating a usable draft. Regression red check failed as expected; 63 relevant checks then passed. No further API call followed.

Four new attempts used 10430 input/2840 output tokens, estimated USD 0.0206025. Shared totals are 10/40 attempts, USD 0.032496 usage estimates plus unchanged USD 0.9405 reservations, leaving USD 1.027004. Revised cohort: five actual outputs received including the reused pilot, four usable, one failed; precision 36/36, recall 36/45 against still-candidate labels. All M02 repetitions returned identical field/ambiguity choices with different wording/confidence; their three extra-column ambiguity false positives remain. No explanations were called. Original six ledger entries, old failed results, approved pilot and original scores remain unchanged. M03's unusable raw response/source-layout evidence was presented for owner review without approval; M07 was not called. Phase 5, other human/reference reviews and earlier gates remain pending.

## D32 ? Reject inconsistent M03; offline remediation only

**Owner rejection and offline-work authorization recorded 2026-12-27 UTC, Vishal Yadav.** Reject actual M03 for violating the existing consistency contract. This approves neither tentative financial mapping. Preserve the response, failed score, reported usage, ledger and all prior evidence; keep sixteen remaining requests paused. Inspect prompt/schema/strict validation, prove genuine uncertainty is representable, and prepare the smallest tested future correction without repairing the retained response or weakening financial safeguards. Keep independent layout answers out of model input and present exact revised outbound scope and cost before further calls. Retain shared USD 2 pre-tax/40-attempt limits and USD 0.9405 unknown reservation; no spending increase/reset or external execution is authorized.

**Recorded rejection:** responses/M03-1/failure_review.json under runs/phase5bc-remaining-D30 binds an empty-choice reject decision to packet sha256:4a29ca09f679b625f7b8031a6b10bede6678815efec6f23432c12a426ba30b19, original request/wire and raw response sha256:df34fcf1a316234392d0e2016c5631913494f9c08808c73e1a2680f4a75fca52. The earlier hold/resume/authorization remains preserved; a new additive api_execution_pause.json blocks initialization under stale D31 authority. No pause-resume decision or M03 approved mapping was created. The regenerated report records one M02 approval and one M03 rejection, with all scores unchanged and Phase 5 incomplete.

**Offline proposal, pending owner review and new outbound authorization:** The v2 contract already accepts null/ambiguous balance suggestions with both unresolved inventories. Actual M03 flags both columns ambiguous but supplies empty inventories. The v3 candidate removes those two redundant model-generated arrays; Python derives them for complete future v3 output before the unchanged strict validator. It chooses no field, rejects old v2 and is not integrated live. See AI_M03_CONSISTENCY_PROPOSAL.md and runs/phase5bc-m03-remediation-D32/outbound_proposed.json. Exact proposed wire sha256:8564ce3b6c018dd1e807534cc29dc9b72f7d7b9b9456b661404ca18879e2da0b; model/endpoint/header-dictionary input/settings/dependencies unchanged. Local estimate 5,114 input tokens including allowance: USD 0.0083355 at 1,000 output tokens, USD 0.0173355 at the full output cap; existing token-bound USD 0.021 per attempt and conservative unknown reservation USD 0.3135 per attempt remain unchanged. No provider acceptance/live effectiveness is inferred from mocks.

**Verification:** Relevant suite 142 passed in 90.73 seconds; final prompt/report focused tests 24 passed in 29.59 seconds, no skips. Tests cover valid uncertainty, inconsistent inventories, incomplete/invalid suggestions, role restrictions, explicit financial approval, unchanged input, installed SDK in-process HTTP mock, exact rejection binding and later pause authority. 428 protected files and all ten ledger entries remain unchanged. Shared usage estimate USD 0.032496 plus reserved USD 0.9405 leaves USD 1.027004. Attempt 003 processing remains unknown. No API calls, financial mapping approval, reference approval, narrative authorization, dependency change, commit or push occurred. Existing Phase 4, blind, D16/D18 and release gates remain separate and pending.

## D33 ? Absolute USD 5 outer ceiling and mandatory project halt

**Owner instruction approved and recorded 2026-12-27.** Absolute overall project API ceiling USD 5; preserve the tighter USD 2 shared cap, owner-stated USD 0.42 additional allowance and 40-attempt limit. This supplies no spending increase or outbound authorization. Before every attempt, retry or narrative, check cumulative project usage estimates, all unresolved reservations, maximum next-attempt reservation and known taxes/fees against every applicable limit. Halt all project work immediately on potential excess, established excess or unreliable accounting; notify the owner and await explicit instructions. Preserve spending and baseline across sessions; never reset the ledger, release unsupported reservations, purchase credits, enable auto-reload or raise limits automatically. Report confirmed charges separately from estimates and reservations, without double counting.

**Current accounting and halt:** The retained ledger remains at ten attempts, USD 0.032496 usage estimates and USD 0.9405 unresolved reservations (USD 0.972996 estimated/reserved). Confirmed charges and taxes/fees are unknown, not zero. No retained allocation record establishes the additional USD 0.42 allowance's scope. Therefore complete all-in accounting is not verified and project work is halted pending explicit owner instruction; no API call or continued remediation is performed. Local policy, exact ledger hash/baseline and stop reason are retained under runs/phase5-shared-budget/project_budget_policy_D33.json and project_work_halt_D33.json; AGENTS.md carries the mandatory stop across sessions. This records an owner operating constraint, not a claim of expanded runtime implementation/test coverage. No ledger entry, reservation, packet, prior result or approval was changed. Phase 5 and remaining sixteen requests, mapping/reference reviews, deterministic mapped processing, separately authorized narration and final evidence remain unfinished.

## D34 ? Resume offline work; confirm and enforce the allowance baseline

**Approved offline scope and explicit baseline decision, 2026-12-27, Vishal Yadav.** Resume offline implementation, tests and review preparation. The owner clarified that the missing final provider invoice alone is not a local-work halt. Preserve all limits and conservative reservations; no purchases, extra credits, increased spending or API calls are authorized. Establish the USD 0.42 baseline from retained evidence, count subsequent calls, implement/test persistence, and consolidate any genuine blocking uncertainty instead of assuming capacity.

**Owner clarification obtained:** In response to the one consolidated baseline question, the owner explicitly selected: "Confirm the six-attempt D31 baseline and count all later calls". The question expressly included every subsequent project call, retries and separately authorized narratives. D31's preserved six-entry prefix exactly matches the current ledger and predates attempts 007?010. Those four attempts count USD 0.00482925/0.00527025/0.00506775/0.00543525, totaling USD 0.0206025; USD 0.3993975 allowance remains. The earlier USD 0.42 was a token-bound estimate, so no unsupported earlier hard-cap decision is invented. The owner's current confirmation establishes the baseline/scope explicitly. Earlier usage USD 0.0118935 and USD 0.9405 reservations remain in shared/overall accounting. Total usage estimates USD 0.032496, unknown reservations USD 0.9405, shared remaining USD 1.027004; 10/40 attempts. Confirmed charges and taxes/fees remain unverified, not zero. No new financial uncertainty requires an owner answer on this evidence.

**Local implementation:** Controls bind that baseline, ten opening entries, original rates and USD 0.42/USD 2/USD 5/40 limits. A write-ahead checkpoint detects rollback, loss and interrupted writes; known supported billing/fees count without duplicating estimates, and old unknown reservations cannot be settled by new workflow calls. Every request/retry/narrative requires the maximum USD 0.3135 reservation at retained rates. A budget failure persists a halt; invoice unavailability alone is not a hold. Old packet approval is insufficient for the new project-controls-bound API resume, which remains absent. All source packet hashes, previous responses/scores, approvals and ledger entries remain preserved. Historical D33 halt is superseded for offline work by offline_resume_D34.json, not deleted.

The exact D32 v3 request is now selectable behind a new explicit packet format, with normalization only for complete new v3 suggestions before unchanged strict validation. Legacy M03 remains rejected. The separately held one-output M03 pilot excludes the sixteen paused requests, with pending/disabled templates and exact outbound preview in runs/phase5bc-m03-v3-D34-final. Its wire hash remains sha256:8564ce3b6c018dd1e807534cc29dc9b72f7d7b9b9456b661404ca18879e2da0b; model/endpoint/input/settings/dependencies unchanged. One unknown pilot outcome would block the transient retry under the allowance. A future derived narrative metadata inheritance defect was also fixed locally: use explanation v1, one output/two attempts and no inherited mapping/reused schedule, retaining shared controls and separate authorization. No actual mapped narrative was generated or called.

**External execution status: paused, not authorized by D34.** Human M03/M07 mapping decisions, independent reference approval, remaining actual evaluation, approved mapped processing, separately authorized narrative/review and final Phase 5 evidence remain pending. Original M02 approval/false positive, M03 rejection and Phase 4 finding-mapping, blind, D16/D18 and release gates are preserved. Changes remain local/uncommitted. Verification commands and actual outcomes are recorded in VALIDATION_PLAN.md and runs/phase5-budget-D34; offline doubles are not live model evidence.

**D34 final offline verification:** Full suite 371 passed in 327.07 seconds; final production-focused suite 94 passed in 83.32 seconds; final added narrative/ledger-binding checks 26 passed in 23.03 seconds after correcting shared test-fixture isolation. No production safeguard/reference change was made to clear a test. Exact commands, initial fixture failures, preservation checks and remaining limitations are recorded in VALIDATION_PLAN.md and local XML/JSON. 444 earlier files, all ten ledger entries and 42 original wires are unchanged. Final pilot packet sha256:e09e98198a727a2430c201332ad5f2203ba47532a0183a651b561660e83df6df freezes the final source/test snapshot. The earlier staging packet remains separately retained; both are unexecuted. No project API resume, new mapping approval or spending authorization was created.
