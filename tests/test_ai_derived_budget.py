"""Future narrative metadata and allowance integration; synthetic local fixtures only."""

import json
import shutil
from copy import deepcopy

import pytest

from test_ai_provider import prepared_packet
from test_project_budget import install_controls, REVIEW
from src.actucheck.ai_contracts import read_json, write_json, digest, seal_request
from src.actucheck.provider_formats import PROMPT_VERSION, wire_request
from src.actucheck.provider_mapping_v2 import CANDIDATE_PROMPT_VERSION, candidate_wire_request
from src.actucheck.provider_mapping_v3 import PROPOSED_PROMPT_VERSION, proposed_wire_request
from src.actucheck.provider_openai import packet_manifest, SharedBudget, ProviderFailure
from src.actucheck.provider_openai import OpenAIResponseProvider
from src.actucheck.ai_workflow import save_draft
from test_ai_provider import local_packet, ClientDouble, raw_response
from evaluation.ai_e2e import derived_packet


@pytest.mark.parametrize("parent_format", ["array_v1", "by_column_v2", "by_column_v3"])
def test_derived_narrative_resets_mapping_protocol_but_keeps_allowance(tmp_path, prepared_packet, monkeypatch, parent_format):
    parent = tmp_path / "parent"
    shutil.copytree(prepared_packet, parent)
    original = read_json(parent / "packet_manifest.json")
    original["ledger_directory"] = str(tmp_path / "ledger")
    if parent_format != "array_v1":
        entry = deepcopy(next(e for e in original["entries"] if e["case_id"] == "M03"))
        request = read_json(parent / entry["request_path"])
        builder = candidate_wire_request if parent_format == "by_column_v2" else proposed_wire_request
        entry["wire_sha256"] = digest(builder(request))
        original.update(mapping_response_format=parent_format, entries=[entry],
            prompt_version=CANDIDATE_PROMPT_VERSION if parent_format == "by_column_v2" else PROPOSED_PROMPT_VERSION,
            execution_scope="single_mapping_pilot", execution_policy={"max_outputs": 1, "max_attempts": 2})
    original["reused_outputs"] = [{"case_id": "M02", "repetition": 1, "task": "mapping"}]
    (parent / "packet_manifest.json").write_text(json.dumps(original))
    reference = read_json(parent / "evaluation_reference.json")
    gold = next(c for c in reference["cases"] if c.get("reference_case") == "golden")
    request = read_json(parent / "cases" / gold["case_id"] / "request.json")
    field = next(c for c in reference["cases"] if c["case_id"] == "M02")["headers"][9]
    request["facts"].append({"evidence_id": "finding:offline-extra", "kind": "finding",
        "values": {"rule_id": "INT007", "severity": "informational", "explanation": "Offline extra-column fixture"},
        "sources": [{"role": "Policies", "sha256": "a" * 64, "worksheet": "Policies Export", "row": 1, "field": field, "column": 10}]})
    request["evidence_sha256"] = digest(request["facts"])
    request.pop("request_id")
    request = seal_request(request)
    monkeypatch.setattr("evaluation.ai_e2e.explanation_request", lambda path: request)
    directory, controls = install_controls(original)
    with SharedBudget(original).locked() as budget: budget.reserve("earlier_unknown", "earlier-wire")
    output = tmp_path / "narrative"
    result = derived_packet(parent, tmp_path / "offline-mocked-run", output)
    assert packet_manifest(output) == result
    assert result["mapping_response_format"] == "array_v1" and result["prompt_version"] == PROMPT_VERSION
    assert result["reused_outputs"] == [] and result["execution_policy"] == {"max_outputs": 1, "max_attempts": 2}
    assert result["ledger_directory"] == original["ledger_directory"] and result["budget_id"] == original["budget_id"]
    assert read_json(output / "cases/E2E/outbound.json") == wire_request(request)
    assert read_json(output / "authorization_template.json")["authorize_api"] is False
    assert read_json(output / "api_execution_hold.json")["decision"] == "hold"
    # Even a separately authorized mock narrative cannot bypass the existing unknown reservation.
    (directory / "project_api_resume.json").write_text(json.dumps({**REVIEW, "resume_api": True,
        "controls_sha256": digest(controls), "packet_sha256": digest(result)}))
    with SharedBudget(result).locked() as budget:
        with pytest.raises(ProviderFailure, match="project_budget_allowance_cap"):
            budget.reserve(request["request_id"], digest(wire_request(request)))
    assert len(SharedBudget(result).state()["attempts"]) == 1


def test_separately_authorized_narrative_cannot_repeat_by_changing_output_directory(tmp_path, prepared_packet):
    prepared = read_json(prepared_packet / "packet_manifest.json")
    reference = read_json(prepared_packet / "evaluation_reference.json")
    case = next(c for c in reference["cases"] if c.get("reference_case") == "golden")
    entry = next(e for e in prepared["entries"] if e["case_id"] == case["case_id"])
    request = read_json(prepared_packet / entry["request_path"])
    _, packet, directory, auth = local_packet(tmp_path, request)
    packet.update(execution_scope="derived_mapped_narrative", reused_outputs=[],
                  execution_policy={"max_outputs": 1, "max_attempts": 2})
    packet["entries"][0]["task"] = "explanation"
    (directory / "packet_manifest.json").write_text(json.dumps(packet))
    authority = read_json(auth)
    authority["packet_sha256"] = digest(packet)
    auth.write_text(json.dumps(authority))
    install_controls(packet)
    claims = read_json(prepared_packet / entry["expected_path"])["claims"]
    response = {"version": 1, "kind": "explanation_response", "request_id": request["request_id"],
                "evidence_sha256": request["evidence_sha256"], "draft_text": "Offline narrative fixture only.",
                "evidence_refs": sorted({c["evidence_id"] for c in claims}), "claims": claims}
    first = OpenAIResponseProvider(directory, auth, tmp_path / "first", test_client=ClientDouble([raw_response(response)]), test_counter=lambda wire: 1000)
    assert save_draft(tmp_path / "draft", request, first)["response_valid"]
    second_client = ClientDouble([])
    second = OpenAIResponseProvider(directory, auth, tmp_path / "second", test_client=second_client, test_counter=lambda wire: 1000)
    with pytest.raises(ProviderFailure, match="authorized_narrative_already_attempted_or_completed"):
        second.respond(request)
    assert not second_client.calls and len(SharedBudget(packet).state()["attempts"]) == 1
