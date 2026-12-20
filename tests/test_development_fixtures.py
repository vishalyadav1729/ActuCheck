"""Verify Phase 1B fixture edits and the fixed owner-specified expectations."""

import json
import subprocess
import sys
from contextlib import closing
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

import pytest
from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "tests" / "fixtures" / "golden"
DEVELOPMENT = ROOT / "tests" / "fixtures" / "development"
MANIFEST_PATH = DEVELOPMENT / "manifest.json"
MANIFEST = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
CASES = {case["case_id"]: case for case in MANIFEST["cases"]}
CASE_IDS = ("B01", "B02", "B03", "B04", "B05", "B06", "I01")
ROLES = ("Policies", "Claims", "Controls")
GOLDEN_HASHES = {
    "Policies.xlsx": "18c2ac7c1fbccccce85285989b38d5b27772768c8286f0a42c4c2d7935d45c93",
    "Claims.xlsx": "bdc54448b4f5aceaadb0a90a6573cf384f0f11a751ef5832386ab0555385891e",
    "Controls.xlsx": "32617d3b06e460416410cf8673625419518181655b69dafb1485a462c82a90f5",
}
# Fixed edits from the owner's request, independent of the manifest and generator.
# Each tuple contains sheet, Excel row, Excel column, original and replacement.
CELL_EDITS = {
    "B01": [("Policies", 4, 8, 150, None)],
    "B02": [],
    "B03": [("Claims", 4, 2, "P002", "P999")],
    "B04": [("Claims", 4, 9, 250, 350)],
    "B05": [],
    "B06": [
        ("Claims", 5, 3, "2024-12-20", "2025-01-01"),
        ("Claims", 5, 4, "2024-12-21", "2025-01-01"),
    ],
    "I01": [("Claims", 2, 9, 100, 200), ("Claims", 4, 9, 250, 150)],
}
DIAGNOSTIC_CENTS = {
    "B01": (30000, 55000, 30000, 85000),
    "B02": (45000, 65000, 50000, 115000),
    "B03": (45000, 55000, 30000, 85000),
    "B04": (45000, 65000, 30000, 95000),
    "B05": (45000, 50000, 30000, 80000),
    "B06": (45000, 55000, 30000, 85000),
    "I01": (45000, 55000, 30000, 85000),
}
METRICS = ("earned_premium", "paid_loss_to_date", "case_reserve", "reported_incurred_loss")
FINANCIAL_STATUSES = {
    "B01": ("indeterminate", "matched", "matched", "matched"),
    "B02": ("matched", "indeterminate", "indeterminate", "indeterminate"),
    "B03": ("matched", "indeterminate", "indeterminate", "indeterminate"),
    "B04": ("matched", "variance", "matched", "variance"),
    "B05": ("matched", "indeterminate", "indeterminate", "indeterminate"),
    "B06": ("matched", "indeterminate", "indeterminate", "indeterminate"),
    "I01": ("matched", "matched", "matched", "matched"),
}
CLAIM_COUNT_STATUSES = {
    "B01": ("matched", 4, 0),
    "B02": ("indeterminate", None, None),
    "B03": ("indeterminate", None, None),
    "B04": ("matched", 4, 0),
    "B05": ("variance", 3, -1),
    "B06": ("indeterminate", None, None),
    "I01": ("matched", 4, 0),
}
FINDINGS = {
    "B01": [("missing_required_earned_premium", [("Policies.xlsx", 4, "earned_premium")])],
    "B02": [("duplicate_claim_key", [("Claims.xlsx", 2, "claim_id"), ("Claims.xlsx", 6, "claim_id")])],
    "B03": [("missing_policy_term_link", [("Claims.xlsx", 4, "policy_id")])],
    "B04": [
        ("financial_control_variance", [("Controls.xlsx", 3, "control_amount")]),
        ("financial_control_variance", [("Controls.xlsx", 5, "control_amount")]),
    ],
    "B05": [("claim_count_variance", [("Controls.xlsx", 7, "expected_count")])],
    "B06": [("no_covered_term_at_loss_date", [
        ("Claims.xlsx", 5, "loss_date"), ("Policies.xlsx", 6, "coverage_end"),
    ])],
    "I01": [],
}


def workbook_cells(path, role):
    with closing(load_workbook(path, read_only=True, data_only=False, keep_links=False)) as workbook:
        assert workbook.sheetnames == [role]
        cells = [
            [(cell.value, cell.data_type, cell.number_format) for cell in row]
            for row in workbook[role].iter_rows()
        ]
        assert all(cell[1] != "f" for row in cells for cell in row)
        return cells


@pytest.mark.parametrize("filename", GOLDEN_HASHES)
def test_original_golden_workbook_hashes(filename):
    expected_hash = GOLDEN_HASHES[filename]
    assert sha256((GOLDEN / filename).read_bytes()).hexdigest() == expected_hash
    assert MANIFEST["source_workbook_sha256"][filename] == expected_hash
    assert expected_hash in (GOLDEN / "REFERENCE.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("case_id", CASE_IDS)
def test_only_the_requested_cells_or_rows_changed(case_id):
    for role in ROLES:
        source = GOLDEN / f"{role}.xlsx"
        target = DEVELOPMENT / case_id / source.name
        expected = workbook_cells(source, role)
        changed_role = "Policies" if case_id == "B01" else "Claims"

        for edit_role, row, column, original, replacement in CELL_EDITS[case_id]:
            if role == edit_role:
                cell = expected[row - 1][column - 1]
                assert cell[0] == original
                expected[row - 1][column - 1] = (replacement, cell[1], cell[2])
        if case_id == "B02" and role == "Claims":
            expected.append(expected[1].copy())
        if case_id == "B05" and role == "Claims":
            expected.pop(4)

        assert workbook_cells(target, role) == expected
        if role != changed_role:
            assert target.read_bytes() == source.read_bytes()


@pytest.mark.parametrize("case_id", CASE_IDS)
def test_manifest_records_the_exact_source_and_replacement(case_id):
    expected_changes = []
    for role, row, column, original, replacement in CELL_EDITS[case_id]:
        header = workbook_cells(GOLDEN / f"{role}.xlsx", role)[0][column - 1][0]
        expected_changes.append({
            "operation": "set_cell", "workbook": f"{role}.xlsx", "sheet": role,
            "source_row": row, "row": row, "field": header,
            "original_value": original, "replacement_value": replacement,
        })
    if case_id in ("B02", "B05"):
        rows = workbook_cells(GOLDEN / "Claims.xlsx", "Claims")
        source_row = 2 if case_id == "B02" else 5
        record = dict(zip(
            (cell[0] for cell in rows[0]),
            (cell[0] for cell in rows[source_row - 1]),
            strict=True,
        ))
        expected_changes.append({
            "operation": "append_row" if case_id == "B02" else "remove_row",
            "workbook": "Claims.xlsx", "sheet": "Claims",
            "source_row": source_row, "row": 6 if case_id == "B02" else 5, "field": "*",
            "original_value": None if case_id == "B02" else record,
            "replacement_value": record if case_id == "B02" else None,
        })
    assert CASES[case_id]["changes"] == expected_changes


@pytest.mark.parametrize("case_id", CASE_IDS)
def test_record_counts_and_independent_diagnostic_totals(case_id):
    policy_cells = workbook_cells(DEVELOPMENT / case_id / "Policies.xlsx", "Policies")[1:]
    claim_cells = workbook_cells(DEVELOPMENT / case_id / "Claims.xlsx", "Claims")[1:]
    policies = [[cell[0] for cell in row] for row in policy_cells]
    claims = [[cell[0] for cell in row] for row in claim_cells]
    assert CASES[case_id]["expected_counts"] == {
        "policy_rows": len(policies),
        "policy_term_count": len({tuple(row[:2]) for row in policies}),
        "claim_rows": len(claims),
        "distinct_claim_ids": len({row[0] for row in claims}),
    }
    assert len(policies) == 5
    assert len(claims) == {"B02": 5, "B05": 3}.get(case_id, 4)
    # Raw fixture arithmetic checks the independently fixed diagnostics only.
    # It makes no eligibility or application reconciliation decisions.
    premium = sum(Decimal(str(row[7])) for row in policies if row[7] is not None) * 100
    paid = sum(Decimal(str(row[8])) for row in claims) * 100
    reserve = sum(Decimal(str(row[9])) for row in claims) * 100
    assert (premium, paid, reserve, paid + reserve) == DIAGNOSTIC_CENTS[case_id]
    assert CASES[case_id]["diagnostic_totals_cents"] == dict(zip(
        ("available_earned_premium", "raw_paid_loss_to_date", "raw_case_reserve",
         "raw_reported_incurred_loss"),
        DIAGNOSTIC_CENTS[case_id],
        strict=True,
    ))


@pytest.mark.parametrize("case_id", CASE_IDS)
def test_fixed_findings_and_reconciliation_expectations(case_id):
    case = CASES[case_id]
    results = case["expected_financial_reconciliation"]
    controls = (45000, 55000, 30000, 85000)
    for metric, status, raw_cents, control in zip(
        METRICS, FINANCIAL_STATUSES[case_id], DIAGNOSTIC_CENTS[case_id], controls, strict=True,
    ):
        amount, variance = None, None
        if status != "indeterminate":
            amount, variance = raw_cents, raw_cents - control
        assert results[metric] == {
            "status": status, "amount_cents": amount, "variance_cents": variance,
        }
    assert case["expected_count_reconciliation"]["policy_term_count"] == {
        "status": "matched", "count": 5, "variance": 0,
    }
    status, count, variance = CLAIM_COUNT_STATUSES[case_id]
    assert case["expected_count_reconciliation"]["claim_count"] == {
        "status": status, "count": count, "variance": variance,
    }
    assert [
        (finding["label"], [
            (item["workbook"], item["row"], item["field"]) for item in finding["evidence"]
        ]) for finding in case["expected_findings"]
    ] == FINDINGS[case_id]
    assert all(finding["severity"] == "blocking" for finding in case["expected_findings"])
    assert case["reason"]


def test_reference_values_and_illustration_label():
    golden_expected = json.loads((GOLDEN / "expected.json").read_text(encoding="utf-8"))
    assert tuple(CASES) == CASE_IDS
    assert len(MANIFEST["cases"]) == 7
    for field in ("reference_id", "portfolio", "period_start", "period_end", "valuation_date",
                  "currency", "tolerance_cents"):
        assert MANIFEST[field] == golden_expected[field]
    assert MANIFEST["unchanged_financial_controls_cents"] == golden_expected["financial_controls_cents"]
    assert MANIFEST["unchanged_count_controls"] == golden_expected["count_controls"]
    assert all(CASES[case_id]["kind"] == "development_case" for case_id in CASE_IDS[:6])
    assert CASES["I01"]["kind"] == "limitation_illustration"
    assert CASES["I01"]["expected_findings"] == []
    assert "independent record-level source" in CASES["I01"]["limitation"]


def test_excluded_coverage_end_and_reported_date():
    claims = workbook_cells(DEVELOPMENT / "B06" / "Claims.xlsx", "Claims")
    policies = workbook_cells(DEVELOPMENT / "B06" / "Policies.xlsx", "Policies")
    assert claims[4][2][0] == policies[5][3][0] == "2025-01-01"
    assert claims[4][3][0] == claims[4][2][0]


def test_generator_reproduces_cases_without_changing_sources_or_expectations(tmp_path):
    protected = {path: path.read_bytes() for path in GOLDEN.iterdir() if path.is_file()}
    protected[MANIFEST_PATH] = MANIFEST_PATH.read_bytes()
    command = [sys.executable, str(ROOT / "scripts" / "generate_development_cases.py"), str(tmp_path)]
    subprocess.run(command, check=True, capture_output=True, text=True)
    regenerated = {}
    for case_id in CASE_IDS:
        for role in ROLES:
            relative = Path(case_id) / f"{role}.xlsx"
            assert workbook_cells(tmp_path / relative, role) == workbook_cells(DEVELOPMENT / relative, role)
            regenerated[tmp_path / relative] = (tmp_path / relative).read_bytes()
    rejected = subprocess.run(command, capture_output=True, text=True)
    assert rejected.returncode == 2
    assert "already exists" in rejected.stderr
    assert all(path.read_bytes() == original for path, original in protected.items())
    assert all(path.read_bytes() == original for path, original in regenerated.items())
