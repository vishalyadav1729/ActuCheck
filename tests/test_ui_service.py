"""The interface service must give exactly what the command line gives."""

import json
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

import pytest
from openpyxl import load_workbook

from ui import service

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures"


def cli_run(folder, portfolio, output, *extra):
    command = [sys.executable, "-m", "src.actucheck"]
    for role in service.ROLES:
        command += [f"--{role}", str(folder / (role.title() + ".xlsx"))]
    command += ["--portfolio", portfolio, "--month", "2025-01", "--output-dir", str(output), *extra]
    return subprocess.run(command, cwd=ROOT, capture_output=True, text=True)


def workbook_cells(path):
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        return {sheet.title: [list(row) for row in sheet.iter_rows(values_only=True)] for sheet in book}
    finally:
        book.close()


def without_paths(value, *roots):
    """Reports name their input folder; compare everything else exactly."""
    if isinstance(value, str):
        for root in roots:
            value = value.replace(str(root), "<run>")
        return value
    if isinstance(value, list):
        return [without_paths(item, *roots) for item in value]
    if isinstance(value, dict):
        return {key: without_paths(item, *roots) for key, item in value.items()}
    return value


@pytest.mark.parametrize("case, portfolio, expected_exit", [
    ("golden", "DEMO_AUTO", 0),
    ("development/B02", "DEMO_AUTO", 2),
    ("development/B05", "DEMO_AUTO", 2),
    ("phase1c/acceptance/C03", "ACCEPT_AUTO_1C", 1),
])
def test_reconciled_run_matches_command_line(tmp_path, case, portfolio, expected_exit):
    folder = FIXTURES / case
    direct = cli_run(folder, portfolio, tmp_path / "cli", "--reconcile")
    result = service.execute(service.sample_request(case), tmp_path / "ui")
    assert result.exit_code == direct.returncode == expected_exit
    assert service.samples()[case]["portfolio"] == portfolio

    cli_receipt = json.loads((tmp_path / "cli/run_receipt.json").read_text(encoding="utf-8"))
    receipt = result.receipt()
    for key in ("processing_status", "validation_status", "dataset_version", "dataset_status"):
        assert receipt[key] == cli_receipt[key]
    assert sorted(receipt["artifacts"]) == sorted(cli_receipt["artifacts"])

    for name in ("Exception_Report.xlsx", "Reconciliation_Report.xlsx", "Audit_Trail.xlsx",
                 "Cleaned_Policies.xlsx", "Cleaned_Claims.xlsx"):
        staged = [result.run_dir / "inputs" / role for role in service.ROLES]
        ours = without_paths(workbook_cells(result.output_dir / name), *staged, *(p.resolve() for p in staged))
        theirs = without_paths(workbook_cells(tmp_path / "cli" / name), folder, folder.resolve())
        assert ours == theirs, name


def test_validation_only_run_matches_command_line(tmp_path):
    folder = FIXTURES / "development/B02"
    direct = cli_run(folder, "DEMO_AUTO", tmp_path / "cli")
    result = service.execute(service.sample_request("development/B02", reconcile=False), tmp_path / "ui")
    assert result.exit_code == direct.returncode == 2
    assert result.receipt() is None and "--reconcile" not in result.argv
    assert [path.name for path in result.artifacts] == ["Exception_Report.xlsx", "evidence.json"]
    assert service.finding_counts(result) == {"blocking": 2, "review": 0, "informational": 0}


def test_submitted_bytes_and_original_fixtures_are_preserved(tmp_path):
    before = {role: sha256((FIXTURES / "golden" / (role.title() + ".xlsx")).read_bytes()).hexdigest()
              for role in service.ROLES}
    result = service.execute(service.sample_request("golden"), tmp_path)
    for role in service.ROLES:
        staged = result.run_dir / "inputs" / role / (role.title() + ".xlsx")
        assert sha256(staged.read_bytes()).hexdigest() == before[role] == result.inputs[role]["sha256"]
        assert sha256((FIXTURES / "golden" / (role.title() + ".xlsx")).read_bytes()).hexdigest() == before[role]
    headers, rows = service.read_sheet(result.output_dir / "Exception_Report.xlsx", "Inputs")
    assert {row[headers.index("sha256")] for row in rows} == set(before.values())


def test_golden_totals_shown_are_the_published_exact_cents(tmp_path):
    result = service.execute(service.sample_request("golden"), tmp_path)
    headers, rows = service.read_sheet(result.output_dir / "Reconciliation_Report.xlsx", "Financial")
    verified = {row[headers.index("metric")]: row[headers.index("verified_cents")] for row in rows}
    expected = json.loads((FIXTURES / "golden/expected.json").read_text(encoding="utf-8"))
    assert sorted(verified.values()) == [30000, 45000, 55000, 85000]
    assert result.receipt()["dataset_status"] == "provisional" and expected["portfolio"] == "DEMO_AUTO"


def test_invalid_arguments_report_exit_three_without_reports(tmp_path):
    request = service.sample_request("golden")
    request.month = "January"
    result = service.execute(request, tmp_path)
    assert result.exit_code == 3 and result.status == "failed"
    assert "YYYY-MM" in result.stderr and result.artifacts == []


def test_submitted_file_names_cannot_leave_the_run_folder(tmp_path):
    request = service.sample_request("golden")
    name, content = request.workbooks["claims"]
    request.workbooks["claims"] = ("../../escape/..\\Claims=cmd.xlsx", content)
    result = service.execute(request, tmp_path)
    staged = list((result.run_dir / "inputs/claims").iterdir())
    assert len(staged) == 1 and staged[0].name == "Claims_cmd.xlsx"
    assert staged[0].resolve().is_relative_to(result.run_dir.resolve())
    assert service.safe_name("", "fallback.xlsx") == "fallback.xlsx"
    assert result.exit_code == 0


def test_unknown_reviewer_document_and_missing_workbook_are_refused(tmp_path):
    request = service.sample_request("golden")
    request.documents["anything"] = ("x.json", b"{}")
    with pytest.raises(ValueError, match="Unsupported reviewer document"):
        service.execute(request, tmp_path)
    request = service.sample_request("golden")
    del request.workbooks["controls"]
    with pytest.raises(ValueError, match="Missing workbook"):
        service.execute(request, tmp_path)
    assert list(tmp_path.iterdir()) == []


# --- Approved corrections through the interface service ------------------------

B04_CHANGE = {"role": "Claims", "row": 4, "field": "paid_loss_to_date", "replacement": "250",
              "replacement_type": "number", "rationale": "Synthetic test rationale.",
              "evidence_ref": "tests/fixtures/development manifest; test only, no owner approval"}
REVIEWER = "Synthetic interface test reviewer"


def test_correction_document_binds_source_and_matches_documented_format(tmp_path):
    base = service.execute(service.sample_request("development/B04"), tmp_path)
    assert base.exit_code == 2
    document = json.loads(service.build_corrections(base, [B04_CHANGE], REVIEWER, "2026-12-30T12:00:00+00:00"))
    claims = (FIXTURES / "development/B04/Claims.xlsx").read_bytes()
    assert document == {"version": 1, "corrections": [{
        "action_id": "ui-Claims-r4-paid_loss_to_date", "workbook_role": "Claims",
        "input_sha256": sha256(claims).hexdigest(), "worksheet": "Claims", "row": 4,
        "field": "paid_loss_to_date", "original_value": 350, "replacement_value": 250,
        "reviewer": REVIEWER, "approved_at": "2026-12-30T12:00:00+00:00",
        "rationale": B04_CHANGE["rationale"], "evidence_ref": B04_CHANGE["evidence_ref"]}]}


def test_corrected_rerun_matches_command_line_and_preserves_source(tmp_path):
    folder = FIXTURES / "development/B04"
    before = sha256((folder / "Claims.xlsx").read_bytes()).hexdigest()
    base = service.execute(service.sample_request("development/B04"), tmp_path / "ui")
    document = service.build_corrections(base, [B04_CHANGE], REVIEWER, "2026-12-30T12:00:00+00:00")
    result = service.rerun_with_corrections(base, document, tmp_path / "ui")
    approval = tmp_path / "approval.json"
    approval.write_bytes(document)
    direct = cli_run(folder, "DEMO_AUTO", tmp_path / "cli", "--reconcile", "--corrections", str(approval))
    assert result.exit_code == direct.returncode == 0
    cli_receipt = json.loads((tmp_path / "cli/run_receipt.json").read_text(encoding="utf-8"))
    assert result.receipt()["dataset_version"] == cli_receipt["dataset_version"]
    assert result.receipt()["dataset_status"] == "provisional"
    headers, rows = service.read_sheet(result.output_dir / "Audit_Trail.xlsx", "Actions")
    assert len(rows) == 1 and rows[0][headers.index("reviewer")] == REVIEWER
    assert '"paid_loss_to_date": "350"' in rows[0][headers.index("before")]
    assert sha256((folder / "Claims.xlsx").read_bytes()).hexdigest() == before
    staged = result.run_dir / "inputs/claims/Claims.xlsx"
    assert sha256(staged.read_bytes()).hexdigest() == before


@pytest.mark.parametrize("change, reviewer, message", [
    ({}, "", "reviewer identity"),
    ({"rationale": " "}, REVIEWER, "rationale"),
    ({"evidence_ref": ""}, REVIEWER, "evidence ref"),
    ({"replacement": "two hundred"}, REVIEWER, "plain number"),
    ({"replacement": "=250"}, REVIEWER, "plain number"),
    ({"row": 99}, REVIEWER, "not a source row"),
    ({"field": "paid"}, REVIEWER, "Unknown field"),
    ({"replacement_type": None}, REVIEWER, "number or text"),
])
def test_incomplete_or_unbound_corrections_are_refused_before_any_run(tmp_path, change, reviewer, message):
    base = service.execute(service.sample_request("development/B04"), tmp_path)
    with pytest.raises(ValueError, match=message):
        service.build_corrections(base, [{**B04_CHANGE, **change}], reviewer)
    assert len(list(tmp_path.iterdir())) == 1


def test_no_reviewer_fields_are_defaulted_and_empty_batch_is_refused(tmp_path):
    base = service.execute(service.sample_request("development/B04"), tmp_path)
    with pytest.raises(ValueError, match="at least one correction"):
        service.build_corrections(base, [], REVIEWER)
    with pytest.raises(ValueError, match="Two corrections target"):
        service.build_corrections(base, [B04_CHANGE, B04_CHANGE], REVIEWER)


def test_wrong_replacement_stays_blocked_by_the_command(tmp_path):
    base = service.execute(service.sample_request("development/B04"), tmp_path)
    document = service.build_corrections(base, [{**B04_CHANGE, "replacement": "999"}], REVIEWER)
    result = service.rerun_with_corrections(base, document, tmp_path)
    assert result.exit_code == 2  # approval never forces reconciliation


def test_corrections_cannot_be_stacked_on_a_corrected_run(tmp_path):
    base = service.execute(service.sample_request("development/B04"), tmp_path)
    result = service.rerun_with_corrections(base, service.build_corrections(base, [B04_CHANGE], REVIEWER), tmp_path)
    with pytest.raises(ValueError, match="without corrections"):
        service.source_records(result)


# --- Column mapping review through the interface service -------------------------

def s02(tmp_path):
    case, path, fixed = service.demonstration_workbook("S02", tmp_path / "demo")
    session = service.mapping_start(case["role"], case["worksheet"], (path.name, path.read_bytes()), tmp_path)
    draft = service.mapping_draft(session, ("response.json", json.dumps(fixed(case, session.request)).encode()))
    choices = [{"source_column": number, "source_name": name, "canonical_field": target, "rationale": "Synthetic layout check."}
               for number, (name, target) in enumerate(case["columns"], 1)]
    return case, path, session, draft, choices


def test_mapping_draft_flags_ambiguity_and_is_not_an_approval(tmp_path):
    _, _, session, draft, _ = s02(tmp_path)
    assert draft["exit_code"] == 1 and draft["draft"]["status"] == "draft_awaiting_human_review"
    assert [issue["column"] for issue in draft["draft"]["issues"]] == [9, 10]
    assert draft["draft"]["model_metadata"]["execution_mode"] == "offline_workflow_test"
    assert draft["template"]["decision"] == "pending" and draft["template"]["reviewer"] == ""
    assert not list(session.directory.rglob("approved_mapping.json"))


def test_unresolved_ambiguity_cannot_be_approved(tmp_path):
    _, _, session, draft, choices = s02(tmp_path)
    unresolved = [{**item, "canonical_field": None} if item["source_column"] in (9, 10) else item for item in choices]
    outcome = service.mapping_decide(session, draft, "approve", unresolved, REVIEWER, "Test.", "Test evidence.")
    assert outcome["exit_code"] == 3 and outcome["approved_mapping"] is None
    assert outcome["outcome"]["status"] == "rejected_submission"
    swapped = [dict(item) for item in choices]
    swapped[8]["canonical_field"] = swapped[9]["canonical_field"]
    outcome = service.mapping_decide(session, draft, "approve", swapped, REVIEWER, "Test.", "Test evidence.")
    assert outcome["exit_code"] == 3 and "Duplicate canonical mapping target" in outcome["outcome"]["error"]


def test_blank_reviewer_and_rejection_produce_no_mapping(tmp_path):
    _, _, session, draft, choices = s02(tmp_path)
    blank = service.mapping_decide(session, draft, "approve", choices, " ", "Test.", "Test evidence.")
    assert blank["exit_code"] == 3 and blank["approved_mapping"] is None
    rejected = service.mapping_decide(session, draft, "reject", None, REVIEWER, "Test rejection.", "Test evidence.")
    assert rejected["exit_code"] == 0 and rejected["approved_mapping"] is None
    assert rejected["outcome"] == {"decision": "reject", "status": "recorded", "dataset_release_approval": False}


def test_malformed_response_is_retained_and_cannot_be_approved(tmp_path):
    _, _, session, _, choices = s02(tmp_path)
    draft = service.mapping_draft(session, ("response.json", b'{"version": 1, "kind": "mapping_response"}'))
    assert draft["exit_code"] == 2 and draft["draft"]["response_valid"] is False
    outcome = service.mapping_decide(session, draft, "approve", choices, REVIEWER, "Test.", "Test evidence.")
    assert outcome["exit_code"] == 3 and outcome["approved_mapping"] is None


def test_approved_mapping_processes_to_the_golden_totals(tmp_path):
    case, path, session, draft, choices = s02(tmp_path)
    outcome = service.mapping_decide(session, draft, "approve", choices, REVIEWER, "Test.", "Test evidence.")
    assert outcome["exit_code"] == 0 and outcome["outcome"]["dataset_release_approval"] is False
    request = service.sample_request("golden")
    request.workbooks["claims"] = (path.name, path.read_bytes())
    request.sheets["claims"] = case["worksheet"]
    request.mappings["claims"] = ("approved_mapping.json", outcome["approved_mapping"].read_bytes())
    result = service.execute(request, tmp_path / "run")
    assert result.exit_code == 0 and result.receipt()["dataset_status"] == "provisional"
    headers, rows = service.read_sheet(result.output_dir / "Reconciliation_Report.xlsx", "Financial")
    assert sorted(row[headers.index("verified_cents")] for row in rows) == [30000, 45000, 55000, 85000]
    assert {row[headers.index("status")] for row in rows} == {"matched"}


def test_unfamiliar_workbook_without_approved_mapping_is_blocked(tmp_path):
    case, path, _, _, _ = s02(tmp_path)
    request = service.sample_request("golden")
    request.workbooks["claims"] = (path.name, path.read_bytes())
    request.sheets["claims"] = case["worksheet"]
    assert service.execute(request, tmp_path / "run").exit_code == 2


def test_unreviewed_draft_cannot_be_used_as_a_mapping(tmp_path):
    case, path, _, draft, _ = s02(tmp_path)
    request = service.sample_request("golden")
    request.workbooks["claims"] = (path.name, path.read_bytes())
    request.sheets["claims"] = case["worksheet"]
    request.mappings["claims"] = ("approved_mapping.json", (draft["draft_dir"] / "draft.json").read_bytes())
    result = service.execute(request, tmp_path / "run")
    headers, rows = service.read_sheet(result.output_dir / "Exception_Report.xlsx", "Findings")
    assert result.exit_code == 2 and "MAP001" in {row[headers.index("rule_id")] for row in rows}


# --- Explanation review ---------------------------------------------------------

def golden_explanation(tmp_path):
    result = service.execute(service.sample_request("golden"), tmp_path)
    session = service.explanation_start(result, tmp_path)
    return result, session, json.loads(service.demonstration_explanation(session))


def explain(session, response):
    return service.explanation_draft(session, ("response.json", json.dumps(response).encode("utf-8")))


def decide(session, draft, decision="approve", text=True, facts=True, reviewer=REVIEWER):
    return service.explanation_decide(session, draft, decision, text, facts, reviewer,
                                      "Interface test.", "tests/fixtures/golden; synthetic test record")


def test_explanation_request_matches_command_line_and_offers_published_facts(tmp_path):
    result, session, _ = golden_explanation(tmp_path)
    output = tmp_path / "cli_request.json"
    done = subprocess.run([sys.executable, "-m", "src.actucheck.ai_cli", "explanation-request", "--run-dir",
                           str(result.output_dir), "--output", str(output)], cwd=ROOT, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert json.loads(output.read_text()) == session.request
    evidence = json.loads((result.output_dir / "evidence.json").read_text())
    shown = {(row["evidence_id"], row["field"]): row["value"] for row in service.explanation_facts(session)}
    for item in evidence["phase3"]["financial"]:
        assert shown[("financial:" + item["metric"], "verified_cents")] == item["verified_cents"]


def test_explanation_needs_a_reconciled_run(tmp_path):
    result = service.execute(service.sample_request("golden", reconcile=False), tmp_path)
    with pytest.raises(ValueError, match="reconciliation"):
        service.explanation_start(result, tmp_path)


def test_explanation_draft_is_offline_and_not_an_approval(tmp_path):
    _, session, response = golden_explanation(tmp_path)
    draft = explain(session, response)
    assert draft["exit_code"] == 1 and draft["draft"]["issues"] == []
    assert draft["draft"]["status"] == "draft_awaiting_human_review"
    assert draft["draft"]["model_metadata"]["execution_mode"] == "offline_workflow_test"
    assert draft["template"]["decision"] == "pending" and draft["template"]["reviewer"] == ""
    assert draft["template"]["text_reviewed"] is False and draft["template"]["facts_reviewed"] is False


def test_explanation_approval_requires_both_review_confirmations_and_a_reviewer(tmp_path):
    _, session, response = golden_explanation(tmp_path)
    draft = explain(session, response)
    for kwargs in ({"text": False}, {"facts": False}, {"reviewer": " "}):
        refused = decide(session, draft, **kwargs)
        assert refused["exit_code"] == 3 and refused["decision_file"] is None
        assert refused["outcome"]["status"] == "rejected_submission"
    approved = decide(session, draft)
    assert approved["exit_code"] == 0 and approved["status"] == "human_approved_draft"
    recorded = json.loads(approved["decision_file"].read_text())
    assert recorded["dataset_release_approval"] is False and recorded["review"]["reviewer"] == REVIEWER
    assert recorded["draft"] == draft["draft"]


@pytest.mark.parametrize("change, code", [
    (lambda r: r["claims"][0].update(value=45001), "AI_INCONSISTENT_CLAIM"),
    (lambda r: r["claims"].append({"evidence_id": "financial:earned_premium", "field": "no_such_field", "value": 1}),
     "AI_UNSUPPORTED_CLAIM"),
    (lambda r: r.update(draft_text=r["draft_text"].replace("450.00", "540.00")), "AI_UNCITED_TEXT_AMOUNT"),
])
def test_flagged_explanation_cannot_be_approved_but_can_be_rejected(tmp_path, change, code):
    _, session, response = golden_explanation(tmp_path)
    change(response)
    draft = explain(session, response)
    assert code in [issue["code"] for issue in draft["draft"]["issues"]]
    refused = decide(session, draft)
    assert refused["exit_code"] == 3 and refused["decision_file"] is None
    rejected = decide(session, draft, "reject", False, False)
    assert rejected["exit_code"] == 0 and rejected["status"] == "rejected"
    assert json.loads(rejected["decision_file"].read_text())["draft"] == draft["draft"]


def test_malformed_or_stale_explanation_response_cannot_be_approved(tmp_path):
    _, session, response = golden_explanation(tmp_path)
    broken = service.explanation_draft(session, ("response.json", b"{not json"))
    assert broken["exit_code"] == 2 and broken["draft"]["response_valid"] is False
    assert decide(session, broken)["exit_code"] == 3
    stale = explain(session, {**response, "evidence_sha256": "0" * 64})
    assert stale["exit_code"] == 2 and stale["draft"]["response_valid"] is False


def test_explanation_approval_is_refused_after_the_run_reports_change(tmp_path):
    result, session, response = golden_explanation(tmp_path)
    draft = explain(session, response)
    with (result.output_dir / "evidence.json").open("ab") as handle:
        handle.write(b"\n")
    refused = decide(session, draft)
    assert refused["exit_code"] == 3 and refused["decision_file"] is None


# --- Duplicates, display helpers and the one-page summary -------------------------

def b02_decision(result, row=2):
    group, = service.duplicate_groups(result)
    return {"role": group["role"], "key": group["key"], "retained_row": row,
            "rationale": "Interface test.", "evidence_ref": "tests/fixtures/development/B02; synthetic"}


def test_duplicate_decision_resolves_b02_and_keeps_every_original_row(tmp_path):
    base = service.execute(service.sample_request("development/B02"), tmp_path)
    group, = service.duplicate_groups(base)
    assert (group["role"], [record["row"] for record in group["rows"]]) == ("Claims", [2, 6])
    document = service.build_corrections(base, [], REVIEWER, dispositions=[b02_decision(base)])
    action, = json.loads(document)["duplicate_dispositions"]
    assert action["retained_row"] == 2 and [row["row"] for row in action["rows"]] == [2, 6]
    assert action["reviewer"] == REVIEWER and "corrections" not in json.loads(document)
    fixed = service.rerun_with_corrections(base, document, tmp_path)
    assert fixed.exit_code == 0 and all(item["status"] == "matched" for item in service.totals(fixed))
    headers, rows = service.read_sheet(fixed.output_dir / "Audit_Trail.xlsx", "Original_Rows")
    assert sum(row[headers.index("workbook_role")] == "Claims" for row in rows) == 5
    assert (FIXTURES / "development/B02/Claims.xlsx").read_bytes() == base.request.workbooks["claims"][1]


@pytest.mark.parametrize("change, message", [
    ({"retained_row": None}, "which one row"),
    ({"retained_row": 3}, "which one row"),
    ({"rationale": " "}, "rationale"),
    ({"evidence_ref": ""}, "evidence ref"),
    ({"key": "C999 / 2025-01-31"}, "not part of this run"),
])
def test_incomplete_duplicate_decisions_are_refused_before_any_run(tmp_path, change, message):
    base = service.execute(service.sample_request("development/B02"), tmp_path)
    with pytest.raises(ValueError, match=message):
        service.build_corrections(base, [], REVIEWER, dispositions=[{**b02_decision(base), **change}])


def test_clean_run_has_no_duplicate_groups(tmp_path):
    assert service.duplicate_groups(service.execute(service.sample_request("golden"), tmp_path)) == []


def test_totals_shown_are_the_published_cents_and_blank_stays_blank(tmp_path):
    blocked = service.execute(service.sample_request("development/B02"), tmp_path)
    published = json.loads((blocked.output_dir / "evidence.json").read_text())["phase3"]["financial"]
    shown = service.totals(blocked)
    assert [(item["metric"], item["verified_cents"], item["status"]) for item in shown] == \
           [(item["metric"], item["verified_cents"], item["status"]) for item in published]
    assert any(item["verified_cents"] is None for item in shown)
    assert service.money(None) == "" and service.money(0) == "0.00" and service.money(5) == "0.05"
    assert service.money(45000) == "450.00" and service.money(-10000) == "-100.00" and service.money(123456789) == "1,234,567.89"


def test_finding_points_at_its_source_row(tmp_path):
    result = service.execute(service.sample_request("development/B04"), tmp_path)
    found = service.findings(result)
    assert found and all(item["rule_id"] == "REC001" for item in found)
    assert ("Claims", 4, "paid_loss_to_date") in [(ref["role"], ref["row"], ref["field"]) for ref in found[0]["related"]]
    assert str(service.source_row(result, "Claims", 4)["paid_loss_to_date"]) == "350"
    assert service.source_row(result, "Claims", 99) is None and result.seconds > 0


def test_one_page_summary_reports_published_values_and_escapes_everything(tmp_path):
    from ui import report
    blocked = service.execute(service.sample_request("development/B04"), tmp_path)
    page = report.build(blocked).decode("utf-8")
    assert "Blocked" in page and "650.00" in page and "100.00" in page and "REC001" in page
    assert "Approved changes (0)" in page
    change = {"role": "Claims", "row": 4, "field": "paid_loss_to_date", "replacement": "250", "replacement_type": "number",
              "rationale": "<script>alert(1)</script>", "evidence_ref": "Test only."}
    fixed = service.rerun_with_corrections(blocked, service.build_corrections(blocked, [change], "<b>Reviewer</b>"), tmp_path)
    page = report.build(fixed).decode("utf-8")
    assert "All checks passed" in page and "Approved changes (1)" in page
    assert "<script>" not in page and "&lt;script&gt;" in page and "<b>Reviewer</b>" not in page
    session = service.explanation_start(fixed, tmp_path)
    draft = service.explanation_draft(session, ("response.json", service.demonstration_explanation(session)))
    decided = service.explanation_decide(session, draft, "approve", True, True, REVIEWER, "Test.", "Test only.")
    with_text = report.build(fixed, json.loads(decided["decision_file"].read_text())).decode("utf-8")
    assert "Reviewed summary" in with_text and "Earned premium is CAD 450.00" in with_text
    assert "not a dataset release approval" in with_text and "Reviewed summary" not in page
