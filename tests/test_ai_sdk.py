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


def test_initialized_sdk_negotiates_supported_compression_without_changing_wire(tmp_path, monkeypatch):
    """Use the production SDK initialization and HTTP decoding path, without sockets."""
    try:
        if version("openai") != DEPENDENCIES["openai"]:
            pytest.skip("Optional pinned SDK is tested in .venv-ai.")
    except PackageNotFoundError:
        pytest.skip("Optional pinned SDK is not installed in this environment.")
    import gzip
    import socket
    import httpx2
    brotli = pytest.importorskip("brotli")
    from test_ai_provider import local_packet, response_for, raw_response
    from src.actucheck.ai_contracts import digest
    from src.actucheck.provider_formats import wire_request
    from src.actucheck.provider_openai import OpenAIResponseProvider

    monkeypatch.setenv("OPENAI_API_KEY", "offline-test-no-network")
    monkeypatch.setattr(socket, "create_connection", lambda *a, **k: pytest.fail("Network forbidden"))
    req, packet, directory, auth = local_packet(tmp_path)
    calls = []
    encodings = []
    from src.actucheck import provider_budget
    from test_project_budget import install_controls
    install_controls(packet)
    monkeypatch.setattr(provider_budget, "PROJECT_LEDGER", tmp_path / "ledger")

    def handler(transport, request):
        assert str(request.url) == "https://api.openai.com/v1/responses"
        calls.append(json.loads(request.content))
        accepted = request.headers.get("accept-encoding", "")
        encodings.append(accepted)
        body = {**raw_response(response_for(req)), "object": "response", "created_at": 1766678400}
        content = json.dumps(body).encode("utf-8")
        # An HTTP server may choose any encoding the client advertises.
        encoding = "br" if "br" in accepted.split(", ") else "gzip"
        compressed = brotli.compress(content) if encoding == "br" else gzip.compress(content)
        return httpx2.Response(200, headers={"content-type": "application/json", "content-encoding": encoding},
                               stream=httpx2.ByteStream(compressed))

    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", handler)
    provider = OpenAIResponseProvider(directory, auth, tmp_path / "transport")
    provider.mode = "offline_transport_test"  # No live provider is contacted.
    try:
        result, metadata = provider.respond(req)
    finally:
        if provider.client is not None:
            provider.client.close()
    assert result == response_for(req)
    assert calls == [wire_request(req)]
    assert digest(calls[0]) == packet["entries"][0]["wire_sha256"]
    assert encodings == ["gzip, deflate"]
    assert metadata["execution_mode"] == "offline_transport_test"
