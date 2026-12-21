"""Application checks run the CLI and inspect its published workbook."""

import json
import shutil
import subprocess
import sys
from contextlib import closing
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

import pytest
from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
GOLDEN = json.loads((FIXTURES / "golden" / "expected.json").read_text(encoding="utf-8"))
PHASE1C = json.loads((FIXTURES / "phase1c" / "reference_v1.json").read_text(encoding="utf-8"))
ROLES = ("Policies", "Claims", "Controls")
REFERENCE_CASES = (
    ("golden", 0, []),
    ("development/B01", 2, [("VAL001", "blocking", "Policies", 4, "earned_premium")]),
    ("development/B02", 2, [
        ("VAL008", "blocking", "Claims", 2, "claim_id"),
        ("VAL008", "blocking", "Claims", 6, "claim_id"),
    ]),
    ("development/B03", 2, [("LNK001", "blocking", "Claims", 4, "policy_id")]),
    ("development/B06", 2, [("LNK001", "blocking", "Claims", 5, "loss_date")]),
    ("phase1c/acceptance/C01", 0, []),
    ("phase1c/acceptance/C02", 0, []),
    ("phase1c/acceptance/C03", 1, [("REV001", "review", "Policies", 4, "earned_premium")]),
)


def report_rows(path):
    with closing(load_workbook(path, data_only=False)) as workbook:
        result = {}
        for sheet in workbook:
            rows = list(sheet.values)
            result[sheet.title] = [dict(zip(rows[0], row, strict=True)) for row in rows[1:]]
            assert all(cell.data_type != "f" for row in sheet for cell in row)
        return result


def run_cli(directory, output, extra=(), code_root=ROOT):
    paths = [directory / f"{role}.xlsx" for role in ROLES]
    original = {path: sha256(path.read_bytes()).hexdigest() for path in paths if path.exists()}
    command = [sys.executable, "-m", "src.actucheck"]
    for role, path in zip(ROLES, paths, strict=True):
        command.extend([f"--{role.lower()}", str(path), f"--{role.lower()}-sheet", role])
    command.extend([
        "--portfolio", "TEST_AUTO", "--month", "2025-01", "--output-dir", str(output), *extra,
    ])
    completed = subprocess.run(command, cwd=code_root, capture_output=True, text=True)
    assert {path: sha256(path.read_bytes()).hexdigest() for path in original} == original
    return completed


def copied_golden(tmp_path):
    directory = tmp_path / "inputs"
    directory.mkdir()
    for role in ROLES:
        shutil.copyfile(FIXTURES / "golden" / f"{role}.xlsx", directory / f"{role}.xlsx")
    return directory


def edit_cell(directory, role, address, value, literal=False):
    path = directory / f"{role}.xlsx"
    with closing(load_workbook(path)) as workbook:
        workbook[role][address] = value
        if literal:
            workbook[role][address].data_type = "s"
        workbook.save(path)


def edit_sheet_xml(path, edit):
    with ZipFile(path) as archive:
        members = {item.filename: archive.read(item.filename) for item in archive.infolist()}
    worksheet = ElementTree.fromstring(members["xl/worksheets/sheet1.xml"])
    edit(worksheet)
    members["xl/worksheets/sheet1.xml"] = ElementTree.tostring(worksheet)
    with ZipFile(path, "w") as archive:
        for name, content in members.items():
            archive.writestr(name, content)


@pytest.mark.parametrize("relative,exit_code,expected_findings", REFERENCE_CASES)
def test_fixed_reference_cases_through_cli(tmp_path, relative, exit_code, expected_findings):
    directory = FIXTURES / relative
    output = tmp_path / "run"
    completed = run_cli(directory, output)
    assert completed.returncode == exit_code, completed.stderr
    report = report_rows(output / "Exception_Report.xlsx")
    assert [
        (row["rule_id"], row["severity"], row["workbook_role"], row["excel_row"], row["field"])
        for row in report["Findings"]
    ] == expected_findings
    for row in report["Findings"]:
        path = directory / f"{row['workbook_role']}.xlsx"
        assert row["sha256"] == sha256(path.read_bytes()).hexdigest()
        assert row["workbook"] == str(path.resolve())
        assert row["worksheet"] == row["workbook_role"]
        assert row["explanation"]
    for row in report["Inputs"]:
        path = directory / f"{row['workbook_role']}.xlsx"
        assert row["sha256"] == sha256(path.read_bytes()).hexdigest()
    expected_links = GOLDEN["claim_links"]
    if relative.startswith("phase1c"):
        expected_links = {
            claim_id: item["policy_key"]
            for claim_id, item in PHASE1C["acceptance_expected_inventory"]["claim_links"].items()
        }
    for row in report["Claim_Links"]:
        invalid_duplicate = relative.endswith("B02") and row["claim_id"] == "C001"
        missing_link = (
            relative.endswith("B03") and row["claim_id"] == "C003"
            or relative.endswith("B06") and row["claim_id"] == "C004"
        )
        expected_status = "matched"
        if invalid_duplicate:
            expected_status = "invalid"
        if missing_link:
            expected_status = "missing"
        assert row["link_status"] == expected_status
        if expected_status == "matched":
            assert [row["policy_id"], row["term_id"]] == expected_links[row["claim_id"]]
            assert row["policy_sha256"] == sha256((directory / "Policies.xlsx").read_bytes()).hexdigest()
    expected_rows = 5 if relative.endswith("B02") else len(expected_links)
    assert len(report["Claim_Links"]) == expected_rows
    if relative.endswith("B02"):
        for finding in report["Findings"]:
            assert [source["row"] for source in json.loads(finding["related_sources"])] == [2, 6]
    if relative == "golden":
        assert [(row["claim_id"], row["policy_row"]) for row in report["Claim_Links"]] == [
            ("C001", 2), ("C002", 3), ("C003", 4), ("C004", 6),
        ]
    evidence = json.loads((output / "evidence.json").read_text(encoding="utf-8"))
    assert evidence["money_unit"] == "integer CAD cents in parsed records"
    assert all("reconciliation" not in key for key in evidence["run"])


def test_larger_development_portfolio_uses_fixed_links(tmp_path):
    directory = FIXTURES / "phase1c" / "development"
    output = tmp_path / "run"
    completed = run_cli(directory, output, extra=("--portfolio", "DEV_AUTO_1C"))
    assert completed.returncode == 1
    report = report_rows(output / "Exception_Report.xlsx")
    assert [(row["rule_id"], row["excel_row"]) for row in report["Findings"]] == [("REV001", 4)]
    expected = PHASE1C["development_expected"]["claim_links"]
    assert len(report["Claim_Links"]) == len(expected)
    for row in report["Claim_Links"]:
        assert row["link_status"] == "matched"
        assert [row["policy_id"], row["term_id"]] == expected[row["claim_id"]]["policy_key"]
        assert row["policy_row"] == expected[row["claim_id"]]["policy_row"]


@pytest.mark.parametrize("relative", (
    "development/B04", "development/B05", "development/I01",
    "phase1c/acceptance/C04", "phase1c/acceptance/C05",
))
def test_phase3_comparisons_are_deferred(tmp_path, relative):
    output = tmp_path / "run"
    completed = run_cli(FIXTURES / relative, output)
    assert completed.returncode == 0
    assert report_rows(output / "Exception_Report.xlsx")["Findings"] == []


@pytest.mark.parametrize("failure,rule_id", (
    ("missing_sheet", "INT003"),
    ("missing_header", "INT004"),
    ("duplicate_header", "INT005"),
    ("unreadable", "INT001"),
    ("missing_file", "INT001"),
))
def test_structural_failures_still_publish_a_report(tmp_path, failure, rule_id):
    directory = copied_golden(tmp_path)
    extra = ()
    if failure == "missing_sheet":
        extra = ("--policies-sheet", "Absent")
    elif failure == "missing_header":
        edit_cell(directory, "Policies", "H1", None)
    elif failure == "duplicate_header":
        edit_cell(directory, "Policies", "I1", "policy_id")
    elif failure == "unreadable":
        (directory / "Policies.xlsx").write_bytes(b"This is not an XLSX archive.")
    elif failure == "missing_file":
        (directory / "Policies.xlsx").unlink()
    output = tmp_path / "run"
    completed = run_cli(directory, output, extra)
    assert completed.returncode == 2
    report = report_rows(output / "Exception_Report.xlsx")
    assert rule_id in {row["rule_id"] for row in report["Findings"]}
    assert len(report["Claim_Links"]) == 4
    assert all(row["link_status"] == "invalid" for row in report["Claim_Links"])
    assert (output / "evidence.json").is_file()
    if failure == "duplicate_header":
        duplicate_columns = [
            row["excel_column"] for row in report["Findings"] if row["rule_id"] == "INT005"
        ]
        assert duplicate_columns == [1, 9]


@pytest.mark.parametrize("role,address,value,rule_id", (
    ("Policies", "A3", 1, "VAL003"),
    ("Policies", "H3", 1.001, "VAL003"),
    ("Policies", "I3", 0.1234567, "VAL003"),
    ("Policies", "E3", "2024-12-01", "VAL005"),
    ("Policies", "D3", "2025-01-01", "VAL007"),
    ("Claims", "G2", "2025-01-30", "VAL006"),
    ("Claims", "K2", "unknown", "VAL004"),
    ("Claims", "H2", "USD", "VAL004"),
    ("Claims", "D2", "2024-12-30", "VAL007"),
    ("Controls", "E2", "balance_at_valuation", "CTL002"),
    ("Controls", "H2", 5, "CTL001"),
    ("Controls", "G6", 5, "CTL001"),
    ("Controls", "H6", 2.5, "VAL003"),
    ("Controls", "H6", True, "VAL003"),
    ("Controls", "F2", "2025-01-31", "CTL001"),
    ("Controls", "D2", "bogus", "VAL004"),
))
def test_schema_and_control_rules_through_cli(tmp_path, role, address, value, rule_id):
    directory = copied_golden(tmp_path)
    edit_cell(directory, role, address, value)
    output = tmp_path / "run"
    completed = run_cli(directory, output)
    assert completed.returncode == 2
    rows = report_rows(output / "Exception_Report.xlsx")["Findings"]
    assert any(row["rule_id"] == rule_id and row["workbook_role"] == role for row in rows)


def test_formula_cells_are_invalid_and_exported_as_inert_text(tmp_path):
    directory = copied_golden(tmp_path)
    edit_cell(directory, "Policies", "H3", "=50+50")
    output = tmp_path / "run"
    assert run_cli(directory, output).returncode == 2
    report = report_rows(output / "Exception_Report.xlsx")
    assert [(row["rule_id"], row["source_value"]) for row in report["Findings"]] == [
        ("VAL002", "=50+50"),
    ]
    assert all(row["link_status"] == "matched" for row in report["Claim_Links"])
    with closing(load_workbook(output / "Exception_Report.xlsx", data_only=False)) as workbook:
        assert workbook["Findings"]["J2"].data_type == "s"
        assert workbook["Findings"]["J2"].value == "=50+50"
    evidence = json.loads((output / "evidence.json").read_text(encoding="utf-8"))
    policy = next(row for row in evidence["records"] if row["source"]["role"] == "Policies" and row["source"]["row"] == 3)
    assert policy["raw"]["earned_premium"] == "=50+50"
    assert "earned_premium" not in policy["values"]


def test_formula_like_identifier_is_preserved_in_report_evidence(tmp_path):
    directory = copied_golden(tmp_path)
    edit_cell(directory, "Claims", "B4", "=MISSING", literal=True)
    output = tmp_path / "run"
    assert run_cli(directory, output).returncode == 2
    report = report_rows(output / "Exception_Report.xlsx")
    assert [(row["rule_id"], row["source_value"]) for row in report["Findings"]] == [("LNK001", "=MISSING")]
    with closing(load_workbook(output / "Exception_Report.xlsx", data_only=False)) as workbook:
        assert workbook["Findings"]["J2"].data_type == "s"
        assert workbook["Claim_Links"]["B4"].data_type == "s"


def test_excel_dates_text_identifiers_and_exact_cent_parsing(tmp_path):
    directory = copied_golden(tmp_path)
    edit_cell(directory, "Policies", "C3", datetime(2025, 1, 1))
    edit_cell(directory, "Policies", "H3", "+100.00")
    edit_cell(directory, "Policies", "A4", "0002")
    edit_cell(directory, "Claims", "B4", "0002")
    output = tmp_path / "run"
    assert run_cli(directory, output).returncode == 0
    report = report_rows(output / "Exception_Report.xlsx")
    assert report["Findings"] == []
    assert report["Claim_Links"][2]["policy_id"] == "0002"
    evidence = json.loads((output / "evidence.json").read_text(encoding="utf-8"))
    policy = next(row for row in evidence["records"] if row["source"]["role"] == "Policies" and row["source"]["row"] == 3)
    assert policy["values"]["earned_premium"] == 10000
    assert type(policy["values"]["earned_premium"]) is int


@pytest.mark.parametrize("literal,exit_code,expected_cents", (
    ("0.100000000000000001", 2, None),
    ("1234567890123456.78", 0, 123456789012345678),
))
def test_stored_numeric_precision_is_preserved(tmp_path, literal, exit_code, expected_cents):
    directory = copied_golden(tmp_path)
    path = directory / "Policies.xlsx"
    namespace = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

    def replace_number(worksheet):
        target = next(cell for cell in worksheet.iter(namespace + "c") if cell.attrib["r"] == "H3")
        target.find(namespace + "v").text = literal

    edit_sheet_xml(path, replace_number)
    output = tmp_path / "run"
    assert run_cli(directory, output).returncode == exit_code
    evidence = json.loads((output / "evidence.json").read_text(encoding="utf-8"))
    policy = next(row for row in evidence["records"] if row["source"]["role"] == "Policies" and row["source"]["row"] == 3)
    assert policy["raw"]["earned_premium"] == literal
    if expected_cents is None:
        assert "earned_premium" not in policy["values"]
        assert report_rows(output / "Exception_Report.xlsx")["Findings"][0]["rule_id"] == "VAL003"
    else:
        assert policy["values"]["earned_premium"] == expected_cents


@pytest.mark.parametrize("role,address", (("Policies", "H3"), ("Controls", "H6")))
def test_date_cells_are_not_monetary_amounts_or_counts(tmp_path, role, address):
    directory = copied_golden(tmp_path)
    edit_cell(directory, role, address, datetime(2025, 1, 1))
    output = tmp_path / "run"
    assert run_cli(directory, output).returncode == 2
    rows = report_rows(output / "Exception_Report.xlsx")["Findings"]
    assert any(row["rule_id"] == "VAL003" and row["workbook_role"] == role for row in rows)


def test_stale_sheet_dimensions_do_not_hide_actual_records(tmp_path):
    directory = copied_golden(tmp_path)
    namespace = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

    def reduce_dimension(worksheet):
        worksheet.find(namespace + "dimension").set("ref", "A1:I1")

    edit_sheet_xml(directory / "Policies.xlsx", reduce_dimension)
    output = tmp_path / "run"
    assert run_cli(directory, output).returncode == 0
    report = report_rows(output / "Exception_Report.xlsx")
    assert report["Findings"] == []
    assert len(report["Claim_Links"]) == 4
    assert all(row["link_status"] == "matched" for row in report["Claim_Links"])


@pytest.mark.parametrize("role,address,value,rule_id", (
    ("Claims", "I2", -1, "REV002"),
    ("Claims", "J2", -1, "REV003"),
    ("Policies", "I3", -0.01, "REV004"),
    ("Claims", "J4", 1, "REV005"),
))
def test_unusual_balances_remain_review_findings(tmp_path, role, address, value, rule_id):
    directory = copied_golden(tmp_path)
    edit_cell(directory, role, address, value)
    output = tmp_path / "run"
    assert run_cli(directory, output).returncode == 1
    report = report_rows(output / "Exception_Report.xlsx")
    assert [(row["rule_id"], row["severity"]) for row in report["Findings"]] == [(rule_id, "review")]


def test_conflicting_claim_duplicates_preserve_both_rows(tmp_path):
    directory = copied_golden(tmp_path)
    path = directory / "Claims.xlsx"
    with closing(load_workbook(path)) as workbook:
        sheet = workbook["Claims"]
        duplicate = [cell.value for cell in sheet[2]]
        duplicate[8] = 101
        sheet.append(duplicate)
        workbook.save(path)
    output = tmp_path / "run"
    assert run_cli(directory, output).returncode == 2
    report = report_rows(output / "Exception_Report.xlsx")
    assert [(row["rule_id"], row["excel_row"]) for row in report["Findings"]] == [("VAL009", 2), ("VAL009", 6)]
    assert len(report["Claim_Links"]) == 5
    evidence = json.loads((output / "evidence.json").read_text(encoding="utf-8"))
    c001 = [row for row in evidence["records"] if row["values"].get("claim_id") == "C001"]
    assert [row["values"]["paid_loss_to_date"] for row in c001] == [10000, 10100]


def test_ambiguous_coverage_retains_all_policy_candidates(tmp_path):
    directory = copied_golden(tmp_path)
    path = directory / "Policies.xlsx"
    with closing(load_workbook(path)) as workbook:
        workbook["Policies"].append([
            "P001", "T03", "2024-01-01", "2026-01-01",
            "2025-01-01", "2025-02-01", "CAD", 0, 0,
        ])
        workbook.save(path)
    output = tmp_path / "run"
    assert run_cli(directory, output).returncode == 2
    report = report_rows(output / "Exception_Report.xlsx")
    ambiguous = [row for row in report["Findings"] if row["rule_id"] == "LNK003"]
    assert [row["excel_row"] for row in ambiguous] == [2, 3]
    assert [source["row"] for source in json.loads(ambiguous[0]["related_sources"])] == [2, 7]
    assert [row["link_status"] for row in report["Claim_Links"]] == ["ambiguous", "ambiguous", "matched", "matched"]


def test_invalid_policy_coverage_is_reported_with_source_evidence(tmp_path):
    directory = copied_golden(tmp_path)
    edit_cell(directory, "Policies", "D2", "invalid date")
    output = tmp_path / "run"
    assert run_cli(directory, output).returncode == 2
    report = report_rows(output / "Exception_Report.xlsx")
    invalid = [row for row in report["Findings"] if row["rule_id"] == "LNK002"]
    assert [row["excel_row"] for row in invalid] == [2, 3]
    assert [source["row"] for source in json.loads(invalid[0]["related_sources"])] == [2, 3]


def test_only_selected_sheet_and_canonical_fields_are_processed(tmp_path):
    directory = copied_golden(tmp_path)
    path = directory / "Policies.xlsx"
    with closing(load_workbook(path)) as workbook:
        sheet = workbook["Policies"]
        sheet["J1"] = "unused"
        sheet["J2"] = "=1+1"
        workbook.create_sheet("Ignored")["A1"] = "=1/0"
        sheet.title = "Selected policies"
        workbook.save(path)
    output = tmp_path / "run"
    assert run_cli(directory, output, extra=("--policies-sheet", "Selected policies")).returncode == 0
    report = report_rows(output / "Exception_Report.xlsx")
    assert [(row["rule_id"], row["severity"]) for row in report["Findings"]] == [("INT007", "informational")]
    evidence = json.loads((output / "evidence.json").read_text(encoding="utf-8"))
    assert all("unused" not in row["raw"] for row in evidence["records"])


def test_repeated_runs_have_identical_normalized_evidence_and_protect_old_output(tmp_path):
    directory = FIXTURES / "development" / "B02"
    first, second = tmp_path / "first", tmp_path / "second"
    assert run_cli(directory, first).returncode == 2
    assert run_cli(directory, second).returncode == 2
    assert report_rows(first / "Exception_Report.xlsx") == report_rows(second / "Exception_Report.xlsx")
    assert (first / "evidence.json").read_bytes() == (second / "evidence.json").read_bytes()
    old = (first / "Exception_Report.xlsx").read_bytes()
    assert run_cli(directory, first).returncode == 3
    assert (first / "Exception_Report.xlsx").read_bytes() == old
    assert not (first / ".actucheck.lock").exists()


def test_invalid_command_arguments_exit_before_intake(tmp_path):
    output = tmp_path / "run"
    completed = run_cli(FIXTURES / "golden", output, extra=("--month", "January"))
    assert completed.returncode == 3
    assert not output.exists()


@pytest.mark.parametrize("relative,claim_id,expected_status,replacement", (
    ("phase1c/acceptance/C01", "AC001", "matched",
     'term.values["coverage_start"] < loss_date < term.values["coverage_end"]'),
    ("development/B06", "C004", "missing",
     'term.values["coverage_start"] <= loss_date <= term.values["coverage_end"]'),
))
def test_selected_coverage_mutations_fail_reference_oracles(
    tmp_path, relative, claim_id, expected_status, replacement,
):
    def check_reference(output):
        links = report_rows(output / "Exception_Report.xlsx")["Claim_Links"]
        assert next(row["link_status"] for row in links if row["claim_id"] == claim_id) == expected_status

    directory = FIXTURES / relative
    baseline = tmp_path / "baseline"
    assert run_cli(directory, baseline).returncode in (0, 2)
    check_reference(baseline)
    code_root = tmp_path / "mutant"
    package = code_root / "src" / "actucheck"
    shutil.copytree(ROOT / "src" / "actucheck", package, ignore=shutil.ignore_patterns("__pycache__"))
    linkage = package / "linkage.py"
    original = linkage.read_text(encoding="utf-8")
    condition = 'term.values["coverage_start"] <= loss_date < term.values["coverage_end"]'
    assert original.count(condition) == 1
    linkage.write_text(original.replace(condition, replacement), encoding="utf-8")
    output = tmp_path / "mutated-output"
    assert run_cli(directory, output, code_root=code_root).returncode in (0, 2)
    with pytest.raises(AssertionError):
        check_reference(output)
