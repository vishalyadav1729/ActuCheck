"""Exact v3 adapter integration, installed SDK HTTP mock and approval boundaries."""

from copy import deepcopy
import json
from importlib.metadata import version, PackageNotFoundError

import pytest

from src.actucheck.ai_contracts import digest, read_json
from src.actucheck.ai_workflow import save_draft
from src.actucheck.provider_openai import OpenAIResponseProvider, ProviderFailure
from src.actucheck.provider_mapping_v3 import PROPOSED_PROMPT_VERSION, proposed_wire_request
from src.actucheck.provider_formats import DEPENDENCIES
from test_mapping_inventory_proposal import ambiguous_fixture, proposed_fixture
from test_ai_provider import local_packet, ClientDouble, raw_response
from test_project_budget import install_controls
from test_ai_provider import prepared_packet


def v3_packet(tmp_path):
    request, v2 = ambiguous_fixture()
    response = proposed_fixture(request, v2)
    _, packet, directory, auth = local_packet(tmp_path, request)
    old_auth = read_json(auth)
    packet.update(mapping_response_format="by_column_v3", prompt_version=PROPOSED_PROMPT_VERSION,
                  execution_policy={"max_outputs": 1, "max_attempts": 2})
    packet["entries"][0]["task"] = "mapping"
    packet["entries"][0]["wire_sha256"] = digest(proposed_wire_request(request))
    (directory / "packet_manifest.json").write_text(json.dumps(packet))
    auth.write_text(json.dumps({**old_auth, "packet_sha256": digest(packet)}))
    install_controls(packet)
    return request, response, packet, directory, auth, old_auth


def test_v3_requires_new_exact_authorization_and_does_not_accept_old_one(tmp_path):
    _, _, _, directory, auth, old_auth = v3_packet(tmp_path)
    auth.write_text(json.dumps(old_auth))
    with pytest.raises(ProviderFailure, match="stale_authorization"):
        OpenAIResponseProvider(directory, auth, tmp_path / "transport", test_client=ClientDouble([]))
    assert not (tmp_path / "transport").exists()


def test_installed_sdk_v3_adapter_retains_exact_raw_usage_and_normalization(tmp_path, monkeypatch):
    try:
        if version("openai") != DEPENDENCIES["openai"]:
            pytest.skip("Use the pinned SDK in .venv-ai.")
    except PackageNotFoundError:
        pytest.skip("Optional SDK is not installed.")
    import socket
    import httpx2
    from openai import OpenAI
    monkeypatch.setattr(socket, "create_connection", lambda *a, **k: pytest.fail("Network forbidden"))
    request, response, packet, directory, auth, _ = v3_packet(tmp_path)
    calls = []
    def handler(http_request):
        calls.append(json.loads(http_request.content))
        return httpx2.Response(200, json={**raw_response(response), "object": "response", "created_at": 1766678400})
    with httpx2.Client(transport=httpx2.MockTransport(handler)) as transport:
        with OpenAI(api_key="offline-test-no-network", max_retries=0, http_client=transport) as sdk:
            provider = OpenAIResponseProvider(directory, auth, tmp_path / "transport", test_client=sdk, test_counter=lambda wire: 5000)
            draft = save_draft(tmp_path / "draft", request, provider)
    assert calls == [proposed_wire_request(request)]
    assert digest(calls[0]) == packet["entries"][0]["wire_sha256"]
    assert draft["response_valid"] and draft["response"]["unmapped_columns"] == [9, 10]
    assert all(draft["response"]["suggestions"][index]["canonical_field"] is None for index in (8, 9))
    folder = tmp_path / "transport/attempt-001"
    assert read_json(folder / "raw_mapping_response.json") == response
    binding = read_json(folder / "normalization_binding.json")
    assert binding["raw_response_sha256"] == digest(response)
    assert binding["normalized_response_sha256"] == digest(draft["response"])
    assert draft["model_metadata"]["usage"] == {"input_tokens": 1000, "output_tokens": 500}
    assert not (tmp_path / "draft/approved_mapping.json").exists()


@pytest.mark.parametrize("defect", ["legacy", "missing_column", "extra_inventory"])
def test_v3_does_not_repair_old_inconsistent_or_incomplete_responses(tmp_path, defect):
    request, response, _, directory, auth, _ = v3_packet(tmp_path)
    original = deepcopy(response)
    if defect == "legacy":
        _, response = ambiguous_fixture()
        response["unmapped_columns"] = response["unmapped_fields"] = []
    elif defect == "missing_column": response["suggestions"].pop("column_10")
    else: response["unmapped_columns"] = []
    retained = deepcopy(response)
    provider = OpenAIResponseProvider(directory, auth, tmp_path / "transport",
                                      test_client=ClientDouble([raw_response(response)]), test_counter=lambda wire: 5000)
    with pytest.raises(ProviderFailure, match="invalid_mapping_response_format"):
        save_draft(tmp_path / "draft", request, provider)
    assert read_json(tmp_path / "transport/attempt-001/raw_mapping_response.json") == retained
    assert not (tmp_path / "draft/draft.json").exists()


def test_prepare_pilot_is_offline_exact_and_pending_without_rewriting_parent(tmp_path, prepared_packet, monkeypatch):
    from evaluation.ai_mapping_v3 import prepare_m03_pilot
    from src.actucheck.ai_contracts import write_json
    import socket
    monkeypatch.setattr(socket, "create_connection", lambda *a, **k: pytest.fail("Network forbidden"))
    parent = prepared_packet
    packet = read_json(parent / "packet_manifest.json")
    entry = next(e for e in packet["entries"] if e["case_id"] == "M03")
    request = read_json(parent / entry["request_path"])
    proposal = tmp_path / "proposal"
    proposal.mkdir()
    wire = proposed_wire_request(request)
    write_json(proposal / "request.json", request)
    write_json(proposal / "outbound_proposed.json", wire)
    write_json(proposal / "proposal_manifest.json", {"original_packet_sha256": digest(packet), "proposed_M03_wire_sha256": digest(wire)})
    before = (parent / "packet_manifest.json").read_bytes()
    output = tmp_path / "v3-pilot"
    result, costs = prepare_m03_pilot(parent, proposal, output, token_counter=lambda wire: 5114)
    assert result["entries"][0]["wire_sha256"] == digest(wire)
    assert read_json(output / "cases/M03/outbound.json") == wire
    assert read_json(output / "authorization_template.json")["authorize_api"] is False
    assert read_json(output / "api_execution_hold.json")["decision"] == "hold"
    assert costs["new_api_calls"] == 0 and costs["planning_cost_nano_usd"] == 8_335_500
    assert (parent / "packet_manifest.json").read_bytes() == before
    assert read_json(output / "phase5_results.json")["received_model_outputs"] == 0
    with pytest.raises(ValueError, match="fresh directory"):
        prepare_m03_pilot(parent, proposal, output)


def test_preparation_rejects_drift_from_reviewed_wire_before_writing(tmp_path, prepared_packet):
    from evaluation.ai_mapping_v3 import prepare_m03_pilot
    from src.actucheck.ai_contracts import write_json
    packet = read_json(prepared_packet / "packet_manifest.json")
    request = read_json(prepared_packet / next(e for e in packet["entries"] if e["case_id"] == "M03")["request_path"])
    proposal = tmp_path / "proposal"
    proposal.mkdir()
    wire = proposed_wire_request(request)
    write_json(proposal / "request.json", request)
    changed = deepcopy(wire)
    changed["instructions"] += "changed"
    write_json(proposal / "outbound_proposed.json", changed)
    write_json(proposal / "proposal_manifest.json", {"original_packet_sha256": digest(packet), "proposed_M03_wire_sha256": digest(wire)})
    output = tmp_path / "new"
    with pytest.raises(ValueError, match="candidate.*changed"):
        prepare_m03_pilot(prepared_packet, proposal, output)
    assert not output.exists()
