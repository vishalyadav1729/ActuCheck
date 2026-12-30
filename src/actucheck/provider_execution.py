"""Owner-bound narrow continuation and attempt restrictions. Entirely local."""

from pathlib import Path

from .ai_contracts import digest, read_json, review_metadata


OUTPUT_FAILURE_CODES = frozenset({"invalid_structured_output", "invalid_mapping_response_format",
    "malformed_provider_json", "incomplete_provider_response", "provider_refusal"})


class ExecutionFailure(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def execution_policy(directory, packet):
    path = Path(directory) / "owner_execution_policy.json"
    if not path.exists():
        return None
    policy = read_json(path)
    review_metadata(policy)
    allowed = policy.get("allowed_entries")
    single = policy.get("kind") == "owner_single_attempt"
    if (policy.get("version") != 1 or policy.get("kind") not in ("owner_bounded_continuation", "owner_single_attempt") or
            policy.get("decision") != "approve" or policy.get("packet_sha256") != digest(packet) or
            type(policy.get("baseline_shared_attempts")) is not int or policy["baseline_shared_attempts"] < 0 or
            type(policy.get("max_new_attempts")) is not int or policy["max_new_attempts"] < 1 or
            policy.get("continue_output_validation") is not (not single) or policy.get("stop_unknown_usage") is not True or
            not isinstance(allowed, list) or not allowed or any(e not in packet["entries"] for e in allowed) or
            len({(e["case_id"], e["repetition"]) for e in allowed}) != len(allowed)):
        raise ExecutionFailure("invalid_owner_execution_policy")
    if single and (policy["max_new_attempts"] != 1 or len(allowed) != 1):
        raise ExecutionFailure("invalid_owner_execution_policy")
    return policy


def policy_attempt(policy, packet, state, entry_id, request_id, wire_sha256):
    if policy is None:
        return
    count = policy["baseline_shared_attempts"]
    if len(state["attempts"]) < count or digest(state["attempts"][:count]) != policy["baseline_attempts_sha256"]:
        raise ExecutionFailure("owner_execution_baseline_changed")
    if not any(e["case_id"] + "-" + str(e["repetition"]) == entry_id and
               e["request_id"] == request_id and e["wire_sha256"] == wire_sha256 for e in policy["allowed_entries"]):
        raise ExecutionFailure("request_outside_owner_execution_scope")
    new = [a for a in state["attempts"][count:] if a.get("packet_sha256") == digest(packet)]
    if (len(new) >= policy["max_new_attempts"] or
            any(a.get("execution_entry_id") == entry_id or "execution_entry_id" not in a for a in new)):
        raise ExecutionFailure("owner_execution_attempt_limit")


def retained_usage_attempt(folder, entry, packet, *, live_only=True):
    """Return proof of a bounded model response with settled usage, never HTTP errors."""
    ledger = read_json(Path(packet["ledger_directory"]) / "budget.json")
    for directory in sorted((Path(folder) / "provider").glob("attempt-*")):
        context_path, raw_path = directory / "response_context.json", directory / "provider_response.json"
        if not context_path.exists() or not raw_path.exists():
            continue
        context, raw = read_json(context_path), read_json(raw_path)
        if (not isinstance(raw, dict) or raw.get("model") != packet["model"] or
                raw.get("status") not in ("completed", "incomplete") or
                context.get("model") != packet["model"] or context.get("wire_sha256") != entry["wire_sha256"] or
                live_only and context.get("execution_mode") != "live_model"):
            continue
        outbound = directory / "outbound.json"
        if not outbound.exists() or digest(read_json(outbound)) != entry["wire_sha256"]:
            continue
        index = int(directory.name.removeprefix("attempt-"))
        if not 1 <= index <= len(ledger["attempts"]):
            continue
        attempt = ledger["attempts"][index - 1]
        usage = attempt.get("usage")
        reported = raw.get("usage")
        if (attempt.get("packet_sha256") != digest(packet) or attempt.get("request_id") != entry["request_id"] or
                attempt.get("wire_sha256") != entry["wire_sha256"] or attempt.get("status") != "response_received" or
                not isinstance(usage, dict) or set(usage) != {"input_tokens", "output_tokens"} or
                any(type(value) is not int or value < 0 for value in usage.values()) or not isinstance(reported, dict) or
                any(reported.get(key) != value for key, value in usage.items())):
            continue
        return {"attempt": attempt, "provider_directory": str(directory)}
    return None


def may_continue(policy, folder, entry, packet, code):
    return bool(policy and policy["continue_output_validation"] and code in OUTPUT_FAILURE_CODES and
                retained_usage_attempt(folder, entry, packet))
