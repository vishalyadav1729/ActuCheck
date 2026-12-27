"""Exact-authorized mapping pilot integration; all HTTP and ledgers are local doubles."""

from copy import deepcopy
from importlib.metadata import version, PackageNotFoundError
import json

import pytest

from test_ai_provider import local_packet, ClientDouble, raw_response, RateLimitError
from test_mapping_format_candidate import m02_pair
from src.actucheck.ai_contracts import digest, read_json, write_json
from src.actucheck.ai_workflow import save_draft
from src.actucheck.provider_formats import DEPENDENCIES, wire_request
from src.actucheck.provider_mapping_v2 import CANDIDATE_PROMPT_VERSION, candidate_wire_request
from src.actucheck.provider_openai import OpenAIResponseProvider, ProviderFailure, SharedBudget


def pilot_packet(tmp_path):
    request, response = m02_pair()
    _, packet, directory, auth = local_packet(tmp_path, request)
    old_authority = read_json(auth)
    packet.update(prompt_version=CANDIDATE_PROMPT_VERSION, mapping_response_format="by_column_v2",
                  execution_policy={"max_outputs": 1, "max_attempts": 2})
    packet["entries"][0].update(task="mapping", wire_sha256=digest(candidate_wire_request(request)))
    (directory / "packet_manifest.json").write_text(json.dumps(packet))
    authority = {**old_authority, "packet_sha256": digest(packet)}
    auth.write_text(json.dumps(authority))
    return request, response, packet, directory, auth, old_authority


def test_installed_sdk_pilot_retains_raw_and_normalized_evidence(tmp_path, monkeypatch):
    try:
        if version("openai") != DEPENDENCIES["openai"]:
            pytest.skip("Use the pinned SDK in .venv-ai.")
    except PackageNotFoundError:
        pytest.skip("Optional SDK is not installed.")
    import socket
    import httpx2
    from openai import OpenAI
    monkeypatch.setattr(socket, "create_connection", lambda *a, **k: pytest.fail("Network forbidden"))
    request, response, packet, directory, auth, _ = pilot_packet(tmp_path)
    calls = []

    def handler(http_request):
        calls.append(json.loads(http_request.content))
        assert str(http_request.url) == "https://api.openai.com/v1/responses"
        return httpx2.Response(200, json={**raw_response(response), "object": "response", "created_at": 1766678400})

    with httpx2.Client(transport=httpx2.MockTransport(handler)) as transport:
        with OpenAI(api_key="offline-test-no-network", max_retries=0, http_client=transport) as sdk:
            provider = OpenAIResponseProvider(directory, auth, tmp_path / "provider", test_client=sdk, test_counter=lambda wire: 4724)
            draft = save_draft(tmp_path / "draft", request, provider)
    assert calls == [candidate_wire_request(request)]
    assert draft["response_valid"] and len(draft["response"]["suggestions"]) == 10
    assert draft["response"]["suggestions"][-1]["canonical_field"] is None
    assert draft["model_metadata"]["prompt_version"] == CANDIDATE_PROMPT_VERSION
    assert read_json(tmp_path / "provider/attempt-001/raw_mapping_response.json") == response
    assert read_json(tmp_path / "provider/attempt-001/normalized_mapping_response.json") == draft["response"]
    binding = read_json(tmp_path / "provider/attempt-001/normalization_binding.json")
    assert binding["wire_sha256"] == packet["entries"][0]["wire_sha256"]
    assert binding["raw_response_sha256"] == digest(response)
    assert binding["normalized_response_sha256"] == digest(draft["response"])
    assert SharedBudget(packet).state()["attempts"][0]["packet_sha256"] == digest(packet)
    assert not (tmp_path / "draft/approved_mapping.json").exists()


def test_original_packet_authority_cannot_authorize_changed_wire(tmp_path):
    request, _, packet, directory, auth, original_authority = pilot_packet(tmp_path)
    auth.write_text(json.dumps(original_authority))
    assert digest(wire_request(request)) != packet["entries"][0]["wire_sha256"]
    with pytest.raises(ProviderFailure, match="stale_authorization"):
        OpenAIResponseProvider(directory, auth, tmp_path / "unused")
    assert not (tmp_path / "unused").exists()


@pytest.mark.parametrize("outcome", ["complete", "missing_column", "retry_then_success", "two_failures"])
def test_single_pilot_retains_usage_and_durable_attempt_bound(tmp_path, outcome):
    request, response, packet, directory, auth, _ = pilot_packet(tmp_path)
    if outcome == "missing_column":
        response["suggestions"].pop("column_10")
    items = [raw_response(response)]
    if outcome == "retry_then_success": items.insert(0, RateLimitError("No raw error retained"))
    if outcome == "two_failures": items = [RateLimitError("No raw error retained")] * 2
    client = ClientDouble(items)
    provider = OpenAIResponseProvider(directory, auth, tmp_path / "first", test_client=client,
                                      test_counter=lambda wire: 4724, sleep=lambda delay: None)
    if outcome in ("missing_column", "two_failures"):
        with pytest.raises(ProviderFailure, match="invalid_mapping_response_format|rate_limit"):
            provider.respond(request)
    else:
        normalized, _ = provider.respond(request)
        assert len(normalized["suggestions"]) == 10
    first_attempts = deepcopy(SharedBudget(packet).state()["attempts"])
    assert len(first_attempts) == (2 if outcome in ("retry_then_success", "two_failures") else 1)
    assert first_attempts[-1].get("usage") == (None if outcome == "two_failures" else {"input_tokens": 1000, "output_tokens": 500})
    # A new folder/client does not reset this packet's one-output/two-attempt bound.
    second_client = ClientDouble([raw_response(response)])
    second = OpenAIResponseProvider(directory, auth, tmp_path / "second", test_client=second_client, test_counter=lambda wire: 4724)
    with pytest.raises(ProviderFailure, match="single_pilot_already_attempted_or_completed"):
        second.respond(request)
    assert not second_client.calls and SharedBudget(packet).state()["attempts"] == first_attempts
