"""Offline interface/workflow verification. These are not live-model quality tests."""

import json
import os
import shutil
import subprocess
import sys
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

import pytest
from openpyxl import load_workbook

from scripts.demo_ai_workflow import fixed_mapping_response, renamed_workbook, reviewer
from src.actucheck import ai_explanations as explanations
from src.actucheck import ai_mapping as mapping
from src.actucheck.ai_contracts import FileResponseDouble, digest, read_json, write_json
from src.actucheck.ai_workflow import load_draft, make_draft, review_template, save_draft
from test_cli import FIXTURES, ROOT, report_rows, run_cli


REFERENCE = json.loads((FIXTURES / "ai_offline/reference_v1.json").read_text())


def call(*args):
    return subprocess.run([sys.executable, *map(str, args)], cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"})


def mapping_bundle(case):
    schema = mapping.source_schema(case["role"], case["worksheet"], [(name, "s") for name, _ in case["columns"]])
    request = mapping.mapping_request(schema)
    response = fixed_mapping_response(case, request)
    draft = make_draft(request, response, {"provider": "offline_test_double", "model": "fixed-response"})
    review = {**review_template(draft), **reviewer()}
    review["choices"] = [{"source_column": column, "source_name": name, "canonical_field": target,
                          "rationale": case["evidence"]} for column, (name, target) in enumerate(case["columns"], 1)]
    return request, response, draft, review


@pytest.mark.parametrize("case", REFERENCE["cases"], ids=lambda case: case["case_id"])
def test_manually_specified_schema_expectations(case, tmp_path):
    request, response, draft, review = mapping_bundle(case)
    assert draft["response_valid"]
    assert draft["status"] == "draft_awaiting_human_review"
    assert response["unmapped_columns"] == sorted(case["ambiguous_columns"] + case["unmappable_columns"])
    if case["missing_required_fields"]:
        with pytest.raises(ValueError, match="required canonical"):
            mapping.approve_mapping(draft, review, request["source_schema"])
    else:
        approved = mapping.approve_mapping(draft, review, request["source_schema"])
        path = tmp_path / "mapping.json"
        write_json(path, approved)
        columns, metadata = mapping.load_approved(path, request["source_schema"])
        assert columns == {target: index for index, (_, target) in enumerate(case["columns"], 1) if target is not None}
        assert metadata["status"] == "accepted"


def test_high_model_confidence_does_not_resolve_ambiguity():
    request, response, draft, _ = mapping_bundle(REFERENCE["cases"][1])
    assert response["suggestions"][8]["confidence"] == 0.99
    review = {**review_template(draft), **reviewer()}
    for choice in review["choices"]:
        choice["rationale"] = "Review assertion"
    with pytest.raises(ValueError, match="required canonical"):
        mapping.approve_mapping(draft, review, request["source_schema"])


@pytest.mark.parametrize("failure", ["missing_field", "duplicate_target", "wrong_role", "source_name", "timestamp", "version", "draft", "schema"])
def test_mapping_approval_rejects_invalid_or_stale_choices(failure):
    request, _, draft, review = mapping_bundle(REFERENCE["cases"][0])
    schema = deepcopy(request["source_schema"])
    if failure == "missing_field": review["choices"][0]["canonical_field"] = None
    if failure == "duplicate_target": review["choices"][1]["canonical_field"] = "policy_id"
    if failure == "wrong_role": review["choices"][1]["canonical_field"] = "claim_id"
    if failure == "source_name": review["choices"][0]["source_name"] = "Wrong header"
    if failure == "timestamp": review["approved_at"] = "2026-12-25T12:00:00"
    if failure == "version": review["mapping_version"] = "new-version"
    if failure == "draft": review["draft_sha256"] = "sha256:" + "0" * 64
    if failure == "schema": schema["columns"][0]["name"] = "Changed source column"
    with pytest.raises(ValueError):
        mapping.approve_mapping(draft, review, schema)


@pytest.mark.parametrize("failure", ["version", "binding", "extra", "missing", "column", "role", "confidence", "unmapped"])
def test_malformed_mapping_responses_remain_unapproved_drafts(failure):
    request, response, _, _ = mapping_bundle(REFERENCE["cases"][0])
    if failure == "version": response["version"] = True
    if failure == "binding": response["schema_sha256"] = "sha256:" + "0" * 64
    if failure == "extra": response["execute_code"] = "not permitted"
    if failure == "missing": del response["suggestions"][0]["evidence"]
    if failure == "column": response["suggestions"][0]["source_column"] = 100
    if failure == "role": response["suggestions"][0]["canonical_field"] = "paid_loss_to_date"
    if failure == "confidence": response["suggestions"][0]["confidence"] = 2
    if failure == "unmapped": response["unmapped_columns"] = []
    draft = make_draft(request, response, {"provider": "offline_test_double"})
    assert not draft["response_valid"]
    assert draft["issues"][0]["code"] == "AI_MALFORMED_RESPONSE"
    assert draft["response"] == response


@pytest.mark.parametrize("raw", ['{"version":1,"version":2}', '{"value": NaN}', 'not json'])
def test_bad_json_is_retained_as_offline_evidence(raw, tmp_path):
    request, _, _, _ = mapping_bundle(REFERENCE["cases"][0])
    path = tmp_path / "response.json"
    path.write_text(raw)
    draft = save_draft(tmp_path / "draft", request, FileResponseDouble(path))
    assert not draft["response_valid"]
    assert (tmp_path / "draft/raw_response.txt").read_text() == raw
    assert load_draft(tmp_path / "draft") == draft


@pytest.fixture(scope="module")
def offline_demo(tmp_path_factory):
    path = tmp_path_factory.mktemp("ai-demo") / "demo"
    completed = call("scripts/demo_ai_workflow.py", "--output-dir", path)
    assert completed.returncode == 0, completed.stderr
    return path


def mapped_arguments(demo, output, policies=None, policies_mapping=None):
    args = ["-m", "src.actucheck"]
    for case in REFERENCE["cases"][:3]:
        folder, role = demo / case["case_id"], case["role"].lower()
        workbook = policies if role == "policies" and policies else folder / (case["role"] + ".xlsx")
        approval = policies_mapping if role == "policies" and policies_mapping else folder / "decision/approved_mapping.json"
        args.extend(["--" + role, workbook, "--" + role + "-sheet", case["worksheet"], "--" + role + "-mapping", approval])
    return [*args, "--portfolio", "DEMO_AUTO", "--month", "2025-01", "--reconcile", "--output-dir", output]


def test_real_cli_mapping_provenance_and_exact_amounts(offline_demo):
    result = read_json(offline_demo / "offline_demo_results.json")
    evidence = read_json(offline_demo / "run/evidence.json")
    assert result["classification"] == "offline_workflow_test"
    assert result["live_ai_quality"] == "not_evaluated"
    assert result["verified_cents"] == REFERENCE["golden_expected_cents"]
    assert result["dataset_status"] == "provisional"
    assert set(evidence["schema_mappings"]) == {"Policies", "Claims", "Controls"}
    claims = [r for r in evidence["records"] if r["source"]["role"] == "Claims"]
    assert len(claims) == 4 and claims[2]["source"]["worksheet"] == "Loss Export"
    assert claims[2]["columns"]["paid_loss_to_date"] == 9
    choices = evidence["schema_mappings"]["Claims"]["document"]["review"]["choices"]
    assert choices[8]["source_name"] == "Balance A" and choices[8]["canonical_field"] == "paid_loss_to_date"
    audit = report_rows(offline_demo / "run/Audit_Trail.xlsx")
    assert len(audit["Mappings"]) == 3
    assert len(audit["Original_Rows"]) == 15
    draft = (offline_demo / "S01/draft/Draft_Review.html").read_text()
    assert "<script>note</script>" not in draft and "&lt;script&gt;" in draft
    assert all(record["source"]["sha256"] == sha256((offline_demo / "S02/Claims.xlsx").read_bytes()).hexdigest() for record in claims)


@pytest.mark.parametrize("failure", ["draft_only", "unapproved", "tampered", "schema_drift"])
def test_cli_rejects_unapproved_and_stale_mappings(offline_demo, tmp_path, failure):
    approval = offline_demo / "S01/decision/approved_mapping.json"
    policies = offline_demo / "S01/Policies.xlsx"
    args = mapped_arguments(offline_demo, tmp_path / "run")
    if failure == "draft_only":
        args[args.index("--policies-mapping") + 1] = offline_demo / "S01/draft/draft.json"
    elif failure == "unapproved":
        index = args.index("--policies-mapping")
        del args[index:index + 2]
    elif failure == "tampered":
        changed = read_json(approval)
        changed["review"]["choices"][0]["canonical_field"] = "term_id"
        approval = tmp_path / "changed.json"
        write_json(approval, changed)
        args[args.index("--policies-mapping") + 1] = approval
    else:
        new_path = tmp_path / "Policies.xlsx"
        shutil.copyfile(policies, new_path)
        book = load_workbook(new_path)
        book["Policy Export"]["A1"] = "Changed Contract Ref"
        book.save(new_path); book.close()
        args[args.index("--policies") + 1] = new_path
    completed = call(*args)
    assert completed.returncode == 2, completed.stderr
    findings = report_rows(tmp_path / "run/Exception_Report.xlsx")["Findings"]
    assert any(row["rule_id"] == ("INT004" if failure == "unapproved" else "MAP001") for row in findings)
    if failure != "unapproved":
        assert read_json(tmp_path / "run/evidence.json")["schema_mappings"]["Policies"]["status"] == "rejected"


def test_mapping_approval_is_part_of_dataset_version(offline_demo, tmp_path):
    original = read_json(offline_demo / "S01/decision/approved_mapping.json")
    review = original["review"]
    review["rationale"] = "Different source-supported reviewer decision version."
    changed = mapping.approve_mapping(original["draft"], review, original["draft"]["request"]["source_schema"])
    path = tmp_path / "mapping.json"
    write_json(path, changed)
    previous = read_json(offline_demo / "run/run_receipt.json")["dataset_version"]
    release = {"version": 1, "dataset_version": previous, "acknowledged_reviews": [], **reviewer()}
    release_path = tmp_path / "release.json"
    write_json(release_path, release)
    args = mapped_arguments(offline_demo, tmp_path / "run", policies_mapping=path)
    completed = call(*args, "--release-approval", release_path)
    assert completed.returncode == 2
    receipt = read_json(tmp_path / "run/run_receipt.json")
    assert receipt["dataset_version"] != previous and receipt["dataset_status"] == "provisional"
    assert any(row["rule_id"] == "APR001" for row in report_rows(tmp_path / "run/Exception_Report.xlsx")["Findings"])


def test_mapped_inputs_support_existing_bound_corrections(offline_demo, tmp_path):
    source = tmp_path / "Policies.xlsx"
    shutil.copyfile(offline_demo / "S01/Policies.xlsx", source)
    book = load_workbook(source)
    book["Policy Export"]["H4"] = None
    book.save(source); book.close()
    correction = {"version": 1, "corrections": [{"action_id": "offline-missing-premium", "workbook_role": "Policies",
                  "input_sha256": sha256(source.read_bytes()).hexdigest(), "worksheet": "Policy Export", "row": 4,
                  "field": "earned_premium", "original_value": None, "replacement_value": 150, **reviewer()}]}
    correction["corrections"][0].pop("decision")
    path = tmp_path / "correction.json"
    write_json(path, correction)
    completed = call(*mapped_arguments(offline_demo, tmp_path / "run", policies=source), "--corrections", path)
    assert completed.returncode == 0, completed.stderr
    rows = report_rows(tmp_path / "run/Reconciliation_Report.xlsx")["Financial"]
    assert next(row for row in rows if row["metric"] == "earned_premium")["verified_cents"] == 45000
    assert len(report_rows(tmp_path / "run/Audit_Trail.xlsx")["Actions"]) == 1
    book = load_workbook(source); assert book["Policy Export"]["H4"].value is None; book.close()


@pytest.fixture(scope="module")
def blocked_request(tmp_path_factory):
    directory = tmp_path_factory.mktemp("ai-blocked") / "run"
    result = run_cli(FIXTURES / "development/B04", directory, ["--reconcile"])
    assert result.returncode == 2
    return explanations.explanation_request(directory), directory


def blocked_response(request):
    expected = REFERENCE["b04_explanation_expected"]
    return {"version": 1, "kind": "explanation_response", "request_id": request["request_id"],
            "evidence_sha256": request["evidence_sha256"],
            "draft_text": "Paid is CAD 650.00 against CAD 550.00; the difference is CAD 100.00 (variance). The finding is blocking.",
            "evidence_refs": ["financial:paid_loss_to_date", "finding:0001"],
            "claims": [{"evidence_id": "financial:paid_loss_to_date", "field": key, "value": expected[key]}
                       for key in ("verified_cents", "control_cents", "variance_cents", "status", "currency")]
                      + [{"evidence_id": "finding:0001", "field": "severity", "value": expected["severity"]}]}


def test_explanation_uses_verified_blocked_results_without_paths(blocked_request):
    request, _ = blocked_request
    assert explanations.check_response(request, blocked_response(request)) == []
    assert "C:\\Users" not in json.dumps(request)
    money = next(f for f in request["facts"] if f["evidence_id"] == "financial:paid_loss_to_date")
    assert money["values"]["verified_cents"] == 65000
    assert money["sources"][0]["worksheet"] == "Claims"


@pytest.mark.parametrize("field,value", [("verified_cents", 650), ("variance_cents", -10000), ("currency", "USD"),
                                         ("status", "matched"), ("severity", "review"), ("verified_cents", True)])
def test_incorrect_structured_narrative_claims_cannot_be_approved(blocked_request, field, value):
    request, _ = blocked_request
    response = blocked_response(request)
    next(item for item in response["claims"] if item["field"] == field)["value"] = value
    draft = make_draft(request, response, {"provider": "offline_test_double"})
    assert any(issue["code"] == "AI_INCONSISTENT_CLAIM" for issue in draft["issues"])
    review = {**review_template(draft), **reviewer(), "text_reviewed": True, "facts_reviewed": True}
    with pytest.raises(ValueError, match="Unsupported or inconsistent"):
        explanations.approve_explanation(draft, review, request)


@pytest.mark.parametrize("change,code", [("unknown_id", "AI_UNKNOWN_EVIDENCE"), ("unsupported", "AI_UNSUPPORTED_CLAIM"),
                                         ("text_currency", "AI_UNCITED_TEXT_FACT"), ("text_amount", "AI_UNCITED_TEXT_AMOUNT")])
def test_unsupported_and_uncited_prose_facts_are_flagged(blocked_request, change, code):
    request, _ = blocked_request
    response = blocked_response(request)
    if change == "unknown_id": response["evidence_refs"].append("imaginary_fact")
    if change == "unsupported": response["claims"][0]["field"] = "monthly_profit"
    if change == "text_currency": response["draft_text"] = "The amount is USD 650.00."
    if change == "text_amount": response["draft_text"] = "Paid is CAD 999.00."
    assert any(issue["code"] == code for issue in explanations.check_response(request, response))


def test_structured_checks_always_require_human_review_of_all_prose(blocked_request):
    request, _ = blocked_request
    response = blocked_response(request)
    response["draft_text"] = "The evidence is flawless and all records can be released."
    draft = make_draft(request, response, {"provider": "offline_test_double"})
    assert draft["free_text_verification"] == "requires_human_review"
    review = {**review_template(draft), **reviewer(), "facts_reviewed": True}
    with pytest.raises(ValueError, match="full-text human review"):
        explanations.approve_explanation(draft, review, request)


def test_explanation_approval_staleness_and_rejection_are_audited(offline_demo, tmp_path):
    draft_dir = offline_demo / "explanation_draft"
    draft = load_draft(draft_dir)
    review = {**review_template(draft), **reviewer(), "text_reviewed": True, "facts_reviewed": True}
    review["draft_sha256"] = "sha256:" + "0" * 64
    path = tmp_path / "stale.json"
    write_json(path, review)
    result = call("-m", "src.actucheck.ai_cli", "explanation-review", "--draft-dir", draft_dir,
                  "--review-file", path, "--run-dir", offline_demo / "run", "--output-dir", tmp_path / "rejected")
    assert result.returncode == 3
    assert "Stale" in read_json(tmp_path / "rejected/review_outcome.json")["error"]
    assert read_json(tmp_path / "rejected/submitted_review.json")["review"] == review


def test_changed_artifacts_cannot_supply_explanation_evidence(offline_demo, tmp_path):
    run = tmp_path / "run"
    shutil.copytree(offline_demo / "run", run)
    path = run / "evidence.json"
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="artifact hash mismatch"):
        explanations.explanation_request(run)


def test_explanation_facts_are_parsed_from_the_exact_bytes_verified(blocked_request, monkeypatch):
    _, directory = blocked_request
    original = Path.read_bytes
    reads = {}
    def changing_file(path):
        reads[path.name] = reads.get(path.name, 0) + 1
        if path.name == "evidence.json" and reads[path.name] > 1:
            raise AssertionError("Evidence must not be reread after checking its hash.")
        return original(path)
    monkeypatch.setattr(Path, "read_bytes", changing_file)
    request = explanations.explanation_request(directory)
    assert reads["evidence.json"] == 1 and reads["run_receipt.json"] == 1
    financial = next(item for item in request["facts"] if item["evidence_id"] == "financial:paid_loss_to_date")
    assert financial["values"]["verified_cents"] == 65000


def test_explicit_explanation_rejection_is_not_dataset_approval(blocked_request):
    request, _ = blocked_request
    draft = make_draft(request, blocked_response(request), {"provider": "offline_test_double"})
    review = {**review_template(draft), **reviewer(), "decision": "reject"}
    decision = explanations.approve_explanation(draft, review, request)
    assert decision["status"] == "rejected" and decision["dataset_release_approval"] is False


@pytest.mark.parametrize("failure", ["version", "binding", "unknown_field", "no_refs", "no_claims", "duplicate_claim", "amount_float"])
def test_malformed_explanation_responses_are_retained_for_review(blocked_request, failure):
    request, _ = blocked_request
    response = blocked_response(request)
    if failure == "version": response["version"] = 2
    if failure == "binding": response["evidence_sha256"] = "stale"
    if failure == "unknown_field": response["python_code"] = "not permitted"
    if failure == "no_refs": response["evidence_refs"] = []
    if failure == "no_claims": response["claims"] = []
    if failure == "duplicate_claim": response["claims"].append(deepcopy(response["claims"][0]))
    if failure == "amount_float": response["claims"][0]["value"] = 65000.0
    draft = make_draft(request, response, {"provider": "offline_test_double", "model": "incorrect-response"})
    assert not draft["response_valid"]
    assert draft["response"] == response
    assert any(issue["code"] == "AI_MALFORMED_RESPONSE" for issue in draft["issues"])


def test_indeterminate_amount_cannot_be_invented(tmp_path):
    directory = tmp_path / "run"
    result = run_cli(FIXTURES / "development/B05", directory, ["--reconcile"])
    assert result.returncode == 2
    request = explanations.explanation_request(directory)
    response = {"version": 1, "kind": "explanation_response", "request_id": request["request_id"],
                "evidence_sha256": request["evidence_sha256"], "draft_text": "A draft to review.",
                "evidence_refs": ["financial:case_reserve"],
                "claims": [{"evidence_id": "financial:case_reserve", "field": "verified_cents", "value": 0}]}
    issues = explanations.check_response(request, response)
    assert any(issue["code"] == "AI_INCONSISTENT_CLAIM" and issue["expected"] is None for issue in issues)


def test_approved_explanation_retains_request_response_metadata_and_review(offline_demo):
    decision = read_json(offline_demo / "explanation_decision/explanation_decision.json")
    assert decision["status"] == "human_approved_draft"
    assert decision["dataset_release_approval"] is False
    assert decision["draft"]["model_metadata"]["execution_mode"] == "offline_workflow_test"
    assert decision["review"]["reviewer"] == "Synthetic offline demonstration reviewer"
    assert decision["draft"]["request"]["request_id"] == decision["draft"]["response"]["request_id"]


def test_changed_deterministic_run_rejects_prior_explanation_review(offline_demo, tmp_path):
    draft = load_draft(offline_demo / "explanation_draft")
    review = {**review_template(draft), **reviewer(), "text_reviewed": True, "facts_reviewed": True}
    # A real completed run has a different scope/version from the demonstration.
    result = run_cli(FIXTURES / "golden", tmp_path / "new-run", ["--reconcile"])
    assert result.returncode == 0
    current = explanations.explanation_request(tmp_path / "new-run")
    with pytest.raises(ValueError, match="Stale explanation approval"):
        explanations.approve_explanation(draft, review, current)


def test_formulas_stay_invalid_in_mapped_required_cells(offline_demo, tmp_path):
    source = tmp_path / "Policies.xlsx"
    shutil.copyfile(offline_demo / "S01/Policies.xlsx", source)
    book = load_workbook(source)
    book["Policy Export"]["H4"] = "=100+50"
    book.save(source); book.close()
    before = sha256(source.read_bytes()).hexdigest()
    completed = call(*mapped_arguments(offline_demo, tmp_path / "run", policies=source))
    assert completed.returncode == 2
    findings = report_rows(tmp_path / "run/Exception_Report.xlsx")["Findings"]
    assert any(row["rule_id"] == "VAL002" and row["excel_column"] == 8 for row in findings)
    assert sha256(source.read_bytes()).hexdigest() == before


def test_local_ai_modules_have_no_live_client_imports():
    import ast
    forbidden = {"openai", "requests", "httpx", "urllib", "socket", "subprocess"}
    for path in (ROOT / "src/actucheck").glob("ai_*.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            names = [n.name for n in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            assert not any(name.split(".")[0] in forbidden for name in names)
