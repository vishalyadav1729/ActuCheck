"""Optional installed-SDK serialization test with an in-process HTTP mock, never live AI."""

import json
from importlib.metadata import version, PackageNotFoundError

import pytest

from src.actucheck.provider_formats import DEPENDENCIES


def test_pinned_sdk_serializes_the_authorized_wire_without_network(tmp_path, monkeypatch):
    try:
        if version("openai") != DEPENDENCIES["openai"]:
            pytest.skip("Optional pinned SDK is tested in .venv-ai.")
    except PackageNotFoundError:
        pytest.skip("Optional pinned SDK is not installed in this environment.")
    from openai import OpenAI
    import httpx2
    from test_ai_provider import local_packet, response_for, raw_response
    from src.actucheck.provider_openai import OpenAIResponseProvider
    import socket
    monkeypatch.setattr(socket, "create_connection", lambda *a, **k: pytest.fail("Network must remain unused in the SDK mock test"))
    req, packet, directory, auth = local_packet(tmp_path)
    calls = []
    def handler(request):
        assert request.headers["authorization"] == "Bearer offline-test-no-network"
        payload = json.loads(request.content)
        assert payload["model"] == packet["model"] and payload["store"] is False
        calls.append(payload)
        body = {**raw_response(response_for(req)), "object": "response", "created_at": 1766678400}
        return httpx2.Response(200, json=body, headers={"x-request-id": "offline-sdk-test"})
    with httpx2.Client(transport=httpx2.MockTransport(handler)) as transport:
        sdk = OpenAI(api_key="offline-test-no-network", max_retries=0, http_client=transport)
        provider = OpenAIResponseProvider(directory, auth, tmp_path / "transport", test_client=sdk, test_counter=lambda data: 1000)
        result, metadata = provider.respond(req)
    assert result == response_for(req) and len(calls) == 1
    assert metadata["execution_mode"] == "offline_transport_test"
