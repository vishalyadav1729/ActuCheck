"""Phase 3 acceptance and regression checks inspect actual CLI exports."""

import json
import shutil
from hashlib import sha256

import pytest
from openpyxl import load_workbook

from test_cli import FIXTURES, ROOT, copied_golden, edit_cell, report_rows, run_cli


GOLDEN = json.loads((FIXTURES / "golden" / "expected.json").read_text(encoding="utf-8"))
DEVELOPMENT = json.loads((FIXTURES / "development" / "manifest.json").read_text(encoding="utf-8"))
PHASE1C = json.loads((FIXTURES / "phase1c" / "reference_v1.json").read_text(encoding="utf-8"))
CASES = [("golden", "golden"), *[(f"development/B0{index}", f"B0{index}") for index in range(1, 7)],
         *[(f"phase1c/acceptance/C0{index}", f"C0{index}") for index in range(1, 6)],
         ("development/I01", "I01")]


def write_json(path, document):
    path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    return path


def inventory_document(golden=True):
    expected = GOLDEN if golden else PHASE1C["acceptance_expected_inventory"]
    return {
        "version": 1, "portfolio": "DEMO_AUTO" if golden else "ACCEPT_AUTO_1C",
        "period_start": "2025-01-01", "period_end": "2025-02-01",
        "valuation_date": "2025-01-31", "currency": "CAD",
        "source_ref": "Independent fixed reference inventory",
        "policy_terms": expected["policy_term_keys"],
        "claim_ids": list(expected["claim_links"]),
    }


def run_phase3(directory, output, extra=(), portfolio="DEMO_AUTO", code_root=ROOT):
    return run_cli(directory, output, extra=("--reconcile", "--portfolio", portfolio, *extra), code_root=code_root)


def results(output):
    report = report_rows(output / "Reconciliation_Report.xlsx")
    return (
        {row["metric"]: row for row in report["Financial"]},
        {row["metric"]: row for row in report["Population"]},
    )


def approval_fields():
    return {
        "reviewer": "Synthetic test reviewer", "approved_at": "2026-12-24T12:00:00Z",
        "rationale": "Independently checked synthetic source evidence.",
        "evidence_ref": "Fixed reference and independently specified test action",
    }


def row_values(directory, role, row):
    workbook = load_workbook(directory / f"{role}.xlsx", data_only=False)
    try:
        sheet = workbook[role]
        return dict(zip((cell.value for cell in sheet[1]), (cell.value for cell in sheet[row]), strict=True))
    finally:
        workbook.close()


def cell_action(directory, role="Claims", row=4, field="paid_loss_to_date", original=350, replacement=250):
    return {
        "action_id": "correct-source-cell", "workbook_role": role,
        "input_sha256": sha256((directory / f"{role}.xlsx").read_bytes()).hexdigest(),
        "worksheet": role, "row": row, "field": field,
        "original_value": original, "replacement_value": replacement, **approval_fields(),
    }


@pytest.mark.parametrize("relative,case_id", CASES)
def test_all_fixed_reconciliation_references(tmp_path, relative, case_id):
    output = tmp_path / "run"
    extra = ()
    if case_id.startswith("C"):
        path = write_json(tmp_path / "inventory.json", inventory_document(False))
        extra = ("--expected-inventory", str(path))
    portfolio = "ACCEPT_AUTO_1C" if case_id.startswith("C") else "DEMO_AUTO"
    completed = run_phase3(FIXTURES / relative, output, extra, portfolio)
    assert completed.returncode in (0, 1, 2), completed.stderr
    financial, population = results(output)
    if case_id == "golden":
        expected = {
            metric: {"status": "matched", "amount_cents": amount, "variance_cents": 0}
            for metric, amount in GOLDEN["financial_controls_cents"].items()
        }
        assert [row["claim_id"] for row in report_rows(output / "Exception_Report.xlsx")["Claim_Links"]] == list(GOLDEN["claim_links"])
    elif case_id.startswith("C"):
        reference = next(case for case in PHASE1C["acceptance_cases"] if case["case_id"] == case_id)
        expected = {
            metric: {
                "status": reference["reconciliation_statuses"][metric],
                "amount_cents": amount if reference["reconciliation_statuses"][metric] == "matched" else None,
                "variance_cents": 0 if reference["reconciliation_statuses"][metric] == "matched" else None,
            } for metric, amount in reference["raw_financial_totals_cents"].items()
        }
        assert population["claim_count"]["status"] == reference["reconciliation_statuses"]["claim_count"]
        assert json.loads(population["claim_count"]["missing_ids"]) == reference["missing_claim_ids"]
        assert json.loads(population["claim_count"]["unexpected_ids"]) == reference["unexpected_claim_ids"]
    else:
        reference = next(case for case in DEVELOPMENT["cases"] if case["case_id"] == case_id)
        expected = reference["expected_financial_reconciliation"]
        for metric, control in reference["expected_count_reconciliation"].items():
            assert population[metric]["status"] == control["status"]
            assert population[metric]["verified_count"] == control["count"]
            assert population[metric]["variance"] == control["variance"]
    for metric, item in expected.items():
        actual = financial[metric]
        assert actual["status"] == item["status"]
        assert actual["verified_cents"] == item["amount_cents"]
        assert actual["variance_cents"] == item["variance_cents"]
        assert actual["basis"]
        assert json.loads(actual["control_refs"])
        if actual["status"] == "indeterminate":
            assert json.loads(actual["blockers"])
    assert population["policy_term_count"]["verified_count"] == (4 if case_id.startswith("C") else 5)
    if case_id == "B01":
        assert financial["earned_premium"]["diagnostic_subtotal_cents"] == 30000
    if case_id == "B02":
        assert population["claim_count"]["input_physical_rows"] == 5
        assert population["claim_count"]["observed_distinct_count"] == 4
        assert [financial[name]["diagnostic_subtotal_cents"] for name in ("paid_loss_to_date", "case_reserve", "reported_incurred_loss")] == [65000, 50000, 115000]
    if case_id == "B05":
        assert population["claim_count"]["variance"] == -1
        assert financial["case_reserve"]["diagnostic_subtotal_cents"] == 30000
    if case_id == "C05":
        assert population["claim_count"]["observed_distinct_count"] == 3
        assert population["claim_count"]["raw_count_variance"] == 0
    if case_id == "I01":
        limitations = report_rows(output / "Reconciliation_Report.xlsx")["Limitations"]
        assert any("offsetting" in row["limitation"] for row in limitations)
    receipt = json.loads((output / "run_receipt.json").read_text(encoding="utf-8"))
    assert receipt["processing_status"] == "completed"
    assert receipt["dataset_status"] == "provisional"
    for name, digest in receipt["artifacts"].items():
        assert sha256((output / name).read_bytes()).hexdigest() == digest
    assert set(receipt["artifacts"]) == {
        "Exception_Report.xlsx", "evidence.json", "Cleaned_Policies.xlsx",
        "Cleaned_Claims.xlsx", "Reconciliation_Report.xlsx", "Audit_Trail.xlsx",
    }


@pytest.mark.parametrize("field,address,unaffected,expected", (
    ("paid_loss_to_date", "I2", "case_reserve", 30000),
    ("case_reserve", "J2", "paid_loss_to_date", 55000),
))
def test_component_missingness_does_not_block_an_independent_balance(tmp_path, field, address, unaffected, expected):
    directory = copied_golden(tmp_path)
    edit_cell(directory, "Claims", address, None)
    output = tmp_path / "run"
    assert run_phase3(directory, output).returncode == 2
    financial, population = results(output)
    assert population["claim_count"]["status"] == "matched"
    assert financial[unaffected]["status"] == "matched"
    assert financial[unaffected]["verified_cents"] == expected
    assert financial[field]["status"] == "indeterminate"
    assert financial["reported_incurred_loss"]["verified_cents"] is None


@pytest.mark.parametrize("role,address,held,unaffected", (
    ("Claims", "I2", ("paid_loss_to_date", "reported_incurred_loss"), "case_reserve"),
    ("Claims", "J2", ("case_reserve", "reported_incurred_loss"), "paid_loss_to_date"),
    ("Policies", "I3", ("earned_premium",), "paid_loss_to_date"),
))
def test_proposed_negative_balance_holds_remain_unresolved(tmp_path, role, address, held, unaffected):
    directory = copied_golden(tmp_path)
    edit_cell(directory, role, address, -1)
    output = tmp_path / "run"
    assert run_phase3(directory, output).returncode == 2
    financial, population = results(output)
    assert all(row["status"] == "matched" for row in population.values())
    for metric in held:
        assert financial[metric]["status"] == "indeterminate"
        assert financial[metric]["review_state"] == "unresolved_review"
    assert financial[unaffected]["status"] == "matched"
    evidence = json.loads((output / "evidence.json").read_text(encoding="utf-8"))
    assert evidence["phase3"]["handling_policy_status"] == "proposed_pending_owner_decision"


def test_approved_cell_correction_revalidates_and_preserves_original_evidence(tmp_path):
    directory = FIXTURES / "development" / "B04"
    action = cell_action(directory)
    path = write_json(tmp_path / "corrections.json", {"version": 1, "corrections": [action]})
    original_file = path.read_bytes()
    output = tmp_path / "run"
    assert run_phase3(directory, output, ("--corrections", str(path))).returncode == 0
    financial, _ = results(output)
    assert all(row["status"] == "matched" for row in financial.values())
    assert financial["paid_loss_to_date"]["verified_cents"] == 55000
    cleaned = report_rows(output / "Cleaned_Claims.xlsx")["Claims"]
    assert cleaned[2]["paid_loss_to_date"] == "250.00"
    assert cleaned[2]["_dataset_status"] == "provisional"
    audit = report_rows(output / "Audit_Trail.xlsx")
    assert len(audit["Actions"]) == 1
    assert json.loads(audit["Actions"][0]["before"])["paid_loss_to_date"] == "350"
    assert json.loads(audit["Actions"][0]["after"])["paid_loss_to_date"] == 250
    assert audit["Actions"][0]["reviewer"] == action["reviewer"]
    assert path.read_bytes() == original_file


def test_blank_original_value_and_audit_evidence_remain_blank(tmp_path):
    directory = FIXTURES / "development" / "B01"
    path = write_json(tmp_path / "fill.json", {
        "version": 1,
        "corrections": [cell_action(directory, "Policies", 4, "earned_premium", None, 150)],
    })
    output = tmp_path / "run"
    assert run_phase3(directory, output, ("--corrections", str(path))).returncode == 0
    audit = report_rows(output / "Audit_Trail.xlsx")
    assert audit["Original_Findings"][0]["source_value"] is None
    assert json.loads(audit["Actions"][0]["before"])["earned_premium"] is None
    assert results(output)[0]["earned_premium"]["verified_cents"] == 45000


def test_correction_values_that_cannot_be_preserved_in_excel_are_rejected(tmp_path):
    directory = FIXTURES / "development" / "B04"
    path = write_json(tmp_path / "invalid-literal.json", {
        "version": 1, "corrections": [cell_action(directory, replacement="bad\u0001value")],
    })
    output = tmp_path / "run"
    assert run_phase3(directory, output, ("--corrections", str(path))).returncode == 2
    assert report_rows(output / "Audit_Trail.xlsx")["Actions"] == []
    assert any(row["rule_id"] == "COR002" for row in report_rows(output / "Exception_Report.xlsx")["Findings"])


def test_valid_action_is_not_applied_when_another_action_is_stale(tmp_path):
    directory = FIXTURES / "development" / "B04"
    valid = cell_action(directory)
    stale = cell_action(directory, "Policies", 3, "earned_premium", 100, 101)
    stale["action_id"] = "stale-second-action"
    stale["input_sha256"] = "0" * 64
    path = write_json(tmp_path / "batch.json", {"version": 1, "corrections": [valid, stale]})
    output = tmp_path / "run"
    assert run_phase3(directory, output, ("--corrections", str(path))).returncode == 2
    assert report_rows(output / "Audit_Trail.xlsx")["Actions"] == []
    assert report_rows(output / "Cleaned_Claims.xlsx")["Claims"][2]["paid_loss_to_date"] == "350.00"


def test_approved_replacement_is_revalidated_and_can_remain_blocked(tmp_path):
    directory = FIXTURES / "development" / "B04"
    path = write_json(tmp_path / "bad-value.json", {
        "version": 1, "corrections": [cell_action(directory, replacement="invalid")],
    })
    output = tmp_path / "run"
    assert run_phase3(directory, output, ("--corrections", str(path))).returncode == 2
    findings = report_rows(output / "Exception_Report.xlsx")["Findings"]
    assert any(row["rule_id"] == "VAL003" and row["field"] == "paid_loss_to_date" for row in findings)
    financial, _ = results(output)
    assert financial["paid_loss_to_date"]["verified_cents"] is None
    assert financial["case_reserve"]["verified_cents"] == 30000
    assert len(report_rows(output / "Audit_Trail.xlsx")["Actions"]) == 1


def test_linkage_is_rerun_after_an_approved_identifier_correction(tmp_path):
    directory = FIXTURES / "development" / "B03"
    path = write_json(tmp_path / "fix-link.json", {
        "version": 1, "corrections": [
            cell_action(directory, "Claims", 4, "policy_id", "P999", "P002"),
        ],
    })
    output = tmp_path / "run"
    assert run_phase3(directory, output, ("--corrections", str(path))).returncode == 0
    report = report_rows(output / "Exception_Report.xlsx")
    assert report["Findings"] == []
    assert report["Claim_Links"][2]["policy_id"] == "P002"
    assert report["Claim_Links"][2]["term_id"] == "T01"
    assert all(row["status"] == "matched" for row in results(output)[0].values())


@pytest.mark.parametrize("failure", ("hash", "original", "reviewer", "timestamp", "conflict", "unknown_property", "container"))
def test_invalid_correction_batches_are_rejected_without_partial_application(tmp_path, failure):
    directory = FIXTURES / "development" / "B04"
    action = cell_action(directory)
    if failure == "hash":
        action["input_sha256"] = "0" * 64
    elif failure == "original":
        action["original_value"] = 999
    elif failure == "reviewer":
        del action["reviewer"]
    elif failure == "timestamp":
        action["approved_at"] = "2026-12-24T12:00:00"
    elif failure == "unknown_property":
        action["approved"] = False
    elif failure == "container":
        action["replacement_value"] = {"bad": 250}
    actions = [action]
    if failure == "conflict":
        actions.append({**action, "action_id": "conflicting", "replacement_value": 200})
    path = write_json(tmp_path / "corrections.json", {"version": 1, "corrections": actions})
    output = tmp_path / "run"
    assert run_phase3(directory, output, ("--corrections", str(path))).returncode == 2
    report = report_rows(output / "Exception_Report.xlsx")
    assert any(row["rule_id"].startswith("COR") for row in report["Findings"])
    assert report_rows(output / "Cleaned_Claims.xlsx")["Claims"][2]["paid_loss_to_date"] == "350.00"
    assert report_rows(output / "Audit_Trail.xlsx")["Actions"] == []
    assert all(row["status"] == "indeterminate" for row in results(output)[0].values())


def duplicate_action(directory):
    return {
        "action_id": "select-retained-C001", "workbook_role": "Claims",
        "input_sha256": sha256((directory / "Claims.xlsx").read_bytes()).hexdigest(),
        "worksheet": "Claims",
        "rows": [{"row": row, "original_values": row_values(directory, "Claims", row)} for row in (2, 6)],
        "retained_row": 2, **approval_fields(),
    }


def test_reviewer_duplicate_disposition_preserves_both_original_rows(tmp_path):
    directory = FIXTURES / "development" / "B02"
    path = write_json(tmp_path / "disposition.json", {
        "version": 1, "duplicate_dispositions": [duplicate_action(directory)],
    })
    output = tmp_path / "run"
    assert run_phase3(directory, output, ("--corrections", str(path))).returncode == 0
    financial, population = results(output)
    assert all(row["status"] == "matched" for row in financial.values())
    assert population["claim_count"]["input_physical_rows"] == 5
    assert population["claim_count"]["active_physical_rows"] == 4
    audit = report_rows(output / "Audit_Trail.xlsx")
    rows = [row for row in audit["Original_Rows"] if row["workbook_role"] == "Claims"]
    assert len(rows) == 5
    assert rows[0]["retained"] is True and rows[-1]["retained"] is False
    assert [row["source_row"] for row in audit["Actions"]] == [2, 6]
    assert sum(row["rule_id"] == "VAL008" for row in audit["Original_Findings"]) == 2
    assert len(report_rows(output / "Cleaned_Claims.xlsx")["Claims"]) == 4


def test_partial_duplicate_group_is_rejected(tmp_path):
    directory = FIXTURES / "development" / "B02"
    action = duplicate_action(directory)
    action["rows"].pop()
    path = write_json(tmp_path / "bad.json", {"version": 1, "duplicate_dispositions": [action]})
    output = tmp_path / "run"
    assert run_phase3(directory, output, ("--corrections", str(path))).returncode == 2
    assert len(report_rows(output / "Cleaned_Claims.xlsx")["Claims"]) == 5


@pytest.mark.parametrize("comparable", (False, True))
def test_population_exclusions_require_comparable_independent_controls(tmp_path, comparable):
    directory = copied_golden(tmp_path)
    if comparable:
        for address, value in (("G3", 500), ("G5", 800), ("H7", 3)):
            edit_cell(directory, "Controls", address, value)
        for row in range(2, 8):
            edit_cell(directory, "Controls", f"I{row}", "independent-exclusion-scope-v1")
    action = {
        "action_id": "exclude-C004", "workbook_role": "Claims",
        "input_sha256": sha256((directory / "Claims.xlsx").read_bytes()).hexdigest(),
        "worksheet": "Claims", "row": 5, "original_values": row_values(directory, "Claims", 5),
        "comparable_controls_sha256": sha256((directory / "Controls.xlsx").read_bytes()).hexdigest(),
        "control_scope_ref": "independent-exclusion-scope-v1", **approval_fields(),
    }
    path = write_json(tmp_path / "exclusion.json", {"version": 1, "exclusions": [action]})
    output = tmp_path / "run"
    completed = run_phase3(directory, output, ("--corrections", str(path)))
    assert completed.returncode == (0 if comparable else 2)
    financial, population = results(output)
    if comparable:
        assert population["claim_count"]["verified_count"] == 3
        assert financial["paid_loss_to_date"]["verified_cents"] == 50000
        assert all(row["status"] == "matched" for row in financial.values())
    else:
        assert report_rows(output / "Audit_Trail.xlsx")["Actions"] == []


def release_document(output):
    evidence = json.loads((output / "evidence.json").read_text(encoding="utf-8"))
    return {
        "version": 1, "decision": "approve",
        "dataset_version": evidence["phase3"]["dataset_version"], **approval_fields(),
        "acknowledged_reviews": [
            {
                "rule_id": item["rule_id"], "workbook_role": item["source"]["role"],
                "worksheet": item["source"]["worksheet"], "row": item["source"]["row"],
                "field": item["source"]["field"],
            } for item in evidence["findings"] if item["severity"] == "review"
        ],
    }


def test_exact_version_release_is_distinct_from_successful_processing(tmp_path):
    directory = FIXTURES / "golden"
    first, approved = tmp_path / "first", tmp_path / "approved"
    assert run_phase3(directory, first).returncode == 0
    document = release_document(first)
    path = write_json(tmp_path / "approval.json", document)
    assert run_phase3(directory, approved, ("--release-approval", str(path))).returncode == 0
    receipt = json.loads((approved / "run_receipt.json").read_text(encoding="utf-8"))
    assert receipt["dataset_status"] == "approved"
    assert receipt["dataset_version"] == document["dataset_version"]
    assert all(row["_dataset_status"] == "approved" for row in report_rows(approved / "Cleaned_Claims.xlsx")["Claims"])
    document["dataset_version"] = "sha256:" + "0" * 64
    write_json(path, document)
    rejected = tmp_path / "rejected"
    assert run_phase3(directory, rejected, ("--release-approval", str(path))).returncode == 2
    assert json.loads((rejected / "run_receipt.json").read_text())["dataset_status"] == "provisional"


def test_release_requires_explicit_review_acknowledgement(tmp_path):
    directory = FIXTURES / "phase1c" / "acceptance" / "C03"
    first = tmp_path / "first"
    assert run_phase3(directory, first, portfolio="ACCEPT_AUTO_1C").returncode == 1
    document = release_document(first)
    path = write_json(tmp_path / "approval.json", {**document, "acknowledged_reviews": []})
    assert run_phase3(directory, tmp_path / "held", ("--release-approval", str(path)), "ACCEPT_AUTO_1C").returncode == 2
    write_json(path, document)
    output = tmp_path / "approved"
    assert run_phase3(directory, output, ("--release-approval", str(path)), "ACCEPT_AUTO_1C").returncode == 1
    assert json.loads((output / "run_receipt.json").read_text())["dataset_status"] == "approved"


def test_release_cannot_override_unresolved_negative_balance(tmp_path):
    directory = copied_golden(tmp_path)
    edit_cell(directory, "Claims", "I2", -100)
    first = tmp_path / "first"
    assert run_phase3(directory, first).returncode == 2
    path = write_json(tmp_path / "approval.json", release_document(first))
    output = tmp_path / "held"
    assert run_phase3(directory, output, ("--release-approval", str(path))).returncode == 2
    assert json.loads((output / "run_receipt.json").read_text())["dataset_status"] == "provisional"


def test_inventory_is_optional_explicit_and_scope_bound(tmp_path):
    directory = FIXTURES / "phase1c" / "acceptance" / "C05"
    without = tmp_path / "without"
    assert run_phase3(directory, without, portfolio="ACCEPT_AUTO_1C").returncode == 0
    assert all(row["status"] == "matched" for row in results(without)[0].values())
    document = inventory_document(False)
    document["portfolio"] = "WRONG_SCOPE"
    path = write_json(tmp_path / "inventory.json", document)
    output = tmp_path / "invalid-inventory"
    assert run_phase3(directory, output, ("--expected-inventory", str(path)), "ACCEPT_AUTO_1C").returncode == 2
    assert all(row["status"] == "indeterminate" for row in results(output)[0].values())


def test_policy_identifiers_are_compared_in_both_directions(tmp_path):
    directory = copied_golden(tmp_path)
    edit_cell(directory, "Policies", "A5", "P999")
    path = write_json(tmp_path / "inventory.json", inventory_document())
    output = tmp_path / "run"
    assert run_phase3(directory, output, ("--expected-inventory", str(path))).returncode == 2
    financial, population = results(output)
    assert json.loads(population["policy_term_count"]["missing_ids"]) == [["P003", "T01"]]
    assert json.loads(population["policy_term_count"]["unexpected_ids"]) == [["P999", "T01"]]
    assert financial["earned_premium"]["status"] == "indeterminate"
    assert financial["paid_loss_to_date"]["status"] == "matched"


def test_inventory_and_independent_count_conflicts_are_indeterminate(tmp_path):
    directory = copied_golden(tmp_path)
    edit_cell(directory, "Controls", "H7", 3)
    path = write_json(tmp_path / "inventory.json", inventory_document())
    output = tmp_path / "run"
    assert run_phase3(directory, output, ("--expected-inventory", str(path))).returncode == 2
    financial, population = results(output)
    assert population["claim_count"]["status"] == "indeterminate"
    assert all(financial[name]["status"] == "indeterminate" for name in ("paid_loss_to_date", "case_reserve", "reported_incurred_loss"))
    assert any(row["rule_id"] == "POP006" for row in report_rows(output / "Exception_Report.xlsx")["Findings"])


def test_blocked_intake_still_produces_the_complete_phase3_bundle(tmp_path):
    output = tmp_path / "run"
    completed = run_phase3(FIXTURES / "golden", output, ("--claims-sheet", "Absent"))
    assert completed.returncode == 2
    receipt = json.loads((output / "run_receipt.json").read_text())
    assert receipt["processing_status"] == "completed"
    assert receipt["dataset_status"] == "provisional"
    assert len(receipt["artifacts"]) == 6
    assert results(output)[1]["claim_count"]["status"] == "indeterminate"


def test_large_exact_cent_results_remain_exact_in_export(tmp_path):
    directory = copied_golden(tmp_path)
    # Use decimal text so Excel's numeric precision cannot change the test source.
    edit_cell(directory, "Policies", "H3", "1234567890123456.78")
    edit_cell(directory, "Controls", "G2", "1234567890123806.78")
    output = tmp_path / "run"
    assert run_phase3(directory, output).returncode == 0
    financial, _ = results(output)
    assert financial["earned_premium"]["verified_cents"] == "123456789012380678"
    assert financial["earned_premium"]["verified_CAD"] == "1234567890123806.78"
    evidence = json.loads((output / "evidence.json").read_text())
    assert evidence["phase3"]["financial"][0]["verified_cents"] == 123456789012380678


@pytest.mark.parametrize("role,address,metric,subtotal", (
    ("Claims", "H2", "paid_loss_to_date", 45000),
    ("Policies", "G3", "earned_premium", 35000),
))
def test_non_cad_rows_are_retained_as_evidence_and_excluded_from_cad_subtotals(
    tmp_path, role, address, metric, subtotal,
):
    directory = copied_golden(tmp_path)
    edit_cell(directory, role, address, "USD")
    output = tmp_path / "run"
    assert run_phase3(directory, output).returncode == 2
    financial, _ = results(output)
    assert financial[metric]["verified_cents"] is None
    assert financial[metric]["diagnostic_subtotal_cents"] == subtotal
    evidence = json.loads((output / "evidence.json").read_text())
    assert any(record["raw"].get("currency") == "USD" for record in evidence["phase3"]["original_inputs"][0 if role == "Policies" else 1]["records"])


def test_reproducible_normalized_results_and_auxiliary_input_preservation(tmp_path):
    directory = FIXTURES / "golden"
    inventory = write_json(tmp_path / "inventory.json", inventory_document())
    original = inventory.read_bytes()
    first, second = tmp_path / "first", tmp_path / "second"
    extra = ("--expected-inventory", str(inventory))
    assert run_phase3(directory, first, extra).returncode == 0
    assert run_phase3(directory, second, extra).returncode == 0
    for name in ("Exception_Report.xlsx", "Reconciliation_Report.xlsx", "Cleaned_Policies.xlsx", "Cleaned_Claims.xlsx", "Audit_Trail.xlsx"):
        assert report_rows(first / name) == report_rows(second / name)
    assert (first / "evidence.json").read_bytes() == (second / "evidence.json").read_bytes()
    assert inventory.read_bytes() == original


@pytest.mark.parametrize("relative,old,new,metric,column,expected", (
    ("golden", "sum(record.values[name] for name in fields)", "record.values[fields[0]]",
     "reported_incurred_loss", "verified_cents", 85000),
    ("development/B04", "amount - expected if amount is not None else None", "expected - amount if amount is not None else None",
     "paid_loss_to_date", "variance_cents", 10000),
    ("development/B05", 'if population["status"] != "matched":', "if False:",
     "case_reserve", "verified_cents", None),
))
def test_selected_financial_mutations_fail_independent_oracles(tmp_path, relative, old, new, metric, column, expected):
    directory = FIXTURES / relative
    baseline = tmp_path / "baseline"
    assert run_phase3(directory, baseline).returncode in (0, 2)
    assert results(baseline)[0][metric][column] == expected
    code_root = tmp_path / "mutant"
    package = code_root / "src" / "actucheck"
    shutil.copytree(ROOT / "src" / "actucheck", package, ignore=shutil.ignore_patterns("__pycache__"))
    path = package / "reconciliation.py"
    original = path.read_text(encoding="utf-8")
    assert old in original
    path.write_text(original.replace(old, new), encoding="utf-8")
    output = tmp_path / "mutated"
    assert run_phase3(directory, output, code_root=code_root).returncode in (0, 2)
    assert results(output)[0][metric][column] != expected
