# Local AI workflow, Phase 5A

> The same request, draft and review steps are available as screens in the [interface](UI_GUIDE.md) (Column mapping and Explanation review). The commands below remain the reference.

Authorization is recorded under D20, dated 2026-12-25. All examples are local and synthetic. No provider SDK, key or external model call is required. The [contracts](AI_CONTRACTS.md) define the formats; the [integration proposal](AI_INTEGRATION_PROPOSAL.md) awaits separate approval.

## One-command offline demonstration

From the repository root:

```powershell
$demo = "runs/phase5a-" + (Get-Date -Format "yyyyMMdd-HHmmss")
python scripts/demo_ai_workflow.py --output-dir $demo
$LASTEXITCODE
```

Expected exit 0 means the offline demonstration succeeded. This command copies golden workbooks to an unused run folder, replaces headers with synthetic unfamiliar schemas, loads explicit file-response test doubles and exercises local review and mapped processing. It also submits a checked draft explanation. It uses clearly named synthetic reviewer records for demonstration only; these confer no owner approval. The original fixtures are preserved. Model accuracy, ambiguity handling and narrative quality are not evaluated by this demonstration.

Inspect these files under the selected output folder:

- S02/draft/Draft_Review.html: Balance A/B have unresolved paid/reserve ambiguity despite a 0.99 uncalibrated confidence suggestion.
- S02/review.json and decision/approved_mapping.json: the synthetic reviewer explicitly resolves A as paid and B as reserves using the independently written layout.
- S01/draft/Draft_Review.html: the formula-like/script-like extra header is inert text and unmapped.
- run/Audit_Trail.xlsx Mappings: all three mapping requests/responses and approvals. Original_Rows retains original record evidence.
- run/evidence.json schema_mappings: exact source headers, column positions and choices. Each record still carries its actual worksheet, row, hash and canonical-to-source column position.
- run/Reconciliation_Report.xlsx Financial: 45000/55000/30000/85000 verified cents and zero variances. Population has five verified policy terms and four claims.
- explanation_draft/Draft_Review.html and explanation_decision/explanation_decision.json: retained text, claims, source evidence, metadata and synthetic human-review decision. The processed dataset remains provisional.
- offline_demo_results.json: actual local commands, exits, exact totals and offline-only classification.

## Inspect and explicitly approve a mapping

For an unfamiliar synthetic workbook, create a request. Select the correct business role explicitly; the workflow does not infer it.

```powershell
python -m src.actucheck.ai_cli mapping-request `
  --workbook "$demo/S02/Claims.xlsx" --role Claims --sheet "Loss Export" `
  --output "$demo/new-mapping-request.json"
```

For Phase 5A, supply an explicit JSON response file conforming to that exact request. A FileResponseDouble does no inference. The demonstration's S02/response.json matches a newly built request for the identical schema.

```powershell
python -m src.actucheck.ai_cli mapping-draft `
  --request "$demo/new-mapping-request.json" --response-file "$demo/S02/response.json" `
  --output-dir "$demo/owner-draft"
python -m src.actucheck.ai_cli inspect --draft-dir "$demo/owner-draft"
Copy-Item -LiteralPath "$demo/owner-draft/review_template.json" -Destination "$demo/owner-review.json"
notepad "$demo/owner-review.json"
```

Inspect the HTML draft and source layout. In owner-review.json set decision to approve or reject. For approval, enter your reviewer identity, timezone-aware approved_at, rationale and independent evidence_ref. Keep the draft hash and mapping_version. Review every choice and provide its rationale. Resolve Balance A/B explicitly to paid_loss_to_date/case_reserve using source evidence. Do not approve when a required field cannot be established. S04 demonstrates such an unmappable required loss date. Do not substitute confidence for review.

```powershell
python -m src.actucheck.ai_cli mapping-review `
  --draft-dir "$demo/owner-draft" --review-file "$demo/owner-review.json" `
  --workbook "$demo/S02/Claims.xlsx" --sheet "Loss Export" `
  --output-dir "$demo/owner-decision"
```

Use only its approved_mapping.json for processing. Approval binds the source schema; values and every workbook hash remain subject to the deterministic checks.

```powershell
python -m src.actucheck `
  --policies "tests/fixtures/golden/Policies.xlsx" --policies-sheet Policies `
  --claims "$demo/S02/Claims.xlsx" --claims-sheet "Loss Export" `
  --claims-mapping "$demo/owner-decision/approved_mapping.json" `
  --controls "tests/fixtures/golden/Controls.xlsx" --controls-sheet Controls `
  --portfolio DEMO_AUTO --month "2025-01" --reconcile --output-dir "$demo/owner-run"
```

`--policies-mapping` and `--controls-mapping` support the other roles. Passing a draft, rejected/stale approval, duplicate target or incompatible role blocks processing with MAP001. The default canonical CLI is unchanged. Schema approval authorizes no value changes and no dataset release. Existing correction and exact-version release workflows remain separate.

## Explain a completed deterministic run

Create a request only from a completed receipt and matching artifact hashes. Blocked reconciliations still provide findings and indeterminate/variance facts; unknown amounts remain null.

```powershell
python -m src.actucheck.ai_cli explanation-request `
  --run-dir "$demo/run" --output "$demo/new-explanation-request.json"
python -m src.actucheck.ai_cli explanation-draft `
  --request "$demo/new-explanation-request.json" --response-file "$demo/explanation_response.json" `
  --output-dir "$demo/owner-explanation-draft"
```

Use a response tied to that request. Inspect Draft_Review.html and the cited facts. Copy review_template.json into a separate review file and record approve/reject, reviewer, approved_at, rationale and evidence_ref. Approval also requires text_reviewed and facts_reviewed to be true after you check all prose, including statements the structured checker cannot interpret. Unsupported/inconsistent claims require a corrected response and new review; they cannot be overridden by an approval flag.

```powershell
Copy-Item -LiteralPath "$demo/owner-explanation-draft/review_template.json" -Destination "$demo/owner-explanation-review.json"
notepad "$demo/owner-explanation-review.json"
python -m src.actucheck.ai_cli explanation-review `
  --draft-dir "$demo/owner-explanation-draft" --review-file "$demo/owner-explanation-review.json" `
  --run-dir "$demo/run" --output-dir "$demo/owner-explanation-decision"
```

The request, response, metadata, checks and review remain local audit artifacts. A changed run, draft or source schema requires fresh applicable review. A human-approved explanation remains separate from dataset approval. Reviewer identity is asserted locally; the interface supplies no authentication or digital signature.

## Exit codes and open gates

| Local AI CLI exit | Meaning |
| --- | --- |
| 0 | Request saved or explicit review decision recorded. A recorded rejection also exits 0; inspect the decision. |
| 1 | Draft/inspection requires human review. No approved mapping is produced. |
| 2 | Malformed response retained as an unapproved draft. |
| 3 | Invalid arguments, stale/rejected review submission or operational error. Inspect review_outcome.json when a review folder was created. |

Use unused output directories and files; incomplete attempts are retained. JSON and HTML render untrusted strings inertly. Existing application exits 0/1/2/3 retain their meanings from the [CLI guide](CLI_GUIDE.md).

Phase 4 finding-mapping approval and blind evaluation remain pending, along with D16/D18 negative paid/reserve/exposure eligibility. Live-model evaluation remains not evaluated. The Phase 4 report describes its original frozen candidate; Phase 5A changes create a new candidate that must be frozen and reevaluated before a later blind run. Accepted references remain fixed.
