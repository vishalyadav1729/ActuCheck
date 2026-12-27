"""Offline v3 proposal and uncertainty safety checks, not actual-model evidence."""

from copy import deepcopy
import json
from importlib.metadata import version, PackageNotFoundError

import pytest

from test_mapping_format_candidate import CASES, case_pair
from evaluation.mapping_inventory_proposal import (
    PROPOSED_MAPPING_VERSION, proposed_schema, proposed_wire_request, normalize_proposed_response,
)
from src.actucheck.ai_mapping import validate_response, approve_mapping
from src.actucheck.ai_workflow import make_draft, review_template
from src.actucheck.provider_mapping_v2 import candidate_wire_request, normalize_candidate_response
from src.actucheck.provider_formats import DEPENDENCIES
from src.actucheck.ai_contracts import digest


def ambiguous_fixture():
    request, response = case_pair(next(c for c in CASES if c["case_id"] == "M03"))
    for key in ("column_9", "column_10"):
        response["suggestions"][key]["canonical_field"] = None
        response["suggestions"][key]["ambiguous"] = True
        response["suggestions"][key]["alternatives"] = ["case_reserve", "paid_loss_to_date"]
    return request, response


def proposed_fixture(request, v2):
    response = deepcopy(v2)
    response.update(version=3, kind="mapping_response_by_column_v3", mapping_version=PROPOSED_MAPPING_VERSION)
    response.pop("unmapped_columns")
    response.pop("unmapped_fields")
    return response


def test_existing_contract_supports_genuine_null_ambiguity_without_source_answers():
    request, v2 = ambiguous_fixture()
    original = deepcopy(v2)
    normalized = normalize_candidate_response(request, v2)
    validate_response(request, normalized)
    assert v2 == original
    assert normalized["unmapped_columns"] == [9, 10]
    assert normalized["unmapped_fields"] == ["case_reserve", "paid_loss_to_date"]
    assert all(normalized["suggestions"][i]["canonical_field"] is None for i in (8, 9))


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["case_id"])
def test_new_format_derives_only_inventories_and_keeps_strict_validation(case):
    request, v2 = case_pair(case)
    response = proposed_fixture(request, v2)
    original = deepcopy(response)
    pytest.importorskip("jsonschema").validate(response, proposed_schema(request))
    normalized = normalize_proposed_response(request, response)
    assert response == original
    assert normalized["suggestions"] == list(response["suggestions"].values())
    assert normalized["unmapped_columns"] == v2["unmapped_columns"]
    assert normalized["unmapped_fields"] == v2["unmapped_fields"]
    validate_response(request, normalized)


def test_ambiguity_remains_unresolved_even_with_a_tentative_field_and_requires_human_resolution():
    request, v2 = ambiguous_fixture()
    response = proposed_fixture(request, v2)
    # Intentionally reversed tentative labels: normalization must never use the
    # independently known layout to replace a model suggestion or grant approval.
    response["suggestions"]["column_9"]["canonical_field"] = "case_reserve"
    response["suggestions"]["column_10"]["canonical_field"] = "paid_loss_to_date"
    normalized = normalize_proposed_response(request, response)
    assert normalized["unmapped_columns"] == [9, 10]
    assert normalized["unmapped_fields"] == ["case_reserve", "paid_loss_to_date"]
    assert normalized["suggestions"][8]["canonical_field"] == "case_reserve"
    # With explicit nulls instead, a reviewer cannot approve a complete mapping
    # merely by accepting an unresolved response without making required choices.
    normalized = normalize_proposed_response(request, proposed_fixture(request, v2))
    draft = make_draft(request, normalized, {"provider": "offline_test_double", "execution_mode": "offline_workflow_test"})
    review = review_template(draft)
    review.update(decision="approve", reviewer="Offline test assertion", approved_at="2026-12-27T00:00:00Z",
                  rationale="Fixture-only unresolved approval attempt", evidence_ref="No source resolution supplied")
    for choice in review["choices"]: choice["rationale"] = "Offline fixture"
    with pytest.raises(ValueError, match="every required canonical"):
        approve_mapping(draft, review, request["source_schema"])


def test_retained_v2_style_inconsistency_is_rejected_not_repaired():
    request, v2 = ambiguous_fixture()
    v2["unmapped_columns"] = v2["unmapped_fields"] = []
    original = deepcopy(v2)
    with pytest.raises(ValueError, match="entire schema"):
        normalize_candidate_response(request, v2)
    with pytest.raises(ValueError):
        normalize_proposed_response(request, v2)
    assert v2 == original
    future = proposed_fixture(request, v2)
    future["unmapped_columns"] = future["unmapped_fields"] = []
    assert not pytest.importorskip("jsonschema").Draft202012Validator(proposed_schema(request)).is_valid(future)
    with pytest.raises(ValueError):
        normalize_proposed_response(request, future)


@pytest.mark.parametrize("defect", ["missing_column", "missing_null", "wrong_identity", "wrong_flag_type", "wrong_role", "empty_evidence", "invalid_confidence"])
def test_new_format_rejects_invalid_entries_instead_of_filling_or_coercing(defect):
    request, v2 = ambiguous_fixture()
    response = proposed_fixture(request, v2)
    item = response["suggestions"]["column_9"]
    if defect == "missing_column": response["suggestions"].pop("column_10")
    elif defect == "missing_null": item.pop("canonical_field")
    elif defect == "wrong_identity": item["source_column"] = 10
    elif defect == "wrong_flag_type": item["ambiguous"] = "true"
    elif defect == "wrong_role": item["canonical_field"] = "earned_premium"
    elif defect == "empty_evidence": item["evidence"] = []
    elif defect == "invalid_confidence": item["confidence"] = 1.1
    with pytest.raises((ValueError, TypeError, KeyError)):
        normalize_proposed_response(request, response)


def test_future_wire_keeps_independent_answers_out_and_existing_wire_immutable(monkeypatch):
    from pathlib import Path
    request, _ = ambiguous_fixture()
    old = candidate_wire_request(request)
    frozen = deepcopy(old)
    monkeypatch.setattr(Path, "read_bytes", lambda *a, **k: pytest.fail("Wire builder must not read layout/reference answers"))
    wire = proposed_wire_request(request)
    assert old == frozen and candidate_wire_request(request) == frozen
    assert wire["input"] == old["input"]
    assert {k for k in wire if wire[k] != old[k]} == {"instructions", "text"}
    assert digest(wire) != digest(old)
    schema = wire["text"]["format"]["schema"]
    assert "unmapped_columns" not in schema["properties"] and "unmapped_fields" not in schema["properties"]
    columns = schema["properties"]["suggestions"]["properties"]
    assert columns["column_9"]["properties"]["canonical_field"] == columns["column_10"]["properties"]["canonical_field"]
    assert columns["column_9"]["properties"]["alternatives"] == columns["column_10"]["properties"]["alternatives"]
    assert "Balance A" not in wire["instructions"] and "Balance B" not in wire["instructions"]


def test_installed_sdk_serializes_new_proposal_with_valid_ambiguous_mock_output(monkeypatch):
    try:
        if version("openai") != DEPENDENCIES["openai"]:
            pytest.skip("Use the pinned SDK in .venv-ai.")
    except PackageNotFoundError:
        pytest.skip("Optional SDK is not installed.")
    import socket
    import httpx2
    from openai import OpenAI
    monkeypatch.setattr(socket, "create_connection", lambda *a, **k: pytest.fail("Network forbidden"))
    request, v2 = ambiguous_fixture()
    response = proposed_fixture(request, v2)
    wire = proposed_wire_request(request)
    calls = []

    def handler(http_request):
        calls.append(json.loads(http_request.content))
        assert str(http_request.url) == "https://api.openai.com/v1/responses"
        return httpx2.Response(200, json={"id": "offline-v3-uncertainty", "object": "response", "created_at": 1766678400,
            "model": wire["model"], "status": "completed", "usage": {"input_tokens": 1, "output_tokens": 1},
            "output": [{"type": "message", "content": [{"type": "output_text", "text": json.dumps(response)}]}]})

    with httpx2.Client(transport=httpx2.MockTransport(handler)) as transport:
        with OpenAI(api_key="offline-test-no-network", max_retries=0, http_client=transport) as sdk:
            raw = sdk.responses.create(**wire).model_dump(mode="json")
    assert calls == [wire]
    normalized = normalize_proposed_response(request, json.loads(raw["output"][0]["content"][0]["text"]))
    assert normalized["unmapped_columns"] == [9, 10]
    assert normalized["unmapped_fields"] == ["case_reserve", "paid_loss_to_date"]
