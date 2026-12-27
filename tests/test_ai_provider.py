"""Offline SDK/transport doubles. No external calls or live quality evidence."""

from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import json

import pytest

from src.actucheck.ai_contracts import digest, read_json, write_json
from src.actucheck.ai_mapping import source_schema, mapping_request
from src.actucheck.ai_workflow import make_draft, save_draft
from src.actucheck.provider_formats import MODEL, PROMPT_VERSION, LIMITS, PRICES, DEPENDENCIES, wire_request
from src.actucheck.provider_openai import OpenAIResponseProvider, ProviderFailure, SharedBudget
from evaluation.ai_prepare import prepare, expected_claims
from evaluation.ai_report import report
from evaluation.ai_score import score_mapping, score_explanation
from evaluation.ai_e2e import stage_workbooks, process_reviewed


def request():
    names = ["policy_id", "term_id", "coverage_start", "coverage_end", "period_start", "period_end", "currency", "earned_premium", "earned_exposure"]
    return mapping_request(source_schema("Policies", "Policies Export", [(name, "s") for name in names]))


def response_for(req):
    return {"version": 1, "kind": "mapping_response", "request_id": req["request_id"], "schema_sha256": req["schema_sha256"],
            "mapping_version": "live-mapping-v1", "suggestions": [{"source_column": c["column"], "source_name": c["name"],
            "canonical_field": c["name"], "evidence": ["Explicit canonical label."], "ambiguous": False, "alternatives": [], "confidence": None}
            for c in req["source_schema"]["columns"]], "unmapped_columns": [], "unmapped_fields": []}


def raw_response(payload):
    return {"id": "offline-sdk-double", "model": MODEL, "status": "completed", "usage": {"input_tokens": 1000, "output_tokens": 500},
            "output": [{"type": "message", "content": [{"type": "output_text", "text": json.dumps(payload)}]}]}


class ClientDouble:
    def __init__(self, items):
        self.items = iter(items)
        self.calls = []
        self.responses = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        item = next(self.items)
        if isinstance(item, Exception):
            raise item
        return item


def local_packet(tmp_path, req=None):
    req = req or request()
    directory = tmp_path / "packet"
    directory.mkdir()
    packet = {"version": 1, "kind": "ai_packet", "model": MODEL, "prompt_version": PROMPT_VERSION,
              "limits": LIMITS, "prices": PRICES, "dependencies": DEPENDENCIES,
              "budget_id": "offline-test-only", "ledger_directory": str(tmp_path / "ledger"),
              "entries": [{"request_id": req["request_id"], "wire_sha256": digest(wire_request(req))}]}
    write_json(directory / "packet_manifest.json", packet)
    auth = {"version": 1, "kind": "ai_api_authorization", "decision": "approve", "packet_sha256": digest(packet),
            "budget_id": packet["budget_id"], "model": MODEL, "authorize_install": False, "authorize_api": True,
            "reviewer": "Offline transport test assertion", "approved_at": "2026-12-25T12:00:00Z",
            "rationale": "No real model or network is involved.", "evidence_ref": "Injected ClientDouble only."}
    write_json(tmp_path / "auth.json", auth)
    return req, packet, directory, tmp_path / "auth.json"


def provider(tmp_path, items, counter=lambda wire: 1000):
    req, packet, directory, auth = local_packet(tmp_path)
    client = ClientDouble(items)
    instance = OpenAIResponseProvider(directory, auth, tmp_path / "transport", test_client=client, test_counter=counter, sleep=lambda delay: None)
    return req, packet, instance, client


def test_actual_adapter_protocol_with_offline_transport_and_cost(tmp_path):
    req = request()
    req, packet, instance, client = provider(tmp_path, [raw_response(response_for(req))])
    payload, metadata = instance.respond(req)
    assert payload == response_for(req)
    assert metadata["execution_mode"] == "offline_transport_test"
    assert metadata["prompt_version"] == PROMPT_VERSION
    assert metadata["cost_nano_usd"] == 1000 * 750 + 500 * 4500
    assert client.calls[0]["store"] is False and client.calls[0]["tools"] == []
    assert client.calls[0]["max_output_tokens"] == 3000
    assert read_json(tmp_path / "transport/attempt-001/response_context.json")["model"] == MODEL
    assert len(SharedBudget(packet).state()["attempts"]) == 1


@pytest.mark.parametrize("kind", ["pending", "stale", "disabled"])
def test_no_sdk_or_request_without_explicit_bound_authorization(tmp_path, kind):
    _, _, directory, auth_path = local_packet(tmp_path)
    auth = read_json(auth_path)
    if kind == "pending": auth["decision"] = "pending"
    if kind == "stale": auth["packet_sha256"] = "sha256:" + "0" * 64
    if kind == "disabled": auth["authorize_api"] = False
    auth_path.write_text(json.dumps(auth))
    with pytest.raises(ValueError):
        OpenAIResponseProvider(directory, auth_path, tmp_path / "unused")
    assert not (tmp_path / "unused").exists()


def test_owner_execution_hold_overrides_earlier_api_authorization(tmp_path):
    _, _, directory, auth_path = local_packet(tmp_path)
    write_json(directory / "api_execution_hold.json", {"decision": "hold", "reason": "Owner deferred execution."})
    with pytest.raises(ProviderFailure, match="owner_execution_deferred"):
        OpenAIResponseProvider(directory, auth_path, tmp_path / "unused")
    assert not (tmp_path / "unused").exists()


def test_later_owner_pause_cannot_be_cleared_by_older_authorization_or_resume(tmp_path):
    _, packet, directory, auth_path = local_packet(tmp_path)
    hold = {"decision": "hold", "reason": "Original hold"}
    write_json(directory / "api_execution_hold.json", hold)
    auth = read_json(auth_path)
    metadata = {key: auth[key] for key in ["decision", "reviewer", "approved_at", "rationale", "evidence_ref"]}
    write_json(directory / "api_execution_resume.json", {**metadata, "resume_api": True,
        "packet_sha256": digest(packet), "hold_sha256": digest(hold)})
    pause = {"decision": "hold", "reason": "Owner later pauses remaining requests"}
    write_json(directory / "api_execution_pause.json", pause)
    with pytest.raises(ProviderFailure, match="owner_execution_paused"):
        OpenAIResponseProvider(directory, auth_path, tmp_path / "unused")
    assert not (tmp_path / "unused").exists()
    resume_path = directory / "api_execution_pause_resume.json"
    write_json(resume_path, {**metadata, "resume_api": True, "packet_sha256": digest(packet), "pause_sha256": "stale"})
    with pytest.raises(ProviderFailure, match="owner_execution_paused"):
        OpenAIResponseProvider(directory, auth_path, tmp_path / "unused")
    resume = read_json(resume_path)
    resume["pause_sha256"] = digest(pause)
    resume_path.write_text(json.dumps(resume))
    OpenAIResponseProvider(directory, auth_path, tmp_path / "explicitly_resumed_no_client_initialized")


def test_changed_wire_request_rejected_before_client_initialization(tmp_path, monkeypatch):
    req, _, instance, client = provider(tmp_path, [])
    other = mapping_request(source_schema("Policies", "Other Sheet", [(name, "s") for name in req["canonical_fields"]]))
    monkeypatch.setattr(instance, "initialize", lambda: pytest.fail("Unapproved request reached SDK initialization"))
    with pytest.raises(ProviderFailure, match="request_not_in_authorized_packet"):
        instance.respond(other)
    assert not client.calls


def test_input_limit_applies_before_any_provider_call(tmp_path):
    req, _, instance, client = provider(tmp_path, [], counter=lambda data: 10001)
    with pytest.raises(ProviderFailure, match="input_estimate_exceeds_cap"):
        instance.respond(req)
    assert not client.calls and not (tmp_path / "ledger/budget.json").exists()


class RateLimitError(Exception):
    status_code = 429


class APITimeoutError(Exception):
    pass


@pytest.mark.parametrize("error", [RateLimitError("SECRET_MUST_NOT_APPEAR"), APITimeoutError("SECRET_MUST_NOT_APPEAR")])
def test_transient_retries_are_bounded_and_failures_do_not_reset_cost(tmp_path, error):
    req, packet, instance, client = provider(tmp_path, [error, error, raw_response(response_for(request()))])
    with pytest.raises(ProviderFailure):
        instance.respond(req)
    assert len(client.calls) == 2
    attempts = SharedBudget(packet).state()["attempts"]
    assert len(attempts) == 2 and all(a["charged_nano_usd"] == 313_500_000 for a in attempts)
    assert all("SECRET_MUST_NOT_APPEAR" not in path.read_text(errors="replace") for path in tmp_path.rglob("*.json"))


def test_retry_success_retains_failed_reservation(tmp_path):
    req, packet, instance, client = provider(tmp_path, [RateLimitError("redact"), raw_response(response_for(request()))])
    instance.respond(req)
    attempts = SharedBudget(packet).state()["attempts"]
    assert len(client.calls) == 2 and attempts[0]["charged_nano_usd"] == 313_500_000
    assert attempts[1]["cost_kind"].startswith("estimated_from_reported_usage")


@pytest.mark.parametrize("retry_after,expected", [("12", "12"), ("Fri, 26 Dec 2025 04:00:00 GMT", "2025-12-26T04:00:00+00:00"),
                                                 ("Bearer private-header", None)])
def test_error_details_retain_only_sanitized_fields_and_preserve_budget(tmp_path, monkeypatch, retry_after, expected):
    monkeypatch.setenv("OPENAI_API_KEY", "fake-configured-credential")
    error = RateLimitError("EXCEPTION_REPR_MUST_NOT_BE_RETAINED")
    error.body = {"error": {"code": "insufficient_quota", "type": "insufficient_quota",
        "message": 'Quota exhausted for org-private proj_private "Private Account" fake-configured-credential Bearer private-token; see https://private.invalid?key=secret.',
        "authorization": "EXCLUDED_BODY_FIELD"}}
    error.response = SimpleNamespace(headers={"retry-after": retry_after, "authorization": "EXCLUDED_HEADER"})
    req, packet, instance, client = provider(tmp_path, [error, error])
    with pytest.raises(ProviderFailure):
        instance.respond(req)
    details = read_json(tmp_path / "transport/attempt-001/failure.json")
    assert details["provider_error_code"] == details["provider_error_type"] == "insufficient_quota"
    assert details["sanitized_provider_message"].startswith("Quota exhausted")
    assert details["retry_after"] == expected
    saved = " ".join(path.read_text() for path in tmp_path.rglob("*.json"))
    for secret in ("EXCEPTION_REPR", "fake-configured-credential", "org-private", "proj_private", "Private Account", "private-token", "private.invalid", "EXCLUDED_HEADER", "EXCLUDED_BODY_FIELD"):
        assert secret not in saved
    assert len(client.calls) == 2
    assert sum(item["charged_nano_usd"] for item in SharedBudget(packet).state()["attempts"]) == 627_000_000


def test_attempt_and_spending_caps_survive_new_budget_instances(tmp_path):
    _, packet, _, _ = local_packet(tmp_path)
    budget = SharedBudget(packet)
    for _ in range(6):
        with budget.locked(): budget.reserve("request", "wire")
    with SharedBudget(packet).locked() as again:
        with pytest.raises(ProviderFailure, match="shared_attempt_or_spending_cap"):
            again.reserve("request", "wire")
    assert len(budget.state()["attempts"]) == 6


def test_count_cap_uses_every_attempt_including_successes(tmp_path):
    _, packet, _, _ = local_packet(tmp_path)
    budget = SharedBudget(packet)
    with budget.locked():
        for _ in range(40):
            index = budget.reserve("request", "wire")
            budget.finish(index, "complete", {"input_tokens": 1, "output_tokens": 1}, 0)
        with pytest.raises(ProviderFailure, match="shared_attempt_or_spending_cap"):
            budget.reserve("request", "wire")


def test_stale_budget_lock_requires_inspection(tmp_path):
    req, packet, instance, client = provider(tmp_path, [])
    directory = Path(packet["ledger_directory"]); directory.mkdir()
    (directory / "active.lock").write_text("interrupted")
    with pytest.raises(ProviderFailure, match="budget_locked_or_interrupted"):
        instance.respond(req)
    assert not client.calls and (directory / "active.lock").exists()


@pytest.mark.parametrize("failure,expected", [("incomplete", "incomplete_provider_response"), ("refusal", "provider_refusal"),
    ("malformed_json", "malformed_provider_json"), ("wrong_model", "model_snapshot_mismatch"),
    ("bad_envelope", "malformed_provider_envelope"), ("tool", "unexpected_provider_output")])
def test_unusable_provider_outputs_are_retained_and_classified(tmp_path, failure, expected):
    raw = raw_response(response_for(request()))
    if failure == "incomplete": raw["status"] = "incomplete"
    if failure == "refusal": raw["output"][0]["content"] = [{"type": "refusal", "refusal": "No"}]
    if failure == "malformed_json": raw["output"][0]["content"][0]["text"] = "not json"
    if failure == "wrong_model": raw["model"] = "unapproved-model"
    if failure == "bad_envelope": raw["output"] = "bad"
    if failure == "tool": raw["output"] = [{"type": "function_call"}]
    req, packet, instance, client = provider(tmp_path, [raw])
    with pytest.raises(ProviderFailure, match=expected):
        save_draft(tmp_path / "draft", req, instance)
    assert read_json(tmp_path / "transport/attempt-001/provider_response.json") == raw
    assert read_json(tmp_path / "draft/provider_failure.json")["code"] == expected
    assert len(SharedBudget(packet).state()["attempts"]) == 1


def test_mapping_score_denominators_and_unsupported_confidence():
    req = request(); response = response_for(req)
    expected = [{"source_column": c["column"], "canonical_field": c["name"], "ambiguous": False} for c in req["source_schema"]["columns"]]
    response["suggestions"][0].update(canonical_field="term_id", confidence=0.99)
    response["unmapped_fields"] = ["policy_id"]
    draft = make_draft(req, response, {"provider": "offline_test_double"})
    result = score_mapping(expected, draft)
    assert (result["correct"], result["incorrect"], result["missed"]) == (8, 1, 1)
    assert result["precision"] == {"numerator": 8, "denominator": 9, "value": 8 / 9}
    assert result["unsupported_confident_suggestions"]["numerator"] == 1
    assert result["unexpected_unmapped_required_fields"] == ["policy_id"]


@pytest.fixture(scope="module")
def prepared_packet(tmp_path_factory):
    directory = tmp_path_factory.mktemp("ai-packet") / "packet"
    prepare(directory)
    # Prepared production packets intentionally share the owner budget. Tests must
    # read/write a temporary ledger even when a real evaluation has already run.
    manifest = read_json(directory / "packet_manifest.json")
    manifest["ledger_directory"] = str(directory.parent / "test-ledger")
    (directory / "packet_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    template = read_json(directory / "authorization_template.json")
    template["packet_sha256"] = digest(manifest)
    (directory / "authorization_template.json").write_text(json.dumps(template), encoding="utf-8")
    return directory


def test_zero_call_report_has_undefined_quality_metrics(prepared_packet):
    result = report(prepared_packet)
    assert result["planned_outputs"] == 21 and result["prepared_cases"] == 15
    assert result["evaluated_outputs"] == 0 and result["live_model"] == "not_evaluated"
    assert result["metrics"]["mapping_precision"]["value"] is None
    assert result["estimated_or_reserved_cost_nano_usd"] == 0
    assert result["phase5_complete"] is False


@pytest.mark.parametrize("outcome", ["controlled_success", "malformed", "missing_usage"])
def test_batch_checks_first_output_before_continuing(prepared_packet, tmp_path, monkeypatch, outcome):
    import shutil
    from scripts import evaluate_ai
    directory = tmp_path / "packet"
    shutil.copytree(prepared_packet, directory)
    packet = read_json(directory / "packet_manifest.json")
    packet["ledger_directory"] = str(tmp_path / "ledger")
    (directory / "packet_manifest.json").write_text(json.dumps(packet))
    auth = read_json(directory / "authorization_template.json")
    auth.update(decision="approve", authorize_api=True, packet_sha256=digest(packet),
                reviewer="Offline test assertion", approved_at="2026-12-26T12:00:00Z",
                rationale="Injected SDK double only", evidence_ref="Offline driver regression")
    write_json(tmp_path / "auth.json", auth)
    req = read_json(directory / "cases/M01/request.json")
    raw = raw_response(response_for(req))
    if outcome == "malformed":
        raw["output"][0]["content"][0]["text"] = json.dumps({"version": 1})
    if outcome == "missing_usage":
        raw.pop("usage")
    client = ClientDouble([raw])

    def injected(packet_dir, authorization_path, output_dir):
        instance = OpenAIResponseProvider(packet_dir, authorization_path, output_dir,
                                         test_client=client, test_counter=lambda data: 1000)
        # Simulate live metadata solely to exercise reporting; HTTP remains doubled
        # and all artifacts and the ledger are confined to this temporary fixture.
        instance.mode = "live_model"
        return instance

    monkeypatch.setattr(evaluate_ai, "OpenAIResponseProvider", injected)
    result = evaluate_ai.main(["run", "--packet-dir", str(directory), "--authorization", str(tmp_path / "auth.json"),
                               "--max-new-outputs", "1"])
    assert len(client.calls) == 1 and not (directory / "responses/M02-1").exists()
    assert (directory / "responses/M01-1/draft/draft.json").exists()
    results = read_json(directory / "phase5_results.json")
    assert results["evaluated_outputs"] == 1
    assert results["execution_errors"] == (0 if outcome == "controlled_success" else 1)
    assert results["usable_outputs"] == (1 if outcome == "controlled_success" else 0)
    assert results["usage_evidence"]["reported_attempts"] == (0 if outcome == "missing_usage" else 1)
    if outcome == "controlled_success":
        assert result == 1 and not (directory / "responses/M01-1/failure.json").exists()
    else:
        assert result == 2
        assert read_json(directory / "responses/M01-1/failure.json")["code"] == (
            "invalid_structured_output" if outcome == "malformed" else "missing_usage_evidence")


def test_offline_sdk_response_is_excluded_from_live_evidence(prepared_packet, tmp_path):
    packet = read_json(prepared_packet / "packet_manifest.json")
    req = read_json(prepared_packet / "cases/M01/request.json")
    authority = {"version": 1, "kind": "ai_api_authorization", "decision": "approve", "packet_sha256": digest(packet),
        "budget_id": packet["budget_id"], "model": MODEL, "authorize_install": False, "authorize_api": True,
        "reviewer": "Offline transport assertion", "approved_at": "2026-12-25T12:00:00Z", "rationale": "Test only", "evidence_ref": "Injected transport, no API"}
    # Keep even the test's shared ledger in temporary custody, not the workspace.
    copied = tmp_path / "packet"
    import shutil
    shutil.copytree(prepared_packet, copied)
    packet["ledger_directory"] = str(tmp_path / "test-ledger")
    (copied / "packet_manifest.json").write_text(json.dumps(packet))
    authority["packet_sha256"] = digest(packet)
    auth = tmp_path / "auth.json"; write_json(auth, authority)
    folder = copied / "responses/M01-1"
    instance = OpenAIResponseProvider(copied, auth, folder / "provider", test_client=ClientDouble([raw_response(response_for(req))]), test_counter=lambda data: 1000)
    save_draft(folder / "draft", req, instance)
    result = report(copied)
    assert result["evaluated_outputs"] == 0 and len(result["offline_outputs_excluded"]) == 1
    assert result["live_model"] == "not_evaluated"


def test_prepared_explanation_expected_claims_match_independent_preflight(prepared_packet):
    spec = read_json(prepared_packet / "evaluation_reference.json")
    for case in spec["cases"]:
        if case["task"] != "explanation": continue
        req = read_json(prepared_packet / "cases" / case["case_id"] / "request.json")
        expected = expected_claims(case, req)
        response = {"version": 1, "kind": "explanation_response", "request_id": req["request_id"],
                    "evidence_sha256": req["evidence_sha256"], "draft_text": "Offline scoring test.",
                    "evidence_refs": sorted({item["evidence_id"] for item in expected}), "claims": expected}
        draft = make_draft(req, response, {"provider": "offline_test_double"})
        score = score_explanation(expected, draft)
        assert not score["errors"] and not score["omissions"] and not score["unsupported_claims"]
        response["claims"][0]["value"] = "incorrect"
        result = score_explanation(expected, make_draft(req, response, {"provider": "offline_test_double"}))
        assert result["factual_check_detection"]["numerator"] == 1


def test_staged_synthetic_workbooks_match_exact_requested_schemas(prepared_packet):
    hashes = stage_workbooks(prepared_packet)
    assert len(hashes) == 7
    assert "workbooks/M06/Policies.xlsx" in hashes
    with pytest.raises(ValueError):
        process_reviewed(prepared_packet, {role: prepared_packet / "authorization_template.json" for role in ("Policies", "Claims", "Controls")}, prepared_packet / "unapproved-e2e")
