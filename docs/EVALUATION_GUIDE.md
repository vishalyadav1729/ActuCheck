# Phase 4 evaluation

Run from the repository root with the existing Python environment.

```powershell
$evaluationOut = "runs/phase4-" + (Get-Date -Format "yyyyMMdd-HHmmss")
python scripts/evaluate.py --output-dir $evaluationOut
$LASTEXITCODE
```

This single command executes the real CLI on the versioned cases, correction/approval probes, an injected publication failure with recovery, repeated runs, eight isolated mutations, and the full software test suite. It writes Validation_Report.html, results.json, evaluation_spec.json and evaluation_receipt.json. Case exports, commands, logs, mutation package copies and tests/pytest.xml remain alongside the report. Choose an unused output directory for each execution.

The internal full-suite command is `python -m pytest -q --junitxml <output>/tests/pytest.xml`. You can also run the suite directly.

```powershell
python -m pytest -q
```

| Evaluator exit | Meaning |
| --- | --- |
| 0 | All evaluated gates passed. |
| 1 | Executed checks succeeded and one or more gates remain pending or not evaluated. |
| 2 | A comparison, test, integrity or verification gate failed. Inspect the report and logs. |
| 3 | Invalid arguments, a frozen-version mismatch or an operational setup error prevented completion. |

For a quick limited check, use `--case golden --cases-only`. This records omitted suite, mutation and workflow gates as not evaluated. It supplies no full Phase 4 completion claim.

## Reference and claims

[SPECIFICATION_v1.md](../evaluation/SPECIFICATION_v1.md) explains the independent mapping decisions. [spec_v1.json](../evaluation/spec_v1.json) fixes the expected values and findings before execution. The specification pins workbook/reference hashes and contains expected coverage links, membership, counts, exact cents, signed variances, statuses and affected source records.

The six acceptance cases are the golden reference and C01–C05. The eight development cases are B01–B06, I01 and the larger development portfolio. Results and rule coverage are separated by cohort. Counts include repeated executions of some source records. Accuracy claims apply only to this declared constructed sample.

New rule/record and downstream mappings remain **candidates pending independent review**. The report shows measured agreement with those candidate labels. The numerical accepted references remain fixed. Approval of the mapping and sufficient independently reviewed case composition remain gates for formal precision/recall and critical-error acceptance.

Label identity uses rule, role, worksheet, physical row, field and record identity. Severity errors and duplicate emissions have separate counters. The two C001 rows in B02 are distinct physical labels. Related-source records are also checked. Each metric shows TP, FP, FN and the numerator/denominator of precision and recall. A zero denominator is undefined. Primary and downstream metrics are reported separately.

The full software tests also exercise catalog rules that have no positive labels in the 14-case detection evaluation. A 0/0 rule row provides no positive detection evidence for that rule.

## Mutation and workflow evidence

Each mutation has a passing independent baseline and a fixed behavior assertion. Mutants run in isolated copies under the output directory. Original code and input workbooks remain intact.

- **Killed** means a valid mutant execution failed its independent behavior assertion.
- **Survived** means the selected assertion still passed.
- **Execution error** means the edit, execution or published reports were unusable.
- **Baseline failed** means the original candidate failed the selected independent assertion.
- **Equivalent** requires an independently justified equivalence decision. A surviving assertion alone provides no such decision.

The eight specified changes cover inclusive start, exclusive end, variance sign, omitted reserves, population uncertainty, duplicate uncertainty, stale correction hashes and wrong-version release approvals.

Synthetic reviewer records identify correction and release verification probes. Their before/after audit, dataset status and approval rejection are inspected in actual application exports. Operational release uses the separately reviewed, version-bound user approval workflow.

The failure probe injects an OSError at publication of Reconciliation_Report.xlsx. It checks exit 3, absence of a completed receipt, retention and protection of partial artifacts, original input preservation and successful processing in a fresh output directory.

Repeated runs compare complete normalized worksheets, evidence.json content and semantic dataset versions. XLSX ZIP timestamps, output paths, durations and resulting artifact byte hashes are execution metadata.

## Freeze the candidate for owner-held blind evaluation

Use an owner-controlled machine or private volume to which the coding agent has no access. Keep the private workbooks, specification, labels and results outside the coding workspace. The commands below use a placeholder private volume that you must replace with your actual location.

Once the reviewed candidate is ready, record its exact fingerprint.

```powershell
$privateRoot = "E:\ActuCheckPrivate"
$candidateVersion = python scripts/evaluate.py --fingerprint
$candidateVersion | Set-Content -LiteralPath "$privateRoot/frozen-candidate.txt" -Encoding UTF8
```

The fingerprint covers the application, evaluator, tests, public evaluation specification and dependency declaration. The report also records a separate application fingerprint, Git HEAD and uncommitted-file metadata. A commit is optional and remains subject to your explicit permission.

Prepare your external evaluation-spec-v1.json independently using the version 1 schema. Reuse the catalog and field definitions as a format reference. Write the expected numbers, findings, severity, links, membership and statuses from an independent calculation before execution. Keep source hash records. The specification must use:

- `evaluation_kind: "blind"`.
- `mapping_review.status: "independently_approved"`, with reviewer, timezone-aware reviewed_at and evidence_ref.
- `classification: "blind"` on each private case.
- Unique safe case IDs, source directories and selected worksheet names.
- `input_sha256` for Policies, Claims and Controls, and all required independent expected fields from the public schema.

Each case directory defaults to Policies.xlsx, Claims.xlsx and Controls.xlsx. Optional `workbooks` and `worksheets` objects can map each workbook role to a different relative filename and selected worksheet name. Workbook and reference paths must remain within the explicit private data root. Reporting month defaults to the specification's period_start month and can be supplied as `month` on a case.

The evaluator uses the same case comparison code for private inputs. Blind mode executes the private case set and leaves the public mutation/test-suite gates separate from that result.

```powershell
$privateRoot = "E:\ActuCheckPrivate"
$frozenVersion = (Get-Content -Raw -LiteralPath "$privateRoot/frozen-candidate.txt").Trim()
$blindOut = "$privateRoot/results-" + (Get-Date -Format "yyyyMMdd-HHmmss")
python scripts/evaluate.py `
  --blind --frozen-version $frozenVersion `
  --spec "$privateRoot/evaluation-spec-v1.json" `
  --data-root "$privateRoot/data" `
  --output-dir $blindOut
$LASTEXITCODE
```

A frozen-version mismatch is rejected before reading the private specification or data. Private specification, data and output paths are checked against the coding workspace. Use ownership and access controls appropriate to your private evaluation location. The coding agent creates no blind dataset.

The public report records blind evaluation as not evaluated. Only actual execution on independently held, reviewed inputs can supply blind evidence. Incomplete private execution must be reported with its actual coverage and errors.

## Outstanding decisions

Independent review of the new evaluation mappings remains pending. D16/D18 negative cumulative paid, negative ending reserve and negative exposure eligibility remains pending. The current conservative holds preserve unresolved-review state. Blind evaluation, later AI output validation and productivity benchmarking retain separate not-evaluated gates.
