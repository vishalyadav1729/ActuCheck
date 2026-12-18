"""Write the Phase 1A templates and the owner-specified DEMO_AUTO fixture."""

import argparse
import json
from decimal import Decimal
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter


REFERENCE = (
    Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "golden" / "expected.json"
)

HEADERS = {
    "Policies": (
        "policy_id", "term_id", "coverage_start", "coverage_end", "period_start",
        "period_end", "currency", "earned_premium", "earned_exposure",
    ),
    "Claims": (
        "claim_id", "policy_id", "loss_date", "reported_date", "period_start",
        "period_end", "valuation_date", "currency", "paid_loss_to_date",
        "case_reserve", "claim_status",
    ),
    "Controls": (
        "period_start", "period_end", "currency", "metric", "basis",
        "valuation_date", "control_amount", "expected_count", "control_source_ref",
    ),
}

POLICY_INPUTS = (
    ("P001", "T01", "2024-01-01", "2025-01-01", 0, "0.000000"),
    ("P001", "T02", "2025-01-01", "2026-01-01", 10000, "0.083333"),
    ("P002", "T01", "2025-01-01", "2026-01-01", 15000, "0.083333"),
    ("P003", "T01", "2025-01-01", "2026-01-01", 20000, "0.083333"),
    ("P004", "T01", "2024-07-01", "2025-01-01", 0, "0.000000"),
)

CLAIM_INPUTS = (
    ("C001", "P001", "2024-12-31", "2025-01-02", 10000, 20000, "open"),
    ("C002", "P001", "2025-01-01", "2025-01-01", 15000, 10000, "open"),
    ("C003", "P002", "2025-01-20", "2025-01-21", 25000, 0, "closed"),
    ("C004", "P004", "2024-12-20", "2024-12-21", 5000, 0, "closed"),
)

CONTROL_BASIS = {
    "earned_premium": "period_total",
    "paid_loss_to_date": "cumulative_at_valuation",
    "case_reserve": "balance_at_valuation",
    "reported_incurred_loss": "cumulative_at_valuation",
    "policy_term_count": "reporting_population",
    "claim_count": "population_at_valuation",
}

NUMBER_FORMATS = {
    "earned_premium": "0.00",
    "earned_exposure": "0.000000",
    "paid_loss_to_date": "0.00",
    "case_reserve": "0.00",
    "control_amount": "0.00",
    "expected_count": "0",
}


def golden_rows(reference):
    period = reference["period_start"], reference["period_end"]
    valuation = reference["valuation_date"]
    currency = reference["currency"]
    source_ref = "REFERENCE.md#independent-controls"

    policies = [
        (policy_id, term_id, start, end, *period, currency,
         Decimal(premium_cents).scaleb(-2), Decimal(exposure))
        for policy_id, term_id, start, end, premium_cents, exposure in POLICY_INPUTS
    ]
    claims = [
        (claim_id, policy_id, loss, reported, *period, valuation, currency,
         Decimal(paid_cents).scaleb(-2), Decimal(reserve_cents).scaleb(-2), status)
        for claim_id, policy_id, loss, reported, paid_cents, reserve_cents, status
        in CLAIM_INPUTS
    ]
    money_controls = [
        (*period, currency, metric, CONTROL_BASIS[metric],
         None if metric == "earned_premium" else valuation,
         Decimal(cents).scaleb(-2), None, source_ref)
        for metric, cents in reference["financial_controls_cents"].items()
    ]
    count_controls = [
        (*period, currency, metric, CONTROL_BASIS[metric],
         valuation if metric == "claim_count" else None,
         None, count, source_ref)
        for metric, count in reference["count_controls"].items()
    ]
    return {"Policies": policies, "Claims": claims, "Controls": money_controls + count_controls}


def write_workbook(path, sheet_name, rows):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = sheet_name
    sheet.freeze_panes = "A2"
    headers = HEADERS[sheet_name]
    sheet.append(headers)
    for row in rows:
        sheet.append(row)
    for index, header in enumerate(headers, start=1):
        dimension = sheet.column_dimensions[get_column_letter(index)]
        dimension.width = max(14, len(header) + 2)
        dimension.number_format = NUMBER_FORMATS.get(header, "@")
        sheet.cell(1, index).font = Font(bold=True)
        for row_index in range(2, len(rows) + 2):
            cell = sheet.cell(row_index, index)
            if cell.value is not None:
                dimension.width = max(dimension.width, len(str(cell.value)) + 2)
                cell.number_format = dimension.number_format

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as output:
        workbook.save(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_root", type=Path, help="Root for templates and golden workbooks")
    args = parser.parse_args()
    rows_by_role = golden_rows(json.loads(REFERENCE.read_text(encoding="utf-8")))

    jobs = []
    for role, rows in rows_by_role.items():
        jobs.append((args.output_root / "templates" / f"{role}.xlsx", role, ()))
        golden_dir = args.output_root / "tests" / "fixtures" / "golden"
        jobs.append((golden_dir / f"{role}.xlsx", role, rows))

    for path, _, _ in jobs:
        if path.exists():
            parser.error(f"{path} already exists. Choose a fresh output root.")
    for path, sheet_name, rows in jobs:
        write_workbook(path, sheet_name, rows)
        print(path)


if __name__ == "__main__":
    main()
