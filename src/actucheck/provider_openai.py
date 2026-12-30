"""Authorized Responses adapter with a shared, persistent conservative budget.

No SDK imports, credential reads or network operations occur at module import.
"""

from contextlib import contextmanager
from importlib.metadata import version, PackageNotFoundError
from pathlib import Path
from datetime import datetime, timezone
import json
import logging
import os
import re
import time
from email.utils import parsedate_to_datetime

from .ai_contracts import digest, fields, parse_json, read_json, review_metadata, write_json
from .provider_formats import MODEL, PROMPT_VERSION, ENDPOINT, LIMITS, PRICES, DEPENDENCIES, wire_request
from .provider_mapping_v2 import CANDIDATE_PROMPT_VERSION, candidate_wire_request, normalize_candidate_response
from . import provider_budget
from .provider_budget import ProjectBudget, BudgetFailure, atomic_json, maximum_reservation
from .provider_mapping_v3 import PROPOSED_PROMPT_VERSION, proposed_wire_request, normalize_proposed_response
from .provider_execution import execution_policy, policy_attempt, ExecutionFailure
from .explanation_candidate import (PROMPT_VERSION as EXPLANATION_V2_PROMPT,
    candidate_wire_request as explanation_v2_wire, normalize_candidate_response as normalize_explanation_v2)


class ProviderFailure(ValueError):
    def __init__(self, code):
        super().__init__("AI provider operation did not complete: " + code)
        self.code = code


def safe_error_details(error):
    """Retain selected provider fields, never exception repr, raw bodies or headers."""
    body = getattr(error, "body", None)
    body = body.get("error", body) if isinstance(body, dict) else {}
    body = body if isinstance(body, dict) else {}

    def label(value):
        return value if isinstance(value, str) and re.fullmatch(r"[a-z_][a-z0-9_]{0,79}", value) else None

    message = body.get("message")
    if isinstance(message, str):
        # Redact configured secrets and account identifiers before truncation.
        for name, value in os.environ.items():
            if value and re.search(r"KEY|TOKEN|SECRET|PASSWORD|AUTH|OPENAI_ORG|OPENAI_PROJECT", name, re.I):
                message = message.replace(value, "[redacted]")
        for pattern in (r"(?i)\bBearer\s+\S+", r"(?i)\b(?:sk-|org[-_]|proj[-_]|user[-_]|acct[-_])\S+",
                        r"https?://\S+", r"[\w.+-]+@[\w.-]+", r"[\"'][^\"'\r\n]*[\"']",
                        r"(?i)\b(?:organization|project|account|api[-_ ]?key|authorization)(?:\s+(?:id|name))?\s*[:=]\s*\S+",
                        r"\b[\w-]{24,}\b"):
            message = re.sub(pattern, "[redacted]", message)
        message = " ".join(message.split())[:2048]
    else:
        message = None
    retry_after = None
    response = getattr(error, "response", None)
    headers = getattr(response, "headers", {})
    candidate = headers.get("retry-after") if hasattr(headers, "get") else None
    if isinstance(candidate, str) and len(candidate) <= 80:
        if re.fullmatch(r"\d+(?:\.\d+)?", candidate):
            retry_after = candidate
        else:
            try:
                parsed = parsedate_to_datetime(candidate)
                if parsed.tzinfo is not None:
                    retry_after = parsed.isoformat()
            except (ValueError, TypeError, OverflowError):
                pass
    return {"provider_error_code": label(body.get("code")), "provider_error_type": label(body.get("type")),
            "sanitized_provider_message": message, "retry_after": retry_after}


def packet_manifest(directory):
    directory = Path(directory)
    packet = read_json(directory / "packet_manifest.json")
    if any(packet.get(key) != value for key, value in (("version", 1), ("kind", "ai_packet"), ("model", MODEL),
              ("limits", LIMITS), ("prices", PRICES), ("dependencies", DEPENDENCIES))):
        raise ProviderFailure("unsupported_packet_configuration")
    mapping_format = packet.get("mapping_response_format", "array_v1")
    explanation_format = packet.get("explanation_response_format", "array_v1")
    corrected_explanation = explanation_format == "by_fact_v2_candidate"
    if explanation_format not in ("array_v1", "by_fact_v2_candidate"):
        raise ProviderFailure("unsupported_packet_configuration")
    if corrected_explanation:
        entries = packet.get("entries", [])
        if (mapping_format != "array_v1" or packet.get("prompt_version") != EXPLANATION_V2_PROMPT or
                packet.get("execution_scope") != "corrected_E2E_pilot" or len(entries) != 1 or
                entries[0].get("case_id") != "E2E" or entries[0].get("task") != "explanation" or
                entries[0].get("repetition") != 1 or
                packet.get("execution_policy") != {"max_outputs": 1, "max_attempts": 1, "retries": 0}):
            raise ProviderFailure("unsupported_corrected_narrative_configuration")
    elif (mapping_format, packet.get("prompt_version")) not in (
            ("array_v1", PROMPT_VERSION), ("by_column_v2", CANDIDATE_PROMPT_VERSION),
            ("by_column_v3", PROPOSED_PROMPT_VERSION)):
        raise ProviderFailure("unsupported_packet_configuration")
    if packet.get("endpoint", ENDPOINT) != ENDPOINT:
        raise ProviderFailure("unsupported_packet_configuration")
    if mapping_format in ("by_column_v2", "by_column_v3"):
        entries, policy = packet.get("entries", []), packet.get("execution_policy")
        if packet.get("execution_scope") == "remaining_revised_evaluation":
            if (not entries or any(e.get("task") not in ("mapping", "explanation") for e in entries) or
                    not isinstance(policy, dict) or set(policy) != {"max_outputs", "max_attempts"} or
                    policy["max_outputs"] != len(entries) or type(policy["max_attempts"]) is not int or
                    not len(entries) <= policy["max_attempts"] <= min(LIMITS["attempts"], len(entries) * (LIMITS["retries"] + 1))):
                raise ProviderFailure("unsupported_evaluation_execution_policy")
        elif (len(entries) != 1 or entries[0].get("task") != "mapping" or
                policy != {"max_outputs": 1, "max_attempts": LIMITS["retries"] + 1}):
            raise ProviderFailure("unsupported_pilot_configuration")
    if packet.get("execution_scope") == "derived_mapped_narrative":
        entries = packet.get("entries", [])
        if (mapping_format != "array_v1" or len(entries) != 1 or entries[0].get("task") != "explanation" or
                packet.get("reused_outputs") != [] or
                packet.get("execution_policy") != {"max_outputs": 1, "max_attempts": LIMITS["retries"] + 1}):
            raise ProviderFailure("unsupported_derived_narrative_configuration")
    return packet


def authorization(document, packet):
    fields(document, "version kind decision packet_sha256 budget_id model authorize_install authorize_api reviewer approved_at rationale evidence_ref")
    if type(document["version"]) is not int or document["version"] != 1 or document["kind"] != "ai_api_authorization":
        raise ProviderFailure("invalid_authorization_format")
    review_metadata(document)
    if document["decision"] != "approve" or document["authorize_api"] is not True:
        raise ProviderFailure("external_api_not_authorized")
    if (document["packet_sha256"] != digest(packet) or document["budget_id"] != packet["budget_id"] or document["model"] != MODEL):
        raise ProviderFailure("stale_authorization")
    if type(document["authorize_install"]) is not bool:
        raise ProviderFailure("invalid_install_authorization")
    return document


def payload_allowed(request):
    if request["kind"] == "mapping_request":
        return  # The mapping validator in wire_request enforces every field.
    allowed = {
        "run": set("portfolio period_start period_end valuation_date currency dataset_version dataset_status validation_status".split()),
        "finding": {"rule_id", "severity", "explanation"},
        "financial": set("metric basis currency control_cents verified_cents variance_cents status diagnostic_subtotal_cents diagnostic_complete_rows active_physical_rows review_state".split()),
        "populations": set("metric basis status input_physical_rows active_physical_rows observed_distinct_count control_count verified_count variance raw_count_variance identifier_status".split()),
    }
    for fact in request["facts"]:
        if set(fact["values"]) - allowed[fact["kind"]]:
            raise ProviderFailure("outbound_field_not_allowed")


class SharedBudget:
    def __init__(self, packet):
        self.packet = packet
        self.directory = Path(packet["ledger_directory"])
        self.guard = ProjectBudget(self.directory)

    def _check(self, state, **kwargs):
        if self.guard.installed:
            try:
                return self.guard.check(state, **kwargs)
            except BudgetFailure as error:
                raise ProviderFailure(error.code) from None

    def _save(self, state):
        if self.guard.installed:
            self.guard.checkpoint(state)
        atomic_json(self.directory / "budget.json", state)

    def require_project_controls(self):
        if self.directory.resolve() != provider_budget.PROJECT_LEDGER.resolve() or not self.guard.installed:
            raise ProviderFailure("project_budget_registered_ledger_required")

    @contextmanager
    def locked(self):
        self.directory.mkdir(parents=True, exist_ok=True)
        lock = self.directory / "active.lock"
        try:
            with lock.open("x") as handle:
                handle.write("One AI client at a time. Retain on crash for explicit inspection.\n")
        except FileExistsError as error:
            raise ProviderFailure("budget_locked_or_interrupted") from error
        try:
            yield self
        finally:
            lock.unlink()

    def state(self):
        path = self.directory / "budget.json"
        if path.exists():
            state = read_json(path)
            if state["budget_id"] != self.packet["budget_id"] or state["limits"] != LIMITS or state["prices"] != PRICES:
                raise ProviderFailure("budget_binding_changed")
            return state
        if self.guard.installed:
            raise ProviderFailure("project_budget_ledger_missing_no_reset")
        return {"version": 1, "budget_id": self.packet["budget_id"], "limits": LIMITS, "prices": PRICES, "attempts": []}

    def reserve(self, request_id, wire_hash, *, entry_id=None):
        state = self.state()
        # The API has no input-token maximum parameter. Reserve the model's full
        # documented context, even though the local estimated input cap is 10000.
        reserve = maximum_reservation()
        self._check(state, reserve=reserve, new_attempt=True, packet_sha256=digest(self.packet))
        committed = sum(item["charged_nano_usd"] for item in state["attempts"])
        if len(state["attempts"]) >= LIMITS["attempts"] or committed + reserve > LIMITS["budget_nano_usd"]:
            raise ProviderFailure("shared_attempt_or_spending_cap")
        index = len(state["attempts"]) + 1
        state["attempts"].append({"attempt": index, "request_id": request_id, "wire_sha256": wire_hash,
                                  "packet_sha256": digest(self.packet),
                                  "status": "reserved_unknown_usage", "charged_nano_usd": reserve,
                                  "cost_kind": "conservative_unknown_usage_reservation",
                                  "started_at": datetime.now(timezone.utc).isoformat()})
        if entry_id is not None:
            state["attempts"][-1]["execution_entry_id"] = entry_id
        self._save(state)
        self._check(state)
        return index

    def finish(self, index, status, usage, latency_ms):
        state = self.state()
        if type(index) is not int or index != len(state["attempts"]) or index < 1:
            raise ProviderFailure("provider_attempt_not_current")
        if self.guard.installed:
            try:
                self.guard.summary(state)  # Validate continuity; retain new usage before checking limits.
                if index <= len(self.guard._read("budget_controls.json")["opening_attempts"]):
                    raise BudgetFailure("project_budget_historical_attempt_immutable")
            except BudgetFailure as error:
                raise ProviderFailure(error.code) from None
        item = state["attempts"][index - 1]
        if "usage" in item:
            raise ProviderFailure("provider_attempt_already_settled")
        item.update(status=status, latency_ms=latency_ms)
        if usage is not None:
            fields(usage, "input_tokens output_tokens")
            if any(type(value) is not int or value < 0 for value in usage.values()):
                raise ProviderFailure("invalid_provider_usage")
            amount = usage["input_tokens"] * PRICES["input_nano_usd_per_token"] + usage["output_tokens"] * PRICES["output_nano_usd_per_token"]
            if amount > item["charged_nano_usd"]:
                # Never release a reservation when reported usage violates its bound.
                item.update(status="provider_usage_exceeds_reserved_bound", usage=usage,
                            charged_nano_usd=amount, cost_kind="usage_estimate_exceeds_reserved_bound")
                self._save(state)
                if self.guard.installed:
                    try:
                        self.guard.stop("provider_usage_exceeds_reserved_bound", self.guard.summary(state))
                    except BudgetFailure:
                        pass
                raise ProviderFailure("provider_usage_exceeds_reserved_bound")
            item.update(charged_nano_usd=amount, usage=usage, cost_kind="estimated_from_reported_usage_at_pinned_uncached_rates")
        self._save(state)
        self._check(state)
        return item


class OpenAIResponseProvider:
    def __init__(self, packet_directory, authorization_path, output_directory, *, test_client=None, test_counter=None, sleep=time.sleep):
        self.packet_directory = Path(packet_directory).resolve()
        self.packet = packet_manifest(self.packet_directory)
        pause_path = self.packet_directory / "api_execution_pause.json"
        if pause_path.exists():
            resume_path = self.packet_directory / "api_execution_pause_resume.json"
            if not resume_path.exists():
                raise ProviderFailure("owner_execution_paused")
            resume = read_json(resume_path)
            review_metadata(resume)
            if (resume["decision"] != "approve" or resume.get("resume_api") is not True or
                    resume.get("pause_sha256") != digest(read_json(pause_path)) or
                    resume.get("packet_sha256") != digest(self.packet)):
                raise ProviderFailure("owner_execution_paused")
        hold_path = self.packet_directory / "api_execution_hold.json"
        if hold_path.exists():
            resume_path = self.packet_directory / "api_execution_resume.json"
            if not resume_path.exists():
                raise ProviderFailure("owner_execution_deferred")
            resume = read_json(resume_path)
            review_metadata(resume)
            if (resume["decision"] != "approve" or resume.get("resume_api") is not True or
                    resume.get("hold_sha256") != digest(read_json(hold_path)) or resume.get("packet_sha256") != digest(self.packet)):
                raise ProviderFailure("owner_execution_deferred")
        self.authority = authorization(read_json(authorization_path), self.packet)
        try:
            self.owner_policy = execution_policy(self.packet_directory, self.packet)
        except ExecutionFailure as error:
            raise ProviderFailure(error.code) from None
        self.output_directory = Path(output_directory)
        self.output_directory.mkdir(parents=True, exist_ok=False)
        write_json(self.output_directory / "api_authorization.json", self.authority)
        self.client, self.counter = test_client, test_counter
        self.external_transport = test_client is None
        self.mode = "offline_transport_test" if test_client is not None else "live_model"
        self.sleep = sleep

    def initialize(self):
        if self.client is not None:
            if self.counter is None:
                raise ProviderFailure("offline_counter_required")
            return
        try:
            if any(version(name) != expected for name, expected in DEPENDENCIES.items()):
                raise ProviderFailure("provider_dependency_version_mismatch")
        except PackageNotFoundError:
            raise ProviderFailure("provider_dependency_not_installed") from None
        if not os.environ.get("OPENAI_API_KEY"):
            raise ProviderFailure("OPENAI_API_KEY_missing")
        for name in ("openai", "httpx", "httpx2", "httpcore", "h11"):
            logging.getLogger(name).setLevel(logging.WARNING)
        # Lazy imports: authorization and wire-binding checks precede installation use.
        from openai import OpenAI
        import tiktoken
        encoding = tiktoken.encoding_for_model(MODEL)
        self.counter = lambda data: len(encoding.encode(data, disallowed_special=())) + 1024
        # The inherited Brotli 1.0.9 decoder rejects httpx2's output_buffer_limit.
        self.client = OpenAI(api_key=os.environ["OPENAI_API_KEY"], base_url=ENDPOINT,
                             max_retries=0, timeout=LIMITS["timeout_seconds"],
                             default_headers={"Accept-Encoding": "gzip, deflate"})

    def respond(self, request):
        corrected_explanation = self.packet.get("explanation_response_format") == "by_fact_v2_candidate"
        revised_packet = self.packet.get("mapping_response_format") in ("by_column_v2", "by_column_v3")
        bounded_packet = revised_packet or corrected_explanation or self.packet.get("execution_scope") == "derived_mapped_narrative"
        keyed_mapping = revised_packet and request.get("kind") == "mapping_request"
        derived_inventories = keyed_mapping and self.packet["mapping_response_format"] == "by_column_v3"
        prompt_version = (PROPOSED_PROMPT_VERSION if derived_inventories else CANDIDATE_PROMPT_VERSION) if keyed_mapping else PROMPT_VERSION
        wire = (proposed_wire_request(request) if derived_inventories else candidate_wire_request(request)) if keyed_mapping else wire_request(request)
        if corrected_explanation:
            if request.get("kind") != "explanation_request":
                raise ProviderFailure("request_not_in_authorized_packet")
            prompt_version, wire = EXPLANATION_V2_PROMPT, explanation_v2_wire(request)
        payload_allowed(request)
        wire_hash = digest(wire)
        if not any(item["request_id"] == request["request_id"] and item["wire_sha256"] == wire_hash for item in self.packet["entries"]):
            raise ProviderFailure("request_not_in_authorized_packet")
        budget = SharedBudget(self.packet)
        if self.external_transport:
            budget.require_project_controls()
        self.initialize()
        estimate = self.counter(json.dumps(wire, ensure_ascii=True, sort_keys=True))
        if type(estimate) is not int or estimate > LIMITS["input_tokens"] or estimate < 0:
            raise ProviderFailure("input_estimate_exceeds_cap")
        with budget.locked():
            retry_limit = 0 if corrected_explanation else LIMITS["retries"]
            for retry in range(retry_limit + 1):
                entry_id = self.output_directory.parent.name
                try:
                    policy_attempt(self.owner_policy, self.packet, budget.state(), entry_id, request["request_id"], wire_hash)
                except ExecutionFailure as error:
                    raise ProviderFailure(error.code) from None
                if bounded_packet:
                    packet_attempts = [item for item in budget.state()["attempts"]
                                       if item.get("packet_sha256") == digest(self.packet)]
                    previous = [item for item in packet_attempts if item["wire_sha256"] == wire_hash]
                    planned = sum(entry["wire_sha256"] == wire_hash for entry in self.packet["entries"])
                    if (len(packet_attempts) >= self.packet["execution_policy"]["max_attempts"] or
                            len(previous) >= planned * (LIMITS["retries"] + 1) or
                            sum(item["status"] == "response_received" for item in previous) >= planned):
                        code = ("authorized_evaluation_execution_bound" if self.packet.get("execution_scope") ==
                                "remaining_revised_evaluation" else "single_pilot_already_attempted_or_completed")
                        if self.packet.get("execution_scope") == "derived_mapped_narrative":
                            code = "authorized_narrative_already_attempted_or_completed"
                        raise ProviderFailure(code)
                index = budget.reserve(request["request_id"], wire_hash, entry_id=entry_id if self.owner_policy else None)
                attempt = self.output_directory / f"attempt-{index:03d}"
                attempt.mkdir()
                write_json(attempt / "outbound.json", wire)
                write_json(attempt / "authorization_binding.json", {"authorization_sha256": digest(self.authority),
                           "packet_sha256": digest(self.packet), "execution_mode": self.mode, "input_token_estimate": estimate})
                write_json(attempt / "response_context.json", {"provider": "OpenAI", "model": MODEL,
                           "prompt_version": prompt_version, "wire_sha256": wire_hash, "execution_mode": self.mode,
                           "dependencies": DEPENDENCIES, "settings": {key: wire[key] for key in ("reasoning", "max_output_tokens", "store", "background", "tools")}})
                start = time.perf_counter()
                try:
                    previous_logging_disable = logging.root.manager.disable
                    try:
                        logging.disable(logging.CRITICAL)
                        response = self.client.responses.create(**wire)
                    finally:
                        logging.disable(previous_logging_disable)
                except Exception as error:
                    name = type(error).__name__
                    status = getattr(error, "status_code", None)
                    category = "timeout" if name == "APITimeoutError" else "rate_limit" if status == 429 or name == "RateLimitError" else "provider_failure"
                    transient = name in ("APITimeoutError", "APIConnectionError", "RateLimitError") or type(status) is int and (status == 429 or status >= 500)
                    latency = int((time.perf_counter() - start) * 1000)
                    budget.finish(index, category, None, latency)
                    write_json(attempt / "failure.json", {"category": category, "exception_type": name,
                               "status_code": status if type(status) is int else None, "latency_ms": latency,
                               "execution_mode": self.mode, "retry": retry, **safe_error_details(error)})
                    if transient and retry < retry_limit and not self.owner_policy:
                        self.sleep(1)
                        continue
                    raise ProviderFailure(category) from None
                latency = int((time.perf_counter() - start) * 1000)
                raw = response.model_dump(mode="json") if hasattr(response, "model_dump") else response
                write_json(attempt / "provider_response.json", raw)
                if not isinstance(raw, dict):
                    budget.finish(index, "malformed_provider_envelope", None, latency)
                    raise ProviderFailure("malformed_provider_envelope")
                usage_raw = raw.get("usage")
                usage = {key: usage_raw[key] for key in ("input_tokens", "output_tokens")} if isinstance(usage_raw, dict) and all(key in usage_raw for key in ("input_tokens", "output_tokens")) else None
                settled = budget.finish(index, "response_received", usage, latency)
                if raw.get("status") != "completed":
                    raise ProviderFailure("incomplete_provider_response")
                if raw.get("model") != MODEL:
                    raise ProviderFailure("model_snapshot_mismatch")
                fragments = []
                output_items = raw.get("output", [])
                if not isinstance(output_items, list):
                    raise ProviderFailure("malformed_provider_envelope")
                for message in output_items:
                    if not isinstance(message, dict):
                        raise ProviderFailure("malformed_provider_envelope")
                    if message.get("type") == "reasoning":
                        continue
                    if message.get("type") != "message":
                        raise ProviderFailure("unexpected_provider_output")
                    content = message.get("content", [])
                    if not isinstance(content, list):
                        raise ProviderFailure("malformed_provider_envelope")
                    for part in content:
                        if not isinstance(part, dict):
                            raise ProviderFailure("malformed_provider_envelope")
                        if part.get("type") == "refusal":
                            raise ProviderFailure("provider_refusal")
                        if part.get("type") != "output_text":
                            raise ProviderFailure("unexpected_provider_content")
                        if not isinstance(part.get("text"), str):
                            raise ProviderFailure("malformed_provider_envelope")
                        fragments.append(part["text"])
                if not fragments:
                    raise ProviderFailure("empty_provider_response")
                output = "".join(fragments)
                (attempt / "response_text.txt").write_text(output, encoding="utf-8")
                try:
                    parsed = parse_json(output.encode("utf-8"))
                except (ValueError, UnicodeError):
                    raise ProviderFailure("malformed_provider_json") from None
                if keyed_mapping:
                    write_json(attempt / "raw_mapping_response.json", parsed)
                    try:
                        normalized = (normalize_proposed_response if derived_inventories else normalize_candidate_response)(request, parsed)
                    except (ValueError, TypeError, KeyError):
                        raise ProviderFailure("invalid_mapping_response_format") from None
                    write_json(attempt / "normalized_mapping_response.json", normalized)
                    write_json(attempt / "normalization_binding.json", {
                        "request_sha256": digest(request), "wire_sha256": wire_hash,
                        "raw_response_sha256": digest(parsed), "normalized_response_sha256": digest(normalized),
                        "normalization": ("complete v3 column entries; inventories derived from explicit null/ambiguity; unchanged strict validation; no field choice or approval" if derived_inventories else
                                          "exact column-keyed entries to ordered list; unchanged strict validation; no filling or approval")})
                    parsed = normalized
                if corrected_explanation:
                    write_json(attempt / "raw_explanation_response.json", parsed)
                    try:
                        normalized = normalize_explanation_v2(request, parsed)
                    except (ValueError, TypeError, KeyError):
                        raise ProviderFailure("invalid_explanation_response_format") from None
                    write_json(attempt / "normalized_explanation_response.json", normalized)
                    write_json(attempt / "normalization_binding.json", {
                        "request_sha256": digest(request), "wire_sha256": wire_hash,
                        "raw_response_sha256": digest(parsed), "normalized_response_sha256": digest(normalized),
                        "normalization": "complete keyed required facts to explicit claims; no missing-value filling, unit repair or approval"})
                    parsed = normalized
                if usage is not None and (usage["input_tokens"] > LIMITS["input_tokens"] or usage["output_tokens"] > LIMITS["output_tokens"]):
                    raise ProviderFailure("reported_tokens_exceed_local_cap")
                metadata = {"provider": "OpenAI", "model": MODEL, "execution_mode": self.mode,
                            "live_ai_quality": "pending_evaluation", "provider_request_id": str(raw.get("id", "unavailable")),
                            "prompt_version": prompt_version, "latency_ms": latency, "input_token_estimate": estimate,
                            "cost_nano_usd": settled["charged_nano_usd"], "cost_kind": settled["cost_kind"],
                            "generation_settings": {"max_output_tokens": 3000, "reasoning_effort": "none", "store": False,
                                                    "background": False, "sdk_retries": 0,
                                                    "manual_retries": 0 if self.owner_policy or corrected_explanation else 1, "timeout_seconds": 30}}
                if usage is not None:
                    metadata["usage"] = usage
                write_json(attempt / "model_metadata.json", metadata)
                return parsed, metadata
        raise ProviderFailure("attempts_exhausted")
