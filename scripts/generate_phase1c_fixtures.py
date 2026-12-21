"""Transcribe the fixed Phase 1C reference into development and candidate workbooks."""

import argparse
import json
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from shutil import copyfile
from decimal import Decimal

from openpyxl import load_workbook

from generate_development_cases import apply_fixture_edit
from generate_fixtures import CONTROL_BASIS, write_workbook


ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "tests" / "fixtures" / "phase1c" / "reference_v1.json"


def source_rows(source, scope):
    period = scope["period_start"], scope["period_end"]
    policies = [
        (policy_id, term_id, start, end, *period, scope["currency"],
         Decimal(premium_cents).scaleb(-2), Decimal(exposure))
        for policy_id, term_id, start, end, premium_cents, exposure in source["policies"]
    ]
    claims = [
        (claim_id, policy_id, loss, reported, *period, scope["valuation_date"],
         scope["currency"], Decimal(paid_cents).scaleb(-2),
         Decimal(reserve_cents).scaleb(-2), status)
        for claim_id, policy_id, loss, reported, paid_cents, reserve_cents, status
        in source["claims"]
    ]
    return {"Policies": policies, "Claims": claims}


def control_rows(expected, scope, source_reference):
    period = scope["period_start"], scope["period_end"]
    currency = scope["currency"]
    valuation = scope["valuation_date"]
    financial = [
        (*period, currency, metric, CONTROL_BASIS[metric],
         None if metric == "earned_premium" else valuation,
         Decimal(cents).scaleb(-2), None, source_reference)
        for metric, cents in expected["financial_controls_cents"].items()
    ]
    counts = [
        (*period, currency, metric, CONTROL_BASIS[metric],
         valuation if metric == "claim_count" else None,
         None, count, source_reference)
        for metric, count in expected["count_controls"].items()
    ]
    return financial + counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_directory", type=Path, help="Parent for Phase 1C workbook folders")
    args = parser.parse_args()
    reference = json.loads(REFERENCE.read_text(encoding="utf-8"))
    case_directories = [
        args.output_directory / "acceptance" / case["case_id"]
        for case in reference["acceptance_cases"]
    ]
    source_directories = (
        args.output_directory / "development",
        args.output_directory / "acceptance" / "base",
    )
    manifest_path = args.output_directory / "workbook_manifest_v1.json"
    for target in (*source_directories, *case_directories, manifest_path):
        if target.exists():
            parser.error(f"{target} already exists. Choose a fresh output directory.")

    for directory, source, expected, source_reference in (
        (source_directories[0], reference["development_source"], reference["development_expected"],
         "../REFERENCE_v1.md#development-reference"),
        (source_directories[1], reference["acceptance_source"],
         reference["acceptance_expected_inventory"], "../../REFERENCE_v1.md#acceptance-reference"),
    ):
        rows = source_rows(source, reference["scope"])
        rows["Controls"] = control_rows(expected, reference["scope"], source_reference)
        for role, records in rows.items():
            write_workbook(directory / f"{role}.xlsx", role, records)

    for case, directory in zip(reference["acceptance_cases"], case_directories, strict=True):
        directory.mkdir(parents=True)
        for role in ("Policies", "Claims", "Controls"):
            filename = f"{role}.xlsx"
            target = directory / filename
            copyfile(source_directories[1] / filename, target)
            changes = [change for change in case["changes"] if change["workbook"] == filename]
            if changes:
                with closing(load_workbook(target, data_only=False, keep_links=False)) as workbook:
                    for change in changes:
                        apply_fixture_edit(workbook[role], change)
                    workbook.save(target)

    artifacts = []
    for directory in (*source_directories, *case_directories):
        for role in ("Policies", "Claims", "Controls"):
            path = directory / f"{role}.xlsx"
            with closing(load_workbook(path, read_only=True, data_only=False)) as workbook:
                record_count = workbook[role].max_row - 1
            artifacts.append({
                "path": path.relative_to(args.output_directory).as_posix(),
                "sha256": sha256(path.read_bytes()).hexdigest(),
                "workbook": path.name,
                "sheet": role,
                "header_row": 1,
                "first_data_row": 2,
                "last_data_row": record_count + 1,
                "record_count": record_count,
            })
    manifest = {
        "reference_id": reference["reference_id"],
        "review_status": reference["review"]["status"],
        "workbooks": artifacts,
    }
    with manifest_path.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(manifest, output, indent=2)
        output.write("\n")
    print(f"Created {len(artifacts)} workbooks and {manifest_path}")


if __name__ == "__main__":
    main()
