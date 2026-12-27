"""Owner-bound continuation after output failures, never after uncertain spending."""

from copy import deepcopy
import json
import shutil

import pytest

from test_ai_provider import prepared_packet, ClientDouble, raw_response, response_for
from test_mapping_format_candidate import m02_pair
from test_project_budget import REVIEW, install_controls
from src.actucheck.ai_contracts import digest, read_json, write_json
from src.actucheck.provider_openai import OpenAIResponseProvider, ProviderFailure, SharedBudget
from src.actucheck.provider_execution import policy_attempt, ExecutionFailure
from src.actucheck.provider_mapping_v2 import normalize_candidate_response
from scripts import evaluate_ai


def setup(tmp_path, prepared_packet, monkeypatch, responses, *, maximum=2, cases=("M01", "M02")):
    directory = tmp_path / "packet"
    shutil.copytree(prepared_packet, directory)
    packet = read_json(directory / "packet_manifest.json")
    packet["entries"] = [e for e in packet["entries"] if e["case_id"] in cases and e["repetition"] == 1]
    packet["ledger_directory"] = str(tmp_path / "ledger")
    (directory / "packet_manifest.json").write_text(json.dumps(packet))
    policy = {**REVIEW, "version": 1, "kind": "owner_bounded_continuation", "packet_sha256": digest(packet),
              "baseline_shared_attempts": 0, "baseline_attempts_sha256": digest([]), "max_new_attempts": maximum,
              "allowed_entries": packet["entries"], "continue_output_validation": True, "stop_unknown_usage": True}
    write_json(directory / "owner_execution_policy.json", policy)
    auth = {**read_json(directory / "authorization_template.json"), **REVIEW,
            "authorize_api": True, "packet_sha256": digest(packet)}
    write_json(directory / "test_auth.json", auth)
    client = ClientDouble(responses)
    def injected(path, authority, output):
        provider = OpenAIResponseProvider(path, authority, output, test_client=client,
                                         test_counter=lambda wire: 1000, sleep=lambda delay: None)
        provider.mode = "live_model"  # Metadata simulation only; ClientDouble, temporary ledger.
        return provider
    monkeypatch.setattr(evaluate_ai, "OpenAIResponseProvider", injected)
    return directory, packet, policy, client


def valid_second():
    req, response = m02_pair()
    return raw_response(normalize_candidate_response(req, response))


@pytest.mark.parametrize("failure", ["invalid_schema", "invalid_json"])
def test_retains_failed_score_and_continues_unrelated_case(tmp_path, prepared_packet, monkeypatch, failure):
    raw = raw_response({"version": 1})
    if failure == "invalid_json": raw["output"][0]["content"][0]["text"] = "{invalid json"
    directory, packet, _, client = setup(tmp_path, prepared_packet, monkeypatch, [raw, valid_second()])
    args = ["run", "--packet-dir", str(directory), "--authorization", str(directory / "test_auth.json"), "--continue-output-validation"]
    assert evaluate_ai.main(args) == 1
    assert len(client.calls) == 2
    result = read_json(directory / "phase5_results.json")
    assert result["received_model_outputs"] == 2 and result["usable_outputs"] == 1
    assert result["metrics"]["correct_mappings"] == 9 and result["metrics"]["missed_mappings"] == 9
    assert result["metrics"]["malformed_outputs"] == 1
    assert result["cases"][1]["model_metadata"]["generation_settings"]["manual_retries"] == 0
    assert read_json(directory / "responses/M01-1/failure.json")["continuation"] == "unrelated_authorized_cases_only"
    assert not (directory / "responses/M01-1/review/approved_mapping.json").exists()
    before = read_json(directory / "phase5_results.json")["cases"][0]["score"]
    assert evaluate_ai.main(args) == 1 and len(client.calls) == 2
    assert read_json(directory / "phase5_results.json")["cases"][0]["score"] == before
    assert all(a["execution_entry_id"] in ("M01-1", "M02-1") for a in SharedBudget(packet).state()["attempts"])


@pytest.mark.parametrize("kind", ["timeout", "authentication", "billing", "missing_usage", "scope"])
def test_stops_before_unrelated_call_for_non_output_failures(tmp_path, prepared_packet, monkeypatch, kind):
    raw = raw_response({"version": 1})
    if kind == "missing_usage": raw.pop("usage")
    if kind in ("timeout", "authentication", "billing"):
        name = {"timeout": "APITimeoutError", "authentication": "AuthenticationError", "billing": "RateLimitError"}[kind]
        error = type(name, (Exception,), {})()
        if kind != "timeout": error.status_code = 401 if kind == "authentication" else 429
        raw = error
    directory, packet, _, client = setup(tmp_path, prepared_packet, monkeypatch, [raw, valid_second()])
    if kind == "scope":
        packet["entries"][0]["wire_sha256"] = "unexpected"
        (directory / "packet_manifest.json").write_text(json.dumps(packet))
        for name in ["owner_execution_policy.json", "test_auth.json"]:
            doc = read_json(directory / name); doc["packet_sha256"] = digest(packet)
            if name == "owner_execution_policy.json": doc["allowed_entries"] = packet["entries"]
            (directory / name).write_text(json.dumps(doc))
    args = ["run", "--packet-dir", str(directory), "--authorization", str(directory / "test_auth.json"), "--continue-output-validation"]
    assert evaluate_ai.main(args) == 2
    assert len(client.calls) == (0 if kind == "scope" else 1)
    assert not (directory / "responses/M02-1").exists()
    assert read_json(directory / "responses/M01-1/failure.json")["continuation"] == "stop"


def test_budget_failure_does_not_submit_or_continue(tmp_path, prepared_packet, monkeypatch):
    directory, packet, _, client = setup(tmp_path, prepared_packet, monkeypatch, [valid_second()])
    ledger, _ = install_controls(packet)
    write_json(ledger / "billing_evidence.json", {"confirmed_attempt_charges": [],
        "known_fees": [{"nano_usd": 106_500_001, "evidence_ref": "Offline boundary fee"}]})
    assert evaluate_ai.main(["run", "--packet-dir", str(directory), "--authorization", str(directory / "test_auth.json"), "--continue-output-validation"]) == 2
    assert not client.calls and (ledger / "budget_halt.json").exists()
    assert not (directory / "responses/M02-1").exists()


def test_one_attempt_bound_is_persistent_even_after_invalid_output(tmp_path, prepared_packet, monkeypatch):
    directory, packet, policy, _ = setup(tmp_path, prepared_packet, monkeypatch, [raw_response({"version": 1})], maximum=1)
    evaluate_ai.main(["run", "--packet-dir", str(directory), "--authorization", str(directory / "test_auth.json"), "--max-new-outputs", "1"])
    state = SharedBudget(packet).state()
    with pytest.raises(ExecutionFailure, match="owner_execution_attempt_limit"):
        policy_attempt(policy, packet, state, "M01-1", packet["entries"][0]["request_id"], packet["entries"][0]["wire_sha256"])


def test_continuation_cannot_be_enabled_without_owner_decision(tmp_path, prepared_packet, monkeypatch):
    directory, _, _, client = setup(tmp_path, prepared_packet, monkeypatch, [])
    (directory / "owner_execution_policy.json").unlink()
    assert evaluate_ai.main(["run", "--packet-dir", str(directory), "--authorization",
        str(directory / "test_auth.json"), "--continue-output-validation"]) == 3
    assert not client.calls


def test_v2_normalization_failure_continues_without_repair(tmp_path, prepared_packet, monkeypatch):
    from test_mapping_format_candidate import CASES, case_pair
    from src.actucheck.provider_mapping_v2 import candidate_wire_request, CANDIDATE_PROMPT_VERSION
    _, first = case_pair(next(c for c in CASES if c["case_id"] == "M01"))
    first["unmapped_fields"] = ["policy_id"]  # Inconsistent with unambiguous per-column targets.
    _, second = m02_pair()
    directory, packet, policy, client = setup(tmp_path, prepared_packet, monkeypatch, [raw_response(first), raw_response(second)])
    packet.update(mapping_response_format="by_column_v2", prompt_version=CANDIDATE_PROMPT_VERSION,
                  execution_scope="remaining_revised_evaluation", execution_policy={"max_outputs": 2, "max_attempts": 4})
    for entry in packet["entries"]: entry["wire_sha256"] = digest(candidate_wire_request(read_json(directory / entry["request_path"])))
    (directory / "packet_manifest.json").write_text(json.dumps(packet))
    for name in ["owner_execution_policy.json", "test_auth.json"]:
        doc = read_json(directory / name); doc["packet_sha256"] = digest(packet)
        if name.startswith("owner"): doc["allowed_entries"] = packet["entries"]
        (directory / name).write_text(json.dumps(doc))
    assert evaluate_ai.main(["run", "--packet-dir", str(directory), "--authorization", str(directory / "test_auth.json"), "--continue-output-validation"]) == 1
    assert len(client.calls) == 2
    raw = directory / "responses/M01-1/provider/attempt-001/raw_mapping_response.json"
    assert read_json(raw) == first
    assert not (directory / "responses/M01-1/draft/draft.json").exists()
    result = read_json(directory / "phase5_results.json")
    assert result["cases"][0]["score"]["status"] == "malformed" and result["usable_outputs"] == 1


def test_malformed_explanation_is_retained_in_accuracy_denominator(tmp_path, prepared_packet, monkeypatch):
    packet = read_json(prepared_packet / "packet_manifest.json")
    second = next(e for e in packet["entries"] if e["case_id"] == "E02")
    request = read_json(prepared_packet / second["request_path"])
    claims = read_json(prepared_packet / second["expected_path"])["claims"]
    good = {"version": 1, "kind": "explanation_response", "request_id": request["request_id"],
            "evidence_sha256": request["evidence_sha256"], "draft_text": "Offline explanation fixture.",
            "evidence_refs": sorted({c["evidence_id"] for c in claims}), "claims": claims}
    malformed = raw_response({}); malformed["output"][0]["content"][0]["text"] = "{invalid"
    directory, _, _, client = setup(tmp_path, prepared_packet, monkeypatch, [malformed, raw_response(good)], cases=("E01", "E02"))
    assert evaluate_ai.main(["run", "--packet-dir", str(directory), "--authorization", str(directory / "test_auth.json"), "--continue-output-validation"]) == 1
    result = read_json(directory / "phase5_results.json")
    assert len(client.calls) == 2 and result["cases"][0]["score"]["status"] == "malformed"
    accuracy = result["metrics"]["required_narrative_claim_accuracy"]
    assert accuracy["numerator"] == len(claims) and accuracy["denominator"] > len(claims)


def test_review_pack_separates_references_outputs_and_unapproved_choices(tmp_path, prepared_packet, monkeypatch):
    from evaluation.ai_review_pack import build_review_pack
    from hashlib import sha256
    directory, _, _, _ = setup(tmp_path, prepared_packet, monkeypatch, [raw_response({"version": 1}), valid_second()])
    evaluate_ai.main(["run", "--packet-dir", str(directory), "--authorization", str(directory / "test_auth.json"), "--continue-output-validation"])
    output = tmp_path / "review-pack"
    pack = build_review_pack(output, {"offline_fixture": directory}, source_evidence=[directory / "not_obtained.json"])
    assert pack["phase5_complete"] is False and pack["new_human_approvals"] == []
    assert pack["references"][0]["independent_approval"] == "candidate_pending_independent_review"
    assert len(pack["actual_outputs"]) == 2 and pack["source_layout_evidence"][0]["status"] == "not_yet_available"
    assert pack["packet_reports"]["offline_fixture"]["report"]["file_sha256"] == "sha256:" + sha256((directory / "phase5_results.json").read_bytes()).hexdigest()
    assert read_json(output / "pending_human_choices.json")["recorded_owner_decisions"] == []
