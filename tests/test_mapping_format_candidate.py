"""Offline contract regressions, not actual-model output-quality evidence."""

from copy import deepcopy
import json
from importlib.metadata import version, PackageNotFoundError

import pytest

from evaluation.ai_prepare import read_spec
from evaluation.mapping_format_candidate import (
    CANDIDATE_MAPPING_VERSION, candidate_schema, candidate_wire_request, normalize_candidate_response,
)
from src.actucheck.ai_contracts import digest, parse_json
from src.actucheck.ai_mapping import mapping_request, source_schema, validate_response
from src.actucheck.provider_formats import DEPENDENCIES, wire_request, response_schema


CASES = [case for case in read_spec()["cases"] if case["task"] == "mapping"]


def case_pair(case):
    request = mapping_request(source_schema(case["role"], case["worksheet"], [(name, "s") for name in case["headers"]]))
    expected = {item["source_column"]: item for item in case["expected"]}
    suggestions = {}
    mapped, unmapped = set(), []
    for column in request["source_schema"]["columns"]:
        item = expected[column["column"]]
        target, ambiguous = item["canonical_field"], item["ambiguous"]
        suggestions["column_" + str(column["column"])] = {
            "source_column": column["column"], "source_name": column["name"], "canonical_field": target,
            "evidence": ["Explicit offline fixture based on the prepared source layout; no model inference."],
            "ambiguous": ambiguous, "alternatives": [], "confidence": None,
        }
        if target is None or ambiguous:
            unmapped.append(column["column"])
        else:
            mapped.add(target)
    response = {"version": 2, "kind": "mapping_response_by_column", "request_id": request["request_id"],
                "schema_sha256": request["schema_sha256"], "mapping_version": CANDIDATE_MAPPING_VERSION,
                "suggestions": suggestions, "unmapped_columns": unmapped,
                "unmapped_fields": sorted(set(request["canonical_fields"]) - mapped)}
    return request, response


def m02_pair():
    return case_pair(next(case for case in CASES if case["case_id"] == "M02"))


def validator(request):
    return pytest.importorskip("jsonschema").Draft202012Validator(candidate_schema(request))


def test_legacy_schema_accepts_the_m02_omission_but_strict_contract_rejects_it():
    request, response = m02_pair()
    legacy = normalize_candidate_response(request, response)
    legacy["mapping_version"] = "live-mapping-v1"
    legacy["suggestions"].pop()
    # Reproduce M02: column 10 is in unmapped_columns but has no suggestion.
    pytest.importorskip("jsonschema").validate(legacy, response_schema(request))
    with pytest.raises(ValueError, match="entire schema"):
        validate_response(request, legacy)


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["case_id"])
def test_candidate_covers_every_column_across_all_prepared_layouts(case):
    request, response = case_pair(case)
    original = deepcopy(response)
    validator(request).validate(response)
    normalized = normalize_candidate_response(request, response)
    assert normalized["suggestions"] == list(response["suggestions"].values())
    assert response == original
    validate_response(request, normalized)
    assert "approval" not in normalized


@pytest.mark.parametrize("defect", ["missing_column", "extra_column", "duplicate_identity", "wrong_name",
                                  "missing_null", "missing_ambiguity", "incompatible_target", "boolean_column"])
def test_candidate_schema_and_normalizer_reject_incomplete_or_misidentified_entries(defect):
    request, response = m02_pair()
    item = response["suggestions"]["column_10"]
    if defect == "missing_column": response["suggestions"].pop("column_10")
    elif defect == "extra_column": response["suggestions"]["column_11"] = deepcopy(item)
    elif defect == "duplicate_identity": item["source_column"] = 9
    elif defect == "wrong_name": item["source_name"] = "Different source"
    elif defect == "missing_null": item.pop("canonical_field")
    elif defect == "missing_ambiguity": item.pop("ambiguous")
    elif defect == "incompatible_target": item["canonical_field"] = "paid_loss_to_date"
    elif defect == "boolean_column": response["suggestions"]["column_1"]["source_column"] = True
    assert not validator(request).is_valid(response)
    with pytest.raises((ValueError, TypeError, KeyError)):
        normalize_candidate_response(request, response)


def test_candidate_keeps_semantic_inventory_validation_and_duplicate_json_key_rejection():
    request, response = m02_pair()
    response["unmapped_columns"] = []
    validator(request).validate(response)  # Cross-field semantics still need the strict validator.
    with pytest.raises(ValueError, match="entire schema"):
        normalize_candidate_response(request, response)
    with pytest.raises(ValueError):
        parse_json(b'{"column_10":{},"column_10":{}}')


def test_candidate_keeps_physical_positions_across_blank_headers_and_object_order():
    request = mapping_request(source_schema("Policies", "Export", [("Contract Ref", "s"), (None, "n"), ("Extra", "s")]))
    schema = candidate_schema(request)
    assert schema["properties"]["suggestions"]["required"] == ["column_1", "column_3"]
    request, response = m02_pair()
    response["suggestions"] = dict(reversed(list(response["suggestions"].items())))
    normalized = normalize_candidate_response(request, response)
    assert [item["source_column"] for item in normalized["suggestions"]] == list(range(1, 11))


def test_candidate_changes_only_prompt_and_schema_without_mutating_original_wire():
    request, _ = m02_pair()
    original = wire_request(request)
    frozen = deepcopy(original)
    candidate = candidate_wire_request(request)
    assert wire_request(request) == frozen
    assert {key for key in candidate if candidate[key] != original[key]} == {"instructions", "text"}
    assert digest(candidate) != digest(original)  # Needs fresh exact outbound authorization.
    assert candidate["text"]["format"]["schema"]["properties"]["suggestions"]["required"] == [
        "column_" + str(i) for i in range(1, 11)]


def test_installed_sdk_serializes_candidate_schema_through_in_process_http_mock(monkeypatch):
    try:
        if version("openai") != DEPENDENCIES["openai"]:
            pytest.skip("Use the installed pinned SDK in .venv-ai.")
    except PackageNotFoundError:
        pytest.skip("Optional SDK is not installed.")
    import socket
    import httpx2
    from openai import OpenAI
    monkeypatch.setattr(socket, "create_connection", lambda *a, **k: pytest.fail("Network forbidden"))
    request, response = m02_pair()
    wire = candidate_wire_request(request)
    calls = []

    def handler(http_request):
        calls.append(json.loads(http_request.content))
        assert str(http_request.url) == "https://api.openai.com/v1/responses"
        return httpx2.Response(200, json={"id": "offline-schema-candidate", "object": "response", "created_at": 1766678400,
            "model": wire["model"], "status": "completed", "usage": {"input_tokens": 1, "output_tokens": 1},
            "output": [{"type": "message", "content": [{"type": "output_text", "text": json.dumps(response)}]}]})

    with httpx2.Client(transport=httpx2.MockTransport(handler)) as transport:
        with OpenAI(api_key="offline-test-no-network", base_url="https://api.openai.com/v1", max_retries=0, http_client=transport) as sdk:
            raw = sdk.responses.create(**wire).model_dump(mode="json")
    assert calls == [wire]
    observed = parse_json(raw["output"][0]["content"][0]["text"].encode())
    validator(request).validate(observed)
    assert normalize_candidate_response(request, observed)["suggestions"][-1]["canonical_field"] is None
