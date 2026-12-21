# Phase 2 local command

Run these commands in PowerShell from the repository root using the Python environment with the declared dependencies. The verified environment uses Python 3.13.5, openpyxl 3.1.5 and pytest 8.3.4. The existing package runs directly through `python -m src.actucheck`.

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

## Executed verification

The final `python -m pytest -q` run returned **130 passed in 69.10 seconds**. This includes 55 application checks and the 75 existing fixture checks. The application checks read published reports and verify original input hashes before and after each run. Regression coverage includes dates in numeric fields and stale worksheet dimensions. Two isolated coverage-boundary mutations failed the expected reference oracles.

The golden and B02 examples were also executed directly. The golden command returned exit 0 with no findings. B02 returned exit 2 with the two VAL008 rows described above.
