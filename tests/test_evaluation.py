"""Independent checks for the evaluation counter, report and guarded CLI."""

import json
import subprocess
import sys
from copy import deepcopy

import pytest

from evaluation.application import check_oracles, file_hash
from evaluation.html_report import render
from evaluation.metrics import aggregate, compare_findings, rates
from evaluation.runner import DEFAULT_SPEC, ROOT, acceptance_gates, blind_coverage, load_spec, run_failure_recovery, source_snapshot


def label(rule="VAL001", row=2, severity="blocking"):
    return {"rule_id": rule, "severity": severity, "role": "Claims", "worksheet": "Claims",
            "row": row, "field": "claim_id", "record": "C001", "stage": "primary", "related_records": []}


def test_finding_counts_show_all_numerators_and_denominators():
    expected = [label(), label("LNK001", 3)]
    actual = [label(), label("REV001", 4, "review")]
    result = compare_findings(expected, actual)
    assert (result["tp"], result["fp"], result["fn"]) == (1, 1, 1)
    assert result["precision"] == result["recall"] == 0.5
    assert result["precision_numerator"] == result["recall_numerator"] == 1
    assert result["precision_denominator"] == result["recall_denominator"] == 2


def test_undefined_metrics_remain_undefined():
    result = compare_findings([], [])
    assert result["precision"] is None and result["recall"] is None
    assert result["precision_denominator"] == result["recall_denominator"] == 0
    assert rates(0, 1, 0)["precision"] == 0
    assert rates(0, 1, 0)["recall"] is None


def test_severity_errors_and_duplicate_emissions_are_separate():
    result = compare_findings([label()], [label(), label(severity="review")])
    assert (result["tp"], result["fp"], result["fn"]) == (1, 0, 0)
    assert len(result["severity_errors"]) == 1
    assert result["duplicate_extra_count"] == 1
    assert result["precision"] == result["recall"] == 1


def test_physical_duplicate_rows_are_distinct_expected_findings():
    labels = [label("VAL008", 2), label("VAL008", 6)]
    result = compare_findings(labels, labels)
    assert result["tp"] == 2
    assert result["duplicate_extra_count"] == 0


def test_related_record_mismatches_are_reported_separately():
    expected = label()
    expected["related_records"] = [{"role": "Claims", "worksheet": "Claims", "row": 6, "record": "C001"}]
    result = compare_findings([expected], [label()])
    assert result["tp"] == 1
    assert len(result["related_record_errors"]) == 1


def test_unknown_false_positive_rules_are_kept_in_rule_metrics():
    result = compare_findings([], [label("UNEXPECTED999")])
    summary = aggregate([{"detection": result}], [{"rule_id": "VAL001"}])
    assert summary["by_rule"]["UNEXPECTED999"]["fp"] == 1
    assert summary["by_rule"]["VAL001"]["recall"] is None


def test_duplicate_expectations_are_rejected():
    with pytest.raises(ValueError, match="duplicate"):
        compare_findings([label(), label()], [])


def test_pre_execution_spec_preserves_fixed_reference_values_and_hashes():
    spec = load_spec(DEFAULT_SPEC)
    assert len(spec["cases"]) == 14
    assert len(spec["mutations"]) == 8
    assert len(spec["rule_catalog"]) == 39
    assert spec["mapping_review"]["status"] == "candidate_pending_independent_review"
    golden = next(case for case in spec["cases"] if case["case_id"] == "golden")
    assert golden["expected"]["financial"]["reported_incurred_loss"]["verified_cents"] == 85000
    assert golden["expected"]["populations"]["claim_count"]["verified_count"] == 4
    for item in spec["references"]:
        assert file_hash(ROOT / "tests" / "fixtures" / item["path"]) == item["sha256"]


def test_specification_rejects_duplicate_case_labels(tmp_path):
    spec = json.loads(DEFAULT_SPEC.read_text(encoding="utf-8"))
    spec["cases"][0]["expected"]["findings"] = [label(), label()]
    path = tmp_path / "bad-spec.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate"):
        load_spec(path)


def test_missing_oracle_record_is_a_behavior_failure():
    bundle = {"tables": {"Example.xlsx": {"Rows": []}}}
    checks = check_oracles(bundle, [{
        "kind": "row", "file": "Example.xlsx", "sheet": "Rows", "match": {},
        "field": "value", "equals": 1,
    }])
    assert checks[0]["passed"] is False
    assert checks[0]["actual"] == {"matching_records": 0}


@pytest.fixture(scope="module")
def golden_evaluation(tmp_path_factory):
    output = tmp_path_factory.mktemp("evaluation") / "reports"
    command = [sys.executable, str(ROOT / "scripts" / "evaluate.py"), "--case", "golden",
               "--cases-only", "--output-dir", str(output)]
    completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    assert completed.returncode == 1, completed.stderr
    report = json.loads((output / "results.json").read_text(encoding="utf-8"))
    return report, output


def test_evaluator_cli_runs_the_real_application(golden_evaluation):
    report, output = golden_evaluation
    assert report["cases"][0]["status"] == "passed"
    assert report["source_integrity"] is True
    assert report["metrics"]["overall"]["precision"] is None
    assert report["test_suite"]["status"] == "not_evaluated"
    assert report["blind_evaluation"]["status"] == "not_evaluated"
    html = (output / "Validation_Report.html").read_text(encoding="utf-8")
    assert "undefined (0/0)" in html
    assert "Candidate finding agreement" in html
    receipt = json.loads((output / "evaluation_receipt.json").read_text())
    assert all(file_hash(output / name) == digest for name, digest in receipt["artifacts"].items())


def test_report_escapes_external_reference_text(golden_evaluation):
    report, _ = golden_evaluation
    report = deepcopy(report)
    report["scope_limits"] = ["<script>alert(1)</script>"]
    html = render(report)
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_frozen_version_mismatch_is_rejected_before_reading_private_data(tmp_path):
    command = [sys.executable, str(ROOT / "scripts" / "evaluate.py"), "--blind",
               "--frozen-version", "wrong", "--spec", str(tmp_path / "unread.json"),
               "--data-root", str(tmp_path / "private"), "--output-dir", str(tmp_path / "reports")]
    completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    assert completed.returncode == 3
    assert "No evaluation data was read" in completed.stderr
    assert not (tmp_path / "reports").exists()


def test_invalid_evaluator_arguments_have_a_setup_exit_code():
    completed = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "evaluate.py")],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert completed.returncode == 3
    assert "--output-dir is required" in completed.stderr


def test_no_positive_labels_cannot_pass_critical_detection_gate():
    spec = load_spec(DEFAULT_SPEC)
    spec["cases"] = [next(case for case in spec["cases"] if case["case_id"] == "golden")]
    spec["mapping_review"] = {"status": "independently_approved"}
    case = {"case_id": "golden", "classification": "acceptance", "status": "passed",
            "checks": [], "actual_findings": [], "no_automatic_changes": True,
            "detection": compare_findings([], [])}
    metrics = {"overall": aggregate([case], spec["rule_catalog"])}
    gates = acceptance_gates(spec, [case], metrics, [], [], None, [], {"status": "not_evaluated"}, True, False)
    assert next(item["status"] for item in gates if item["target"] == "Critical blocking findings") == "not_evaluated"
    assert next(item["status"] for item in gates if item["target"] == "Detection accuracy") == "not_evaluated"


def test_claimed_reference_approval_requires_review_metadata(tmp_path):
    spec = json.loads(DEFAULT_SPEC.read_text(encoding="utf-8"))
    spec["mapping_review"] = {"status": "independently_approved"}
    path = tmp_path / "unreviewed.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="identity"):
        load_spec(path)


@pytest.mark.parametrize("statuses,blind,expected,completed", [
    (["passed", "passed"], False, "not_evaluated", 0),
    (["execution_error", "execution_error"], True, "not_evaluated", 0),
    (["passed", "execution_error"], True, "partially_evaluated", 1),
    (["passed", "failed"], True, "evaluated", 2),
])
def test_blind_status_requires_completed_application_comparisons(statuses, blind, expected, completed):
    # Metadata-only checks: no privately held dataset is created or accessed.
    spec = {"cases": [{}, {}]}
    cases = [{"status": status, "checks": [], "execution": {}} for status in statuses]
    coverage = blind_coverage(spec, cases, blind)
    assert coverage["status"] == expected
    assert coverage["completed_cases"] == completed
    assert coverage["declared_cases"] == (2 if blind else 0)


def test_blind_paths_must_remain_outside_the_coding_workspace(tmp_path):
    fingerprint = source_snapshot()["candidate_version"]
    command = [sys.executable, str(ROOT / "scripts" / "evaluate.py"), "--blind",
               "--frozen-version", fingerprint, "--spec", str(DEFAULT_SPEC),
               "--data-root", str(ROOT / "tests" / "fixtures"), "--output-dir", str(tmp_path / "reports")]
    completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    assert completed.returncode == 3
    assert "outside the coding workspace" in completed.stderr


def test_injected_publication_failure_requires_a_safe_fresh_retry(tmp_path):
    spec = load_spec(DEFAULT_SPEC)
    golden = next(case for case in spec["cases"] if case["case_id"] == "golden")
    result = run_failure_recovery(golden, ROOT / spec["data_root"], tmp_path / "recovery")
    assert result["status"] == "passed", result
    assert result["checks"]["no_completed_receipt"]
    assert result["checks"]["partial_artifacts_unchanged"]
    assert result["checks"]["fresh_retry_matches_reference"]
