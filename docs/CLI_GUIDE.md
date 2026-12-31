# Local validation and reconciliation commands

> Prefer a web page? The same engine runs behind the [interface](UI_GUIDE.md), with a live demo at https://actucheck.streamlit.app/. Both give identical results.

See the [Phase 5B/5C guide](AI_LIVE_GUIDE.md) for the authorized isolated SDK, owner execution hold, exact synthetic packet, actual-output report and reviewed mapping-to-narrative commands. Actual live results and current budget totals are recorded in that guide and the [decision log](DECISION_LOG.md). Deterministic commands below retain their behavior.

Phase 5A adds a separate [local AI review workflow](AI_WORKFLOW_GUIDE.md). It uses explicit offline test doubles and versioned request/response JSON. The deterministic command accepts optional `--policies-mapping`, `--claims-mapping` and `--controls-mapping` paths to explicitly approved schema mappings. Original headers and source cells remain traceable in Mappings sheets and evidence.json. Canonical commands below retain their behavior. The [integration proposal](AI_INTEGRATION_PROPOSAL.md) requires separate approval for provider dependencies and external calls. Live AI quality, Phase 4 finding-mapping approval, blind evaluation and D16/D18 decisions remain pending.

Run these commands in PowerShell from the repository root using the Python environment with the declared dependencies. The verified environment uses Python 3.13.5, openpyxl 3.1.5 and pytest 8.3.4. On macOS or Linux, run the same commands in bash or zsh: replace each trailing backtick with `\`, write `$name = "value"` assignments as `name="value"`, and read the exit code with `echo $?` instead of `$LASTEXITCODE`. The [README](../README.md#quick-start) has ready-to-run bash examples. The existing package runs directly through `python -m src.actucheck`.

The command accepts the three XLSX paths, selected worksheet names, portfolio label, calendar month in `YYYY-MM` format and an output directory. Worksheet flags default to Policies, Claims and Controls. The examples specify them explicitly.

## Golden case

```powershell
$goldenOutput = "runs/golden-" + (Get-Date -Format "yyyyMMdd-HHmmss")
python -m src.actucheck `
  --policies "tests/fixtures/golden/Policies.xlsx" `
  --policies-sheet "Policies" `
  --claims "tests/fixtures/golden/Claims.xlsx" `
  --claims-sheet "Claims" `
  --controls "tests/fixtures/golden/Controls.xlsx" `
  --controls-sheet "Controls" `
  --portfolio "DEMO_AUTO" `
  --month "2025-01" `
  --output-dir $goldenOutput
$LASTEXITCODE
```

Expect exit code **0**. Open `$goldenOutput/Exception_Report.xlsx`. Findings has headers in row 1 and no finding rows. On Claim_Links, inspect rows 2–5.

| Report row | Claim | Policy term | Original Policies row |
| --- | --- | --- | --- |
| 2 | C001 | P001/T01 | 2 |
| 3 | C002 | P001/T02 | 3 |
| 4 | C003 | P002/T01 | 4 |
| 5 | C004 | P004/T01 | 6 |

All four linkage statuses are `matched`. P001's repeated policy ID belongs to distinct terms.

## Blocking duplicate case

```powershell
$duplicateOutput = "runs/B02-" + (Get-Date -Format "yyyyMMdd-HHmmss")
python -m src.actucheck `
  --policies "tests/fixtures/development/B02/Policies.xlsx" `
  --policies-sheet "Policies" `
  --claims "tests/fixtures/development/B02/Claims.xlsx" `
  --claims-sheet "Claims" `
  --controls "tests/fixtures/development/B02/Controls.xlsx" `
  --controls-sheet "Controls" `
  --portfolio "DEMO_AUTO" `
  --month "2025-01" `
  --output-dir $duplicateOutput
$LASTEXITCODE
```

Expect exit code **2**. In `$duplicateOutput/Exception_Report.xlsx`, inspect Findings rows **2 and 3**. Both have rule **VAL008**, blocking severity and claim ID C001. They identify original Claims rows **2 and 6**. The related_sources column preserves both references, including workbook hashes. Claim_Links retains all five physical claims. Its rows 2 and 6 have invalid linkage status because the duplicate claim key requires disposition.

For C03, use the same command with paths under `tests/fixtures/phase1c/acceptance/C03` and portfolio `ACCEPT_AUTO_1C`. Expect exit **1** and Findings row 2 with **REV001** at Policies H4, preserving −25.00. Coverage links remain matched.

## Output and exit codes

| Code | Meaning |
| --- | --- |
| 0 | Validation completed with no blocking or review findings. Informational findings may be present. |
| 1 | Validation completed with review findings and no blocking findings. |
| 2 | Validation completed with blocking findings, including structural input failures. |
| 3 | Invalid command arguments, unavailable output location or an operational failure prevented completion. Read the short stderr message. |

The report has four sheets.

- **Findings** contains stable rule IDs, severity, role, workbook, SHA-256, worksheet, physical Excel row and column, field, original cell value, related source references and an explanation.
- **Claim_Links** contains one entry per physical claim row, including successful, missing, invalid and ambiguous links. Candidate policy rows and their hashes remain visible.
- **Inputs** records the three input identities, selected sheets, hashes and intake row counts.
- **Run** records the scope, schema and rule versions, validation status and finding counts.

`evidence.json` preserves full canonical cell values, cell types, parsed records, invalid fields, findings and linkage evidence. Parsed monetary values are integer CAD cents. Stored numeric worksheet literals are retained as exact decimals before conversion. Original workbook files remain the source evidence.

Every string in the XLSX report is explicitly written as text. Formula-like source values remain inert. Values exceeding Excel's cell-text limit have a preview in the report and a full value in `evidence.json`.

An output directory can already exist, but its report and evidence paths must be unused. A lock prevents concurrent commands from publishing into the same directory. The report is published after its supporting evidence is staged successfully. A report-publication or output-permission failure yields exit 3. Use a separate output directory for a retry so earlier evidence remains available. The `runs` directory is excluded from Git.

## Validation and decisions

Schema version `1` and rule version `phase2-v1` implement the [documented rule catalog](DATA_DICTIONARY.md#phase-2-rule-catalog). Findings are ordered by role, worksheet, Excel row, column, field and rule ID, with deterministic ordering of remaining details.

The accepted C03 signed adjustment receives a review flag and retains its sign. Negative cumulative paid balances, negative ending reserves and negative exposure receive review findings. Their financial eligibility and any consequential correction require an owner decision from source evidence before Phase 3 processing. A closed claim with a nonzero reserve also requires review. Duplicate disposition and overlapping coverage decisions require a reviewer.

Successful linkage establishes coverage using the policy ID, loss date, term key, coverage dates and run scope. Missing policy financial amounts remain findings while otherwise valid coverage evidence can establish a link. An invalid or duplicated candidate term, or an unknown policy identifier that prevents establishing uniqueness, produces an invalid link with source evidence. Multiple valid covered terms produce an ambiguous link.

Phase 2 validates control-row structure and field values. Count comparisons, expected-ID inventory comparisons, financial aggregation, approved corrections and reconciliation outcomes follow in Phase 3. A clean Phase 2 result on B04, B05, C04, C05 or I01 represents this phase's checks. The accepted reference cases continue to define their later expected outcomes.

## Phase 3 golden reconciliation

Add `--reconcile` to enable Phase 3. Existing commands without that flag retain their validation-only behavior and exit codes.

```powershell
$out = "runs/reconciled-golden-" + (Get-Date -Format "yyyyMMdd-HHmmss")
python -m src.actucheck `
  --policies "tests/fixtures/golden/Policies.xlsx" --policies-sheet Policies `
  --claims "tests/fixtures/golden/Claims.xlsx" --claims-sheet Claims `
  --controls "tests/fixtures/golden/Controls.xlsx" --controls-sheet Controls `
  --portfolio DEMO_AUTO --month "2025-01" --reconcile --output-dir $out
$LASTEXITCODE
```

Expect exit 0 and matched population controls of five policy terms and four claims. In Reconciliation_Report.xlsx, Financial rows 2–5 show premium CAD 450.00, paid CAD 550.00, reserves CAD 300.00 and incurred CAD 850.00. Verified cents are 45000, 55000, 30000 and 85000, with zero variances. Population rows 2–3 show the policy-term and claim results.

The derived datasets are provisional. `run_receipt.json` records a completed processing bundle and its artifact hashes. Dataset approval is a separate state.

## Phase 3 blocked reconciliation

```powershell
$out = "runs/reconciled-B05-" + (Get-Date -Format "yyyyMMdd-HHmmss")
python -m src.actucheck `
  --policies "tests/fixtures/development/B05/Policies.xlsx" --policies-sheet Policies `
  --claims "tests/fixtures/development/B05/Claims.xlsx" --claims-sheet Claims `
  --controls "tests/fixtures/development/B05/Controls.xlsx" --controls-sheet Controls `
  --portfolio DEMO_AUTO --month "2025-01" --reconcile --output-dir $out
$LASTEXITCODE
```

Expect exit 2. Population row 3 shows three observed claims versus four expected and a variance of −1. Financial rows 3–5 are indeterminate. Their diagnostic subtotals are CAD 500.00 paid, CAD 300.00 reserves and CAD 800.00 incurred. The matching reserve subtotal remains diagnostic while the population is incomplete.

## Phase 3 approved correction

This example restores B04's C003 paid amount from CAD 350.00 to the independently established CAD 250.00. Review the source evidence before entering your approval metadata. The command prompts for reviewer identity, rationale and source reference.

```powershell
$caseDir = "tests/fixtures/development/B04"
$approvalDir = "runs/correction-" + (Get-Date -Format "yyyyMMdd-HHmmss")
New-Item -ItemType Directory -Path $approvalDir | Out-Null
$reviewer = Read-Host "Reviewer identity"
$rationale = Read-Host "Rationale after independently verifying C003 paid of CAD 250.00"
$sourceEvidence = Read-Host "Independent source evidence reference"
$approval = @{
  version = 1
  corrections = @(@{
    action_id = "restore-C003-paid"
    workbook_role = "Claims"
    input_sha256 = (Get-FileHash -LiteralPath "$caseDir/Claims.xlsx" -Algorithm SHA256).Hash.ToLowerInvariant()
    worksheet = "Claims"
    row = 4
    field = "paid_loss_to_date"
    original_value = 350
    replacement_value = 250
    reviewer = $reviewer
    approved_at = [DateTimeOffset]::UtcNow.ToString("o")
    rationale = $rationale
    evidence_ref = $sourceEvidence
  })
}
$approvalPath = "$approvalDir/approval.json"
$approval | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $approvalPath -Encoding UTF8
python -m src.actucheck `
  --policies "$caseDir/Policies.xlsx" --policies-sheet Policies `
  --claims "$caseDir/Claims.xlsx" --claims-sheet Claims `
  --controls "$caseDir/Controls.xlsx" --controls-sheet Controls `
  --portfolio DEMO_AUTO --month "2025-01" --reconcile `
  --corrections $approvalPath --output-dir "$approvalDir/output"
$LASTEXITCODE
```

Expect exit 0 and all financial and count comparisons matched. Inspect Audit_Trail.xlsx Actions row 2 for the original and replacement values and approval metadata. Inspect Cleaned_Claims.xlsx row 4 for C003's paid value 250.00. Correction approval authorizes the stated change. Dataset release requires version-bound approval after checks pass.

## Phase 3 optional documents

All optional documents are local UTF-8 JSON objects with integer `version: 1`. Duplicate JSON properties and invalid numbers are rejected. Their paths, SHA-256 hashes, contents and acceptance or rejection outcomes are retained in the audit evidence.

An inventory is supplied explicitly with `--expected-inventory path.json`. It requires the selected `portfolio`, `period_start`, `period_end`, `valuation_date`, `currency` and a nonblank independent `source_ref`. Include `policy_terms`, `claim_ids` or both. Each list must contain unique text identifiers. Policy terms are two-element arrays.

```json
{
  "version": 1,
  "portfolio": "ACCEPT_AUTO_1C",
  "period_start": "2025-01-01",
  "period_end": "2025-02-01",
  "valuation_date": "2025-01-31",
  "currency": "CAD",
  "source_ref": "Independently reviewed inventory reference",
  "policy_terms": [["AP001", "T01"], ["AP002", "T01"], ["AP003", "T01"], ["AP003", "T02"]],
  "claim_ids": ["AC001", "AC002", "AC003"]
}
```

For C05, this inventory exposes missing AC002 and unexpected AC999, even though the observed count and totals agree. A conflict between inventory cardinality and its independent count control makes the result indeterminate. The production package reads submitted workbooks and explicitly supplied documents. Fixture manifests and golden expectations are used by tests.

A correction document can contain `corrections`, `duplicate_dispositions` and `exclusions` arrays. Every action requires a unique `action_id`, workbook role, input SHA-256, worksheet, reviewer, timezone-aware `approved_at`, rationale and `evidence_ref`. Source hashes accept either hexadecimal case. Cell corrections also require Excel row, canonical field, original value and scalar replacement value. Numeric originals compare exactly as numbers. Text compares verbatim. Genuine Excel dates bind to the corresponding date-only value.

The entire action batch is checked before application. Any stale binding, incomplete approval, conflicting target or invalid row selection rejects the batch. The original inputs remain intact. Accepted edits are applied to a derived record copy, followed by fresh validation, linkage and reconciliation. A replacement that still violates a data rule remains visible in audit evidence and blocks the applicable result.

For `duplicate_dispositions`, include `rows` with the complete duplicate group. Each entry contains `row` and `original_values` for every canonical field. Set `retained_row` to exactly one source row. All original rows remain in Audit_Trail.xlsx Original_Rows and evidence.json. Retaining one duplicate candidate preserves the intended distinct population.

For a population `exclusion`, provide `row`, full `original_values`, `comparable_controls_sha256` and `control_scope_ref`. The SHA-256 must identify the submitted Controls workbook. Every affected count and financial control must carry that independent source reference. Supply those controls independently for the intended remaining population. Claim exclusions affect claim count, paid, reserves and incurred. Policy exclusions affect policy-term count and premium. Expected inventories must also agree with the intended population.

An approval file supplied with `--release-approval path.json` requires `decision: "approve"`, the exact `dataset_version` from the first run's receipt, and the reviewer, approved_at, rationale and evidence_ref fields. Its `acknowledged_reviews` list must contain each review finding as an object with rule_id, workbook_role, worksheet, row and field. Checks must pass and all required population and financial statuses must be matched.

The dataset version identifies the canonical derived records, input hashes, scope, rule version, inventory and correction decisions. It excludes environment paths and XLSX container timestamps. A changed source or decision requires a new version approval. Local metadata records reviewer assertions and evidence references. Reviewer authentication and independent source verification remain human responsibilities.

## Phase 3 reports and pending decisions

The four new workbooks accompany Exception_Report.xlsx and evidence.json.

- **Cleaned_Policies.xlsx** and **Cleaned_Claims.xlsx** contain active derived records, original source references, dataset version and release status. Money is exact decimal CAD text and dates are ISO text. Their Dataset sheets carry scope and approval metadata.
- **Reconciliation_Report.xlsx** contains Financial, Population, Limitations and Run sheets. Verified values and variances are blank for indeterminate results. Diagnostic CAD subtotals retain available CAD values, including unresolved duplicate contributions. Foreign or unknown currencies remain in evidence and block affected results. Incurred diagnostics include rows with both parsed paid and reserve values.
- **Audit_Trail.xlsx** contains applied Actions, all Original_Rows, Original_Findings, Original_Inputs, Review_Inputs and run settings. Findings in the exception report describe the derived record state with original source pointers. The audit trail supplies the before and after values.

Physical input rows, active rows, observed distinct counts and verified counts are separate columns. Count and financial variances use observed or verified value minus independent control, as applicable. Population uncertainty blocks dependent money. A missing paid value holds paid and incurred while an otherwise established reserve amount can still be verified. Policy completeness controls premium. Claim completeness, status, scope and coverage control claim financial results.

Proposed handling under D18 holds negative cumulative paid for paid/incurred, negative ending reserves for reserves/incurred, and negative exposure for premium. These metrics retain `status: indeterminate` and `review_state: unresolved_review`. Their raw subtotals stay diagnostic. This is pending owner review of eligibility and records no inclusion or exclusion approval. Dataset release approval cannot override the hold.

The accepted negative premium adjustment remains eligible with REV001 and explicit review acknowledgement for release. Closed claims with nonzero reserves retain REV005. A final reviewer can acknowledge that review when all applicable checks pass.

Phase 3 keeps the existing exit codes. A completed run with variances, indeterminate results or rejected reviewer documents exits 2 and still writes its audit bundle. Clean provisional runs can exit 0. A successfully approved dataset with acknowledged review findings can exit 1 while its approval remains explicit in the receipt.

The receipt is published last and identifies the complete artifact set by hash. An output-publication failure exits 3. Treat a bundle without its completed receipt as incomplete and use a fresh output directory to retry. Formula-like strings remain inert. Text exceeding Excel limits and unsupported XML control characters have safe report previews with full evidence in JSON. Integers exceeding 15 digits are exported as exact text to preserve Excel precision; JSON retains integer cents.

## Phase 4 evaluation

Follow the [evaluation guide](EVALUATION_GUIDE.md) for the complete reference, report contents, exit codes and owner-run blind instructions. From the repository root:

```powershell
$evaluationOut = "runs/phase4-" + (Get-Date -Format "yyyyMMdd-HHmmss")
python scripts/evaluate.py --output-dir $evaluationOut
$LASTEXITCODE
```

This executes the application cases, independent report comparisons, correction/release probes, recovery checks, normalized repeat runs, eight isolated mutations and the full pytest suite. Inspect Validation_Report.html and results.json in that folder. Evaluator exit 1 records pending gates when executed checks succeed. The existing application CLI and its exit codes remain unchanged. Review candidate rule mappings and freeze the candidate fingerprint before owner-run blind evaluation. Accepted fixture values remain fixed.

## Executed verification

Phase 5A's final regression command `python scripts/evaluate.py --output-dir runs/phase5a-verification` reran all 14 references, eight mutations and the full suite: **260 passed in 175.42 seconds**. It returned exit 1 for pending gates and no failed gate. The local demonstration `python scripts/demo_ai_workflow.py --output-dir runs/phase5a-demo-final` returned exit 0 with exact golden amounts, approved synthetic schema mappings and a provisional dataset. See the [Phase 5A guide](AI_WORKFLOW_GUIDE.md) for fresh output directories and explicit owner review. Offline results provide no live-model quality score.

Phase 4's `python scripts/evaluate.py --output-dir runs/phase4-evaluation-final` returned exit 1 for pending gates. All 14 cases matched their fixed comparisons; candidate finding agreement was TP 37, FP 0, FN 0. All eight mutations were detected. The evaluator's full pytest run returned **201 passed in 213.61 seconds**. See the [validation evidence](VALIDATION_PLAN.md#phase-4-executed-evidence-2026-12-24) for exact scope and pending gates, and the [evaluation guide](EVALUATION_GUIDE.md) for fresh output paths. These results preserve the earlier evidence below.

The accepted Phase 2 baseline was **130 passed in 69.10 seconds**. The final Phase 3 command `python -m pytest -q` returned **179 passed in 196.98 seconds**, retaining those 130 checks and adding 49 Phase 3 checks. The tests read published reports and verify original input hashes before and after runs. Two coverage-boundary mutations and three financial/population mutations failed their independent reference oracles.

The golden and B02 examples were also executed directly. The golden command returned exit 0 with no findings. B02 returned exit 2 with the two VAL008 rows described above.

Direct Phase 3 verification also covered the golden run, blocked B05, B04 with a synthetic verification reviewer record, inventory-backed C05 and I01. Their exits were 0, 2, 0, 2 and 0 respectively. Golden, corrected B04 and I01 had matched aggregates. B05/C05 claim financial results were indeterminate with diagnostic subtotals retained. All saved verification datasets remain provisional.
