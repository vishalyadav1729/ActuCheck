"""Remaining-cohort preparation/reuse/execution guards; no real model calls."""

from copy import deepcopy
from pathlib import Path
import json
import shutil

import pytest

from test_ai_provider import prepared_packet, ClientDouble, raw_response
from test_mapping_format_candidate import m02_pair
from evaluation.ai_e2e import stage_workbooks
from evaluation.ai_remaining import prepare_remaining
from evaluation.ai_report import report
from src.actucheck.ai_contracts import digest, read_json, write_json
from src.actucheck.ai_mapping import approve_mapping
from src.actucheck.ai_workflow import save_draft, review_template
from src.actucheck.provider_formats import wire_request, PROMPT_VERSION
from src.actucheck.provider_mapping_v2 import candidate_wire_request, CANDIDATE_PROMPT_VERSION
from src.actucheck.provider_openai import OpenAIResponseProvider, ProviderFailure, SharedBudget


def setup_sources(tmp_path, prepared_packet):
    parent, pilot = tmp_path / "original", tmp_path / "pilot"
    shutil.copytree(prepared_packet, parent)
    old = read_json(parent / "packet_manifest.json")
    old["ledger_directory"] = str(tmp_path / "ledger")
    (parent / "packet_manifest.json").write_text(json.dumps(old))
    if not (parent / "workbooks").exists():
        stage_workbooks(parent)
    request, response = m02_pair()
    entry = deepcopy(next(e for e in old["entries"] if e["case_id"] == "M02" and e["repetition"] == 1))
    entry["wire_sha256"] = digest(candidate_wire_request(request))
    packet = {**deepcopy(old), "mapping_response_format": "by_column_v2", "prompt_version": CANDIDATE_PROMPT_VERSION,
              "execution_policy": {"max_outputs": 1, "max_attempts": 2}, "entries": [entry], "parent_packet_sha256": digest(old)}
    pilot.mkdir()
    write_json(pilot / "packet_manifest.json", packet)
    auth = read_json(parent / "authorization_template.json")
    auth.update(decision="approve", authorize_api=True, packet_sha256=digest(packet), reviewer="Offline test assertion",
                approved_at="2026-12-26T12:00:00Z", rationale="No external API; temporary fixture only", evidence_ref="Injected HTTP double")
    write_json(pilot / "auth.json", auth)
    folder = pilot / "responses/M02-1"
    provider = OpenAIResponseProvider(pilot, pilot / "auth.json", folder / "provider",
        test_client=ClientDouble([raw_response(response)]), test_counter=lambda wire: 4724)
    provider.mode = "live_model"  # Simulated metadata solely for reuse/report tests; transport is doubled.
    draft = save_draft(folder / "draft", request, provider)
    review = review_template(draft)
    review.update(decision="approve", reviewer="Offline review assertion", approved_at="2026-12-26T12:00:00Z",
                  rationale="Fixture-only review", evidence_ref="Offline independent fixture")
    for choice in review["choices"]: choice["rationale"] = "Explicit offline fixture choice"
    approved = approve_mapping(draft, review, request["source_schema"])
    (folder / "review").mkdir()
    write_json(folder / "review/approved_mapping.json", approved)
    write_json(folder / "review/submitted_review.json", {"draft": draft, "review": review})
    write_json(folder / "review/review_outcome.json", {"status": "recorded", "decision": "approve", "dataset_release_approval": False})
    return parent, pilot, request, response


def test_remaining_packet_is_pending_with_twenty_calls_and_approved_reused_pilot(tmp_path, prepared_packet):
    parent, pilot, _, _ = setup_sources(tmp_path, prepared_packet)
    ledger = Path(read_json(parent / "packet_manifest.json")["ledger_directory"]) / "budget.json"
    before = ledger.read_bytes()
    output = tmp_path / "remaining"
    packet, costs = prepare_remaining(parent, pilot, output, token_counter=lambda wire: 5000)
    assert (costs["planned_new_calls"], costs["mapping_calls"], costs["explanation_calls"]) == (20, 8, 12)
    assert len(packet["reused_outputs"]) == 1 and packet["reused_outputs"][0]["repetition"] == 1
    assert not any(e["case_id"] == "M02" and e["repetition"] == 1 for e in packet["entries"])
    assert ledger.read_bytes() == before
    result = read_json(output / "phase5_results.json")
    assert result["planned_outputs"] == 21 and result["planned_new_calls"] == 20
    assert result["evaluated_outputs"] == 1 and result["human_decisions"]["approved"] == 1
    assert result["human_mapping_review"] == result["human_narrative_review"] == "pending"
    assert result["variability"][0]["completed"] == 1 and result["phase5_complete"] is False
    assert read_json(output / "evaluation_reference.json") == read_json(parent / "evaluation_reference.json")
    for entry in packet["entries"]:
        wire = read_json(output / "cases" / entry["case_id"] / "outbound.json")
        original = read_json(parent / "cases" / entry["case_id"] / "outbound.json")
        assert digest(wire) == entry["wire_sha256"]
        assert (wire == original) == (entry["task"] == "explanation")
    with pytest.raises(ProviderFailure, match="owner_execution_deferred"):
        OpenAIResponseProvider(output, output / "authorization_template.json", tmp_path / "must_not_initialize")
    assert ledger.read_bytes() == before and not (tmp_path / "must_not_initialize").exists()


def test_reused_pilot_tampering_is_rejected_by_report(tmp_path, prepared_packet):
    parent, pilot, _, _ = setup_sources(tmp_path, prepared_packet)
    output = tmp_path / "remaining"
    prepare_remaining(parent, pilot, output, token_counter=lambda wire: 5000)
    path = pilot / "responses/M02-1/draft/draft.json"
    draft = read_json(path)
    draft["model_metadata"]["latency_ms"] += 1
    path.write_text(json.dumps(draft))
    with pytest.raises(ValueError, match="Reused actual draft changed"):
        report(output)


def test_remaining_preparation_requires_exact_human_approved_pilot(tmp_path, prepared_packet):
    parent, pilot, _, _ = setup_sources(tmp_path, prepared_packet)
    path = pilot / "responses/M02-1/review/approved_mapping.json"
    approval = read_json(path)
    approval["review"]["decision"] = "reject"
    path.write_text(json.dumps(approval))
    with pytest.raises(ValueError):
        prepare_remaining(parent, pilot, tmp_path / "remaining", token_counter=lambda wire: 5000)


def test_batch_allows_fixed_repetitions_and_original_explanation_wire(tmp_path, prepared_packet):
    parent, pilot, request, response = setup_sources(tmp_path, prepared_packet)
    output = tmp_path / "remaining"
    packet, _ = prepare_remaining(parent, pilot, output, token_counter=lambda wire: 5000)
    # Narrow this temporary test packet to two identical mapping repeats plus one explanation.
    packet["entries"] = [e for e in packet["entries"] if e["case_id"] == "M02"] + [next(e for e in packet["entries"] if e["case_id"] == "E01")]
    packet["execution_policy"] = {"max_outputs": 3, "max_attempts": 3}
    (output / "packet_manifest.json").write_text(json.dumps(packet))
    auth = read_json(pilot / "auth.json")
    auth["packet_sha256"] = digest(packet)
    write_json(output / "test_auth.json", auth)
    # An explicit simulated resume is confined to the temporary offline fixture.
    write_json(output / "api_execution_resume.json", {**{k: auth[k] for k in ["decision", "reviewer", "approved_at", "rationale", "evidence_ref"]},
        "resume_api": True, "packet_sha256": digest(packet), "hold_sha256": digest(read_json(output / "api_execution_hold.json"))})
    for repeat in range(2):
        client = ClientDouble([raw_response(response)])
        provider = OpenAIResponseProvider(output, output / "test_auth.json", tmp_path / ("repeat" + str(repeat)),
            test_client=client, test_counter=lambda wire: 5000)
        provider.respond(request)
        assert client.calls == [candidate_wire_request(request)]
    blocked = ClientDouble([raw_response(response)])
    provider = OpenAIResponseProvider(output, output / "test_auth.json", tmp_path / "extra", test_client=blocked, test_counter=lambda wire: 5000)
    with pytest.raises(ProviderFailure, match="authorized_evaluation_execution_bound"):
        provider.respond(request)
    assert not blocked.calls
    explanation = read_json(output / "cases/E01/request.json")
    client = ClientDouble([raw_response({"offline": True})])
    provider = OpenAIResponseProvider(output, output / "test_auth.json", tmp_path / "explanation", test_client=client, test_counter=lambda wire: 5000)
    _, metadata = provider.respond(explanation)
    assert client.calls == [wire_request(explanation)] and metadata["prompt_version"] == PROMPT_VERSION


def test_raw_response_rejected_during_normalization_stays_in_mapping_score_denominator(tmp_path, prepared_packet, monkeypatch):
    from scripts import evaluate_ai
    from test_mapping_format_candidate import CASES, case_pair
    parent, pilot, _, _ = setup_sources(tmp_path, prepared_packet)
    output = tmp_path / "remaining"
    packet, _ = prepare_remaining(parent, pilot, output, token_counter=lambda wire: 5000)
    packet["entries"] = [next(e for e in packet["entries"] if e["case_id"] == "M03")]
    packet["execution_policy"] = {"max_outputs": 1, "max_attempts": 2}
    (output / "packet_manifest.json").write_text(json.dumps(packet))
    auth = read_json(pilot / "auth.json")
    auth["packet_sha256"] = digest(packet)
    write_json(output / "test_auth.json", auth)
    write_json(output / "api_execution_resume.json", {**{k: auth[k] for k in ["decision", "reviewer", "approved_at", "rationale", "evidence_ref"]},
        "resume_api": True, "packet_sha256": digest(packet), "hold_sha256": digest(read_json(output / "api_execution_hold.json"))})
    _, response = case_pair(next(c for c in CASES if c["case_id"] == "M03"))
    response["suggestions"]["column_9"]["canonical_field"] = "paid_loss_to_date"
    response["suggestions"]["column_10"]["canonical_field"] = "case_reserve"
    response["unmapped_columns"] = response["unmapped_fields"] = []
    client = ClientDouble([raw_response(response)])

    def injected(directory, authority, folder):
        provider = OpenAIResponseProvider(directory, authority, folder, test_client=client, test_counter=lambda wire: 5000)
        provider.mode = "live_model"  # Simulated reporting metadata; temporary fixture and transport double only.
        return provider

    monkeypatch.setattr(evaluate_ai, "OpenAIResponseProvider", injected)
    assert evaluate_ai.main(["run", "--packet-dir", str(output), "--authorization", str(output / "test_auth.json")]) == 2
    result = read_json(output / "phase5_results.json")
    assert len(client.calls) == 1 and result["execution_errors"] == 1
    assert result["metrics"]["malformed_outputs"] == 1
    assert result["metrics"]["correct_mappings"] == 9  # Reused valid M02 fixture only.
    assert result["metrics"]["missed_mappings"] == 9  # Failed M03 cannot disappear from recall.
    assert result["metrics"]["mapping_recall"]["value"] == 0.5
    assert not (output / "responses/M03-1/draft/draft.json").exists()
    raw_path = output / "responses/M03-1/provider/attempt-002/raw_mapping_response.json"
    # The setup's reused pilot consumed the first temporary-ledger attempt.
    review = {"version": 1, "kind": "failed_mapping_response_review", "decision": "reject", "choices": [],
        "reviewer": "Offline rejection assertion", "approved_at": "2026-12-27T00:00:00Z", "rationale": "Consistency failure only; no field choice",
        "evidence_ref": "Offline test", "packet_sha256": digest(packet), "request_sha256": digest(read_json(output / "cases/M03/request.json")),
        "wire_sha256": packet["entries"][0]["wire_sha256"], "response_sha256": digest(read_json(raw_path))}
    review_path = output / "responses/M03-1/failure_review.json"
    write_json(review_path, review)
    write_json(output / "api_execution_pause.json", {"decision": "hold"})
    rejected = report(output)
    assert rejected["api_execution"] == "owner_paused"
    assert rejected["human_decisions"]["rejected"] == 1
    assert rejected["metrics"] == result["metrics"]
    for bad_change in ({"decision": "approve"}, {"choices": [{"canonical_field": "paid_loss_to_date"}]}, {"response_sha256": "stale"}):
        review_path.write_text(json.dumps({**review, **bad_change}))
        with pytest.raises(ValueError, match="reject the exact retained"):
            report(output)
