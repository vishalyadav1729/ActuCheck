"""Check the delivered Phase 1A workbooks against the fixed reference."""

import json
import subprocess
import sys
from contextlib import closing
from decimal import Decimal
from pathlib import Path

import pytest
from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "tests" / "fixtures" / "golden"
EXPECTED = json.loads((GOLDEN / "expected.json").read_text(encoding="utf-8"))
SCHEMA = {
    "Policies": (
        "policy_id term_id coverage_start coverage_end period_start period_end currency "
        "earned_premium earned_exposure", 5,
    ),
    "Claims": (
        "claim_id policy_id loss_date reported_date period_start period_end valuation_date "
        "currency paid_loss_to_date case_reserve claim_status", 4,
    ),
    "Controls": (
        "period_start period_end currency metric basis valuation_date control_amount "
        "expected_count control_source_ref", 6,
    ),
}
PERIOD = ("2025-01-01", "2025-02-01")
VALUATION = "2025-01-31"


def workbook_rows(path, sheet_name):
    with closing(load_workbook(path, read_only=True, data_only=False)) as workbook:
        assert workbook.sheetnames == [sheet_name]
        rows = list(workbook[sheet_name].values)
        for row in workbook[sheet_name].iter_rows():
            assert all(cell.data_type != "f" for cell in row)
        return rows


@pytest.mark.parametrize("role", SCHEMA)
@pytest.mark.parametrize("populated", [False, True], ids=["template", "golden"])
def test_headers_and_record_counts(role, populated):
    directory = GOLDEN if populated else ROOT / "templates"
    headers, count = SCHEMA[role]
    rows = workbook_rows(directory / f"{role}.xlsx", role)
    assert rows[0] == tuple(headers.split())
    assert len(rows[1:]) == (count if populated else 0)


def test_policy_rows():
    rows = workbook_rows(GOLDEN / "Policies.xlsx", "Policies")[1:]
    assert [list(row[:2]) for row in rows] == EXPECTED["policy_term_keys"]
    assert all(row[4:7] == (*PERIOD, "CAD") for row in rows)
    assert [(*row[2:4], *row[7:]) for row in rows] == [
        ("2024-01-01", "2025-01-01", 0, 0),
        ("2025-01-01", "2026-01-01", 100, 0.083333),
        ("2025-01-01", "2026-01-01", 150, 0.083333),
        ("2025-01-01", "2026-01-01", 200, 0.083333),
        ("2024-07-01", "2025-01-01", 0, 0),
    ]
    assert len({row[:2] for row in rows}) == EXPECTED["count_controls"]["policy_term_count"]
    assert len({row[0] for row in rows}) == EXPECTED["diagnostics"]["distinct_policy_count"]
    exposure = sum(Decimal(str(row[8])) for row in rows)
    assert exposure == Decimal(EXPECTED["diagnostics"]["earned_exposure_vehicle_years"])
    premium_cents = sum(Decimal(str(row[7])) for row in rows) * 100
    assert premium_cents == EXPECTED["financial_controls_cents"]["earned_premium"]


def test_claim_rows_and_reference_links():
    claims = workbook_rows(GOLDEN / "Claims.xlsx", "Claims")[1:]
    policies = workbook_rows(GOLDEN / "Policies.xlsx", "Policies")[1:]
    assert all(row[4:8] == (*PERIOD, VALUATION, "CAD") for row in claims)
    assert [(*row[:4], *row[8:]) for row in claims] == [
        ("C001", "P001", "2024-12-31", "2025-01-02", 100, 200, "open"),
        ("C002", "P001", "2025-01-01", "2025-01-01", 150, 100, "open"),
        ("C003", "P002", "2025-01-20", "2025-01-21", 250, 0, "closed"),
        ("C004", "P004", "2024-12-20", "2024-12-21", 50, 0, "closed"),
    ]
    assert len({row[0] for row in claims}) == EXPECTED["count_controls"]["claim_count"]
    assert set(EXPECTED["claim_links"]) == {row[0] for row in claims}
    for claim_id, policy_id, loss_date, reported_date, *_ in claims:
        assert loss_date <= reported_date <= VALUATION
        covered_terms = [
            [candidate_id, term_id]
            for candidate_id, term_id, start, end, *_ in policies
            if candidate_id == policy_id and start <= loss_date < end
        ]
        assert covered_terms == [EXPECTED["claim_links"][claim_id]]
    assert {row[0] for row in policies} - {row[1] for row in claims} == {"P003"}

    paid_cents = sum(Decimal(str(row[8])) for row in claims) * 100
    reserve_cents = sum(Decimal(str(row[9])) for row in claims) * 100
    expected = EXPECTED["financial_controls_cents"]
    assert paid_cents == expected["paid_loss_to_date"]
    assert reserve_cents == expected["case_reserve"]
    assert paid_cents + reserve_cents == expected["reported_incurred_loss"]


def test_control_rows():
    rows = workbook_rows(GOLDEN / "Controls.xlsx", "Controls")[1:]
    assert all(row[:3] == (*PERIOD, "CAD") for row in rows)
    assert all(row[8] == "REFERENCE.md#independent-controls" for row in rows)
    assert [row[3:8] for row in rows] == [
        ("earned_premium", "period_total", None, 450, None),
        ("paid_loss_to_date", "cumulative_at_valuation", VALUATION, 550, None),
        ("case_reserve", "balance_at_valuation", VALUATION, 300, None),
        ("reported_incurred_loss", "cumulative_at_valuation", VALUATION, 850, None),
        ("policy_term_count", "reporting_population", None, None, 5),
        ("claim_count", "population_at_valuation", VALUATION, None, 4),
    ]
    assert all(type(row[7]) is int for row in rows if row[7] is not None)
    assert {
        row[3]: Decimal(str(row[6])) * 100 for row in rows if row[6] is not None
    } == EXPECTED["financial_controls_cents"]
    assert {row[3]: row[7] for row in rows if row[7] is not None} == EXPECTED["count_controls"]
    assert (
        EXPECTED["portfolio"], EXPECTED["period_start"], EXPECTED["period_end"],
        EXPECTED["valuation_date"], EXPECTED["currency"], EXPECTED["tolerance_cents"],
    ) == ("DEMO_AUTO", *PERIOD, VALUATION, "CAD", 0)


def test_generator_regenerates_cells_and_preserves_existing_files(tmp_path):
    command = [sys.executable, str(ROOT / "scripts" / "generate_fixtures.py"), str(tmp_path)]
    reference_path = GOLDEN / "expected.json"
    reference_bytes = reference_path.read_bytes()
    subprocess.run(command, check=True, capture_output=True, text=True)

    regenerated = {}
    for directory in (ROOT / "templates", GOLDEN):
        for role in SCHEMA:
            original = directory / f"{role}.xlsx"
            generated = tmp_path / original.relative_to(ROOT)
            assert workbook_rows(generated, role) == workbook_rows(original, role)
            regenerated[generated] = generated.read_bytes()

    rejected = subprocess.run(command, capture_output=True, text=True)
    assert rejected.returncode == 2
    assert "already exists" in rejected.stderr
    assert all(path.read_bytes() == contents for path, contents in regenerated.items())
    assert reference_path.read_bytes() == reference_bytes
