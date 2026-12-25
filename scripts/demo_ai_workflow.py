"""Synthetic offline workflow demonstration, never a live AI quality evaluation."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.actucheck.ai_contracts import digest, write_json
from src.actucheck.ai_workflow import review_template


def fixed_mapping_response(case, request):
    # Explicit test double from independently written source-layout expectations.
    suggestions = []
    for column, (name, target) in enumerate(case["columns"], start=1):
        ambiguous = column in case["ambiguous_columns"]
        suggestions.append({"source_column": column, "source_name": name,
                            "canonical_field": None if ambiguous else target,
                            "evidence": [case["evidence"]], "ambiguous": ambiguous,
                            "alternatives": ["paid_loss_to_date", "case_reserve"] if ambiguous else [],
                            "confidence": 0.99 if ambiguous else None})
    mapped = {item["canonical_field"] for item in suggestions if item["canonical_field"] is not None}
    return {"version": 1, "kind": "mapping_response", "request_id": request["request_id"],
            "schema_sha256": request["schema_sha256"], "mapping_version": "offline-layout-v1",
            "suggestions": suggestions,
            "unmapped_columns": [item["source_column"] for item in suggestions if item["canonical_field"] is None],
            "unmapped_fields": sorted(set(request["canonical_fields"]) - mapped)}


def renamed_workbook(case, destination):
    path = destination / (case["role"] + ".xlsx")
    shutil.copyfile(ROOT / "tests" / "fixtures" / "golden" / path.name, path)
    book = load_workbook(path)
    try:
        sheet = book[case["role"]]
        sheet.title = case["worksheet"]
        for column, (name, _) in enumerate(case["columns"], start=1):
            cell = sheet.cell(1, column, name)
            cell.data_type = "s"
        book.save(path)
    finally:
        book.close()
    return path


def reviewer():
    return {"decision": "approve", "reviewer": "Synthetic offline demonstration reviewer",
            "approved_at": "2026-12-25T12:00:00Z", "rationale": "Offline workflow check against the manually specified extract layout.",
            "evidence_ref": "tests/fixtures/ai_offline/reference_v1.json; demonstration only, no owner approval"}


def run(arguments, expected=0):
    completed = subprocess.run([sys.executable, *arguments], cwd=ROOT, capture_output=True, text=True,
                               encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"})
    if completed.returncode != expected:
        raise ValueError(f"Local command failed ({completed.returncode}): {completed.stderr}")
    return {"command": [sys.executable, *arguments], "exit_code": completed.returncode,
            "stdout": completed.stdout, "stderr": completed.stderr}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    directory = args.output_dir.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    reference = json.loads((ROOT / "tests/fixtures/ai_offline/reference_v1.json").read_text())
    commands, mapped = [], []
    base = ["-m", "src.actucheck.ai_cli"]
    for case in reference["cases"][:3]:
        folder = directory / case["case_id"]
        folder.mkdir()
        workbook = renamed_workbook(case, folder)
        request_path, response_path = folder / "request.json", folder / "response.json"
        commands.append(run([*base, "mapping-request", "--workbook", str(workbook), "--role", case["role"],
                             "--sheet", case["worksheet"], "--output", str(request_path)]))
        request = json.loads(request_path.read_text())
        write_json(response_path, fixed_mapping_response(case, request))
        commands.append(run([*base, "mapping-draft", "--request", str(request_path), "--response-file", str(response_path),
                             "--output-dir", str(folder / "draft")], 1))
        draft = json.loads((folder / "draft/draft.json").read_text())
        review = {**review_template(draft), **reviewer()}
        review["choices"] = [{"source_column": column, "source_name": name, "canonical_field": target,
                              "rationale": case["evidence"]} for column, (name, target) in enumerate(case["columns"], 1)]
        write_json(folder / "review.json", review)
        commands.append(run([*base, "mapping-review", "--draft-dir", str(folder / "draft"), "--review-file", str(folder / "review.json"),
                             "--workbook", str(workbook), "--sheet", case["worksheet"], "--output-dir", str(folder / "decision")]))
        mapped.append((case, workbook, folder / "decision/approved_mapping.json"))
    application = ["-m", "src.actucheck"]
    for case, workbook, approval in mapped:
        role = case["role"].lower()
        application.extend(["--" + role, str(workbook), "--" + role + "-sheet", case["worksheet"], "--" + role + "-mapping", str(approval)])
    application.extend(["--portfolio", "DEMO_AUTO", "--month", "2025-01", "--reconcile", "--output-dir", str(directory / "run")])
    commands.append(run(application))
    commands.append(run([*base, "explanation-request", "--run-dir", str(directory / "run"), "--output", str(directory / "explanation_request.json")]))
    request = json.loads((directory / "explanation_request.json").read_text())
    write_json(directory / "explanation_response.json", {
        "version": 1, "kind": "explanation_response", "request_id": request["request_id"],
        "evidence_sha256": request["evidence_sha256"],
        "draft_text": "Earned premium is CAD 450.00 and matched its independent control. The dataset is provisional.",
        "evidence_refs": ["financial:earned_premium", "run"],
        "claims": [{"evidence_id": "financial:earned_premium", "field": field, "value": value}
                   for field, value in (("verified_cents", 45000), ("currency", "CAD"), ("status", "matched"))]
                  + [{"evidence_id": "run", "field": "dataset_status", "value": "provisional"}],
    })
    commands.append(run([*base, "explanation-draft", "--request", str(directory / "explanation_request.json"),
                         "--response-file", str(directory / "explanation_response.json"), "--output-dir", str(directory / "explanation_draft")], 1))
    draft = json.loads((directory / "explanation_draft/draft.json").read_text())
    review = {**review_template(draft), **reviewer(), "text_reviewed": True, "facts_reviewed": True}
    write_json(directory / "explanation_review.json", review)
    commands.append(run([*base, "explanation-review", "--draft-dir", str(directory / "explanation_draft"),
                         "--review-file", str(directory / "explanation_review.json"), "--run-dir", str(directory / "run"),
                         "--output-dir", str(directory / "explanation_decision")]))
    evidence = json.loads((directory / "run/evidence.json").read_text())
    totals = {row["metric"]: row["verified_cents"] for row in evidence["phase3"]["financial"]}
    if totals != reference["golden_expected_cents"]:
        raise ValueError("The renamed-schema demonstration differed from the independent golden amounts.")
    write_json(directory / "offline_demo_results.json", {"status": "passed", "classification": "offline_workflow_test",
               "live_ai_quality": "not_evaluated", "reviewer_records": "synthetic demonstration assertions only",
               "commands": commands, "verified_cents": totals, "dataset_status": evidence["phase3"]["dataset_status"],
               "reference_sha256": digest(reference)})
    print(f"Offline workflow demonstration passed: {directory / 'offline_demo_results.json'}")
    print("Actual AI quality not evaluated. Synthetic reviewer records confer no owner approval.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
