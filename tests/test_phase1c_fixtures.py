"""Inspect Phase 1C fixtures against prewritten candidate reference v1."""

import json
import subprocess
import sys
from datetime import date, timedelta
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

import pytest

from test_development_fixtures import GOLDEN_HASHES, workbook_cells
from test_fixture_integrity import SCHEMA


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "phase1c"
REFERENCE = json.loads((FIXTURES / "reference_v1.json").read_text(encoding="utf-8"))
CASES = {case["case_id"]: case for case in REFERENCE["acceptance_cases"]}
CASE_IDS = ("C01", "C02", "C03", "C04", "C05")
ROLES = ("Policies", "Claims", "Controls")
SOURCE_DATASETS = (
    ("development", "development_source", "development_expected", (297500, 190000, 105000, 295000), 24, 16),
    ("acceptance/base", "acceptance_source", "acceptance_expected_inventory", (45000, 30000, 5000, 35000), 4, 3),
)
METRICS = ("earned_premium", "paid_loss_to_date", "case_reserve", "reported_incurred_loss")
# Fixed changes from the designed cases, independent of generator output.
EDITS = {
    "C01": [("Claims", 2, 3, "2025-01-15", "2025-01-01")],
    "C02": [
        ("Claims", 3, 3, "2025-01-20", "2025-01-31"),
        ("Claims", 3, 4, "2025-01-21", "2025-01-31"),
    ],
    "C03": [("Policies", 4, 8, 0, -25), ("Controls", 2, 7, 450, 425)],
    "C04": [],
    "C05": [("Claims", 3, 1, "AC002", "AC999")],
}
STATUSES = {
    "C01": ("matched", "matched", "matched", "matched", "matched", "matched"),
    "C02": ("matched", "matched", "matched", "matched", "matched", "matched"),
    "C03": ("matched", "matched", "matched", "matched", "matched", "matched"),
    "C04": ("matched", "indeterminate", "indeterminate", "indeterminate", "matched", "variance"),
    "C05": ("matched", "indeterminate", "indeterminate", "indeterminate", "matched", "indeterminate"),
}
FINDINGS = {
    "C01": [],
    "C02": [],
    "C03": [("signed_premium_adjustment", "review", [("C03", "Policies.xlsx", 4, "earned_premium")])],
    "C04": [
        ("claim_count_variance", "blocking", [("C04", "Controls.xlsx", 7, "expected_count")]),
        ("missing_expected_claim_id", "blocking", [("acceptance_base", "Claims.xlsx", 4, "claim_id")]),
    ],
    "C05": [
        ("missing_expected_claim_id", "blocking", [("acceptance_base", "Claims.xlsx", 3, "claim_id")]),
        ("unexpected_claim_id", "blocking", [("C05", "Claims.xlsx", 3, "claim_id")]),
    ],
}


def values(path, role):
    return [[cell[0] for cell in row] for row in workbook_cells(path, role)]


@pytest.mark.parametrize("directory,source_key,expected_key,money,terms,claims", SOURCE_DATASETS)
def test_source_workbook_records(directory, source_key, expected_key, money, terms, claims):
    source = REFERENCE[source_key]
    expected = REFERENCE[expected_key]
    for role, input_key, field_key in (
        ("Policies", "policies", "policy_fields"), ("Claims", "claims", "claim_fields"),
    ):
        rows = values(FIXTURES / directory / f"{role}.xlsx", role)
        assert rows[0] == SCHEMA[role][0].split()
        assert len(rows[1:]) == len(source[input_key])
        for row, original in zip(rows[1:], source[input_key], strict=True):
            record = dict(zip(rows[0], row, strict=True))
            original = dict(zip(REFERENCE["conventions"][field_key], original, strict=True))
            for field in original:
                value = original[field]
                if field.endswith("_cents"):
                    assert Decimal(str(record[field.removesuffix("_cents")])) == Decimal(value) / 100
                elif field == "earned_exposure_vehicle_years":
                    assert Decimal(str(record["earned_exposure"])) == Decimal(value)
                else:
                    assert record[field] == value
            assert record["period_start"] == "2025-01-01"
            assert record["period_end"] == "2025-02-01"
            assert record["currency"] == "CAD"
            if role == "Claims":
                assert record["valuation_date"] == "2025-01-31"

    controls = values(FIXTURES / directory / "Controls.xlsx", "Controls")
    assert controls[0] == SCHEMA["Controls"][0].split()
    assert len(controls[1:]) == 6
    assert [row[3] for row in controls[1:5]] == list(METRICS)
    assert tuple(Decimal(str(row[6])) * 100 for row in controls[1:5]) == money
    assert [row[7] for row in controls[5:]] == [terms, claims]
    assert all(type(row[7]) is int and row[6] is None for row in controls[5:])
    assert all(row[7] is None for row in controls[1:5])
    assert [row[4] for row in controls[1:]] == [
        "period_total", "cumulative_at_valuation", "balance_at_valuation",
        "cumulative_at_valuation", "reporting_population", "population_at_valuation",
    ]
    assert all(row[:3] == ["2025-01-01", "2025-02-01", "CAD"] for row in controls[1:])
    assert [row[5] for row in controls[1:]] == [
        None, "2025-01-31", "2025-01-31", "2025-01-31", None, "2025-01-31",
    ]
    source_ref = (
        "../REFERENCE_v1.md#development-reference" if directory == "development"
        else "../../REFERENCE_v1.md#acceptance-reference"
    )
    assert all(row[8] == source_ref for row in controls[1:])
    assert expected["financial_controls_cents"] == dict(zip(METRICS, money, strict=True))
    assert expected["count_controls"] == {"policy_term_count": terms, "claim_count": claims}


@pytest.mark.parametrize("directory,source_key,expected_key,money,terms,claim_count", SOURCE_DATASETS)
def test_source_independent_arithmetic_inventories_and_links(
    directory, source_key, expected_key, money, terms, claim_count,
):
    expected = REFERENCE[expected_key]
    policies = values(FIXTURES / directory / "Policies.xlsx", "Policies")[1:]
    claims = values(FIXTURES / directory / "Claims.xlsx", "Claims")[1:]
    assert [row[:2] for row in policies] == expected["policy_term_keys"]
    assert [row[0] for row in claims] == expected["claim_ids"]
    assert len({tuple(row[:2]) for row in policies}) == terms
    assert len({row[0] for row in claims}) == claim_count
    assert len({row[0] for row in policies}) == expected["counts"]["distinct_policy_count"]
    assert sum(Decimal(str(row[8])) for row in policies) == Decimal(expected["earned_exposure_vehicle_years"])
    premium = sum(Decimal(str(row[7])) for row in policies) * 100
    paid = sum(Decimal(str(row[8])) for row in claims) * 100
    reserve = sum(Decimal(str(row[9])) for row in claims) * 100
    assert (premium, paid, reserve, paid + reserve) == money
    for claim_id, link in expected["claim_links"].items():
        claim = claims[link["claim_row"] - 2]
        assert claim[0] == claim_id
        assert policies[link["policy_row"] - 2][:2] == link["policy_key"]
        covered = [
            row[:2] for row in policies
            if row[0] == claim[1] and row[2] <= claim[2] < row[3]
        ]
        assert covered == [link["policy_key"]]
        assert claim[2] <= claim[3] <= claim[6]
    assert set(expected["reconciliation_statuses"].values()) == {"matched"}
    if directory == "development":
        assert expected["counts"] == {"policy_term_count": 24, "distinct_policy_count": 20, "claim_count": 16}
        assert [(item["label"], item["severity"], item["row"], item["field"]) for item in expected["findings"]] == [
            ("signed_premium_adjustment", "review", 4, "earned_premium"),
        ]
    else:
        assert expected["findings"] == []


@pytest.mark.parametrize("case_id", CASE_IDS)
def test_exact_candidate_changes_and_unaffected_cells(case_id):
    for role in ROLES:
        base_path = FIXTURES / "acceptance" / "base" / f"{role}.xlsx"
        case_path = FIXTURES / "acceptance" / case_id / f"{role}.xlsx"
        expected = workbook_cells(base_path, role)
        changed = False
        for edit_role, row, column, original, replacement in EDITS[case_id]:
            if edit_role == role:
                cell = expected[row - 1][column - 1]
                assert cell[0] == original
                expected[row - 1][column - 1] = (replacement, cell[1], cell[2])
                changed = True
        if case_id == "C04" and role == "Claims":
            expected.pop(3)
            changed = True
        assert workbook_cells(case_path, role) == expected
        if not changed:
            assert case_path.read_bytes() == base_path.read_bytes()


@pytest.mark.parametrize("case_id", CASE_IDS)
def test_reference_changes_match_the_candidate_design(case_id):
    changes = []
    for role, row, column, original, replacement in EDITS[case_id]:
        header = values(FIXTURES / "acceptance" / "base" / f"{role}.xlsx", role)[0][column - 1]
        changes.append({
            "operation": "set_cell", "workbook": f"{role}.xlsx", "sheet": role,
            "source_row": row, "row": row, "field": header,
            "original_value": original, "replacement_value": replacement,
        })
    if case_id == "C04":
        rows = values(FIXTURES / "acceptance" / "base" / "Claims.xlsx", "Claims")
        changes.append({
            "operation": "remove_row", "workbook": "Claims.xlsx", "sheet": "Claims",
            "source_row": 4, "row": 4, "field": "*",
            "original_value": dict(zip(rows[0], rows[3], strict=True)), "replacement_value": None,
        })
    assert CASES[case_id]["changes"] == changes


@pytest.mark.parametrize("case_id", CASE_IDS)
def test_candidate_identifiers_counts_diagnostics_and_controls(case_id):
    expected = CASES[case_id]
    directory = FIXTURES / "acceptance" / case_id
    policies = values(directory / "Policies.xlsx", "Policies")[1:]
    claims = values(directory / "Claims.xlsx", "Claims")[1:]
    controls = values(directory / "Controls.xlsx", "Controls")[1:]
    ids = [row[0] for row in claims]
    assert ids == expected["observed_claim_ids"]
    assert set(REFERENCE["acceptance_expected_inventory"]["claim_ids"]) == {"AC001", "AC002", "AC003"}
    assert sorted({"AC001", "AC002", "AC003"} - set(ids)) == expected["missing_claim_ids"]
    assert sorted(set(ids) - {"AC001", "AC002", "AC003"}) == expected["unexpected_claim_ids"]
    count = 2 if case_id == "C04" else 3
    assert len(claims) == len(set(ids)) == count
    assert len(policies) == len({tuple(row[:2]) for row in policies}) == 4
    assert expected["observed_counts"] == {"policy_term_count": 4, "claim_count": count}
    assert expected["raw_count_variances"] == {"policy_term_count": 0, "claim_count": count - 3}
    assert expected["count_controls"] == {"policy_term_count": 4, "claim_count": 3}
    assert [row[7] for row in controls[4:]] == [4, 3]
    premium = sum(Decimal(str(row[7])) for row in policies) * 100
    paid = sum(Decimal(str(row[8])) for row in claims) * 100
    reserve = sum(Decimal(str(row[9])) for row in claims) * 100
    money = (42500 if case_id == "C03" else 45000, 30000, 5000, 35000)
    assert (premium, paid, reserve, paid + reserve) == money
    assert expected["raw_financial_totals_cents"] == dict(zip(METRICS, money, strict=True))
    assert expected["financial_controls_cents"] == dict(zip(METRICS, money, strict=True))
    assert tuple(Decimal(str(row[6])) * 100 for row in controls[:4]) == money
    for claim in claims:
        matches = [row[:2] for row in policies if row[0] == claim[1] and row[2] <= claim[2] < row[3]]
        assert matches == [expected["observed_claim_links"][claim[0]]]
    assert set(expected["observed_claim_links"]) == set(ids)


@pytest.mark.parametrize("case_id", CASE_IDS)
def test_fixed_findings_and_reconciliation_statuses(case_id):
    case = CASES[case_id]
    metrics = (*METRICS, "policy_term_count", "claim_count")
    assert case["reconciliation_statuses"] == dict(zip(metrics, STATUSES[case_id], strict=True))
    assert case["claim_identifier_set_status"] == ("variance" if case_id in ("C04", "C05") else "matched")
    findings = [
        (item["label"], item["severity"], [
            (entry["dataset"], entry["workbook"], entry["row"], entry["field"])
            for entry in item["evidence"]
        ]) for item in case["findings"]
    ]
    assert findings == FINDINGS[case_id]


def test_valid_boundary_and_signed_adjustment_cells():
    start_claim = values(FIXTURES / "acceptance" / "C01" / "Claims.xlsx", "Claims")[1]
    start_policy = values(FIXTURES / "acceptance" / "C01" / "Policies.xlsx", "Policies")[1]
    assert start_claim[2] == start_policy[2] == "2025-01-01"
    end_claim = values(FIXTURES / "acceptance" / "C02" / "Claims.xlsx", "Claims")[2]
    end_policy = values(FIXTURES / "acceptance" / "C02" / "Policies.xlsx", "Policies")[2]
    assert date.fromisoformat(end_claim[2]) == date.fromisoformat(end_policy[3]) - timedelta(days=1)
    assert end_claim[2] == end_claim[3] == "2025-01-31"
    adjustment = values(FIXTURES / "acceptance" / "C03" / "Policies.xlsx", "Policies")[3]
    assert adjustment[:2] == ["AP003", "T01"]
    assert adjustment[3:6] == ["2025-01-01", "2025-01-01", "2025-02-01"]
    assert adjustment[7:] == [-25, 0]


def test_candidate_review_status_and_fixed_scope():
    assert REFERENCE["reference_id"] == "ACTUCHECK-PHASE1C-v1"
    assert REFERENCE["version"] == 1
    assert REFERENCE["authorization_date"] == "2026-12-21"
    assert REFERENCE["review"] == {
        "status": "pending_owner_independent_review", "reviewer": None,
        "reviewed_at": None, "decision": None,
    }
    assert tuple(CASES) == CASE_IDS
    assert all(case["review_status"] == "pending_owner_independent_review" for case in CASES.values())
    assert REFERENCE["scope"] == {
        "period_start": "2025-01-01", "period_end": "2025-02-01",
        "valuation_date": "2025-01-31", "currency": "CAD", "tolerance_cents": 0,
    }
    assert REFERENCE["development_source"]["portfolio"] == "DEV_AUTO_1C"
    assert REFERENCE["acceptance_source"]["portfolio"] == "ACCEPT_AUTO_1C"


@pytest.mark.parametrize("filename,expected_hash", GOLDEN_HASHES.items())
def test_original_golden_hashes_remain_fixed(filename, expected_hash):
    assert sha256((ROOT / "tests" / "fixtures" / "golden" / filename).read_bytes()).hexdigest() == expected_hash


def test_workbook_provenance():
    manifest = json.loads((FIXTURES / "workbook_manifest_v1.json").read_text(encoding="utf-8"))
    assert manifest["reference_id"] == REFERENCE["reference_id"]
    assert manifest["review_status"] == "pending_owner_independent_review"
    expected_paths = {
        f"{directory}/{role}.xlsx"
        for directory in ("development", "acceptance/base", *(f"acceptance/{item}" for item in CASE_IDS))
        for role in ROLES
    }
    assert len(manifest["workbooks"]) == 21
    assert {item["path"] for item in manifest["workbooks"]} == expected_paths
    for item in manifest["workbooks"]:
        path = FIXTURES / item["path"]
        assert item["sha256"] == sha256(path.read_bytes()).hexdigest()
        assert item["workbook"] == path.name
        assert item["sheet"] == path.stem
        assert item["header_row"] == 1
        assert item["first_data_row"] == 2
        assert item["record_count"] == len(values(path, path.stem)) - 1
        assert item["last_data_row"] == item["record_count"] + 1


def test_regeneration_and_preservation(tmp_path):
    protected_files = [
        *(ROOT / "templates").glob("*.xlsx"),
        *(ROOT / "tests" / "fixtures" / "golden").rglob("*"),
        *(ROOT / "tests" / "fixtures" / "development").rglob("*"),
        FIXTURES / "reference_v1.json", FIXTURES / "REFERENCE_v1.md",
        FIXTURES / "REVIEW_GUIDE.md", FIXTURES / "workbook_manifest_v1.json",
        ROOT / "scripts" / "generate_fixtures.py",
        ROOT / "scripts" / "generate_development_cases.py",
        ROOT / "tests" / "test_fixture_integrity.py",
        ROOT / "tests" / "test_development_fixtures.py",
    ]
    protected = {path: path.read_bytes() for path in protected_files if path.is_file()}
    command = [sys.executable, str(ROOT / "scripts" / "generate_phase1c_fixtures.py"), str(tmp_path)]
    subprocess.run(command, check=True, capture_output=True, text=True)
    manifest = json.loads((tmp_path / "workbook_manifest_v1.json").read_text(encoding="utf-8"))
    generated_bytes = {}
    for item in manifest["workbooks"]:
        path = tmp_path / item["path"]
        assert workbook_cells(path, item["sheet"]) == workbook_cells(FIXTURES / item["path"], item["sheet"])
        assert sha256(path.read_bytes()).hexdigest() == item["sha256"]
        generated_bytes[path] = path.read_bytes()
    generated_bytes[tmp_path / "workbook_manifest_v1.json"] = (tmp_path / "workbook_manifest_v1.json").read_bytes()
    rejected = subprocess.run(command, capture_output=True, text=True)
    assert rejected.returncode == 2
    assert "already exists" in rejected.stderr
    assert all(path.read_bytes() == original for path, original in generated_bytes.items())
    assert all(path.read_bytes() == original for path, original in protected.items())
