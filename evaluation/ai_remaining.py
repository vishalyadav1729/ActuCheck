"""Prepare a complete revised cohort locally; never authorize or execute requests."""

from copy import deepcopy
from pathlib import Path
import json
import shutil

from .runner import source_snapshot
from .ai_report import report
from src.actucheck.ai_contracts import digest, read_json, write_json
from src.actucheck.ai_mapping import load_approved
from src.actucheck.ai_workflow import load_draft
from src.actucheck.provider_formats import LIMITS, PRICES, PROMPT_VERSION, wire_request
from src.actucheck.provider_mapping_v2 import CANDIDATE_PROMPT_VERSION, candidate_wire_request
from src.actucheck.provider_openai import SharedBudget, packet_manifest


def prepare_remaining(parent, pilot, output, *, token_counter=None):
    parent, pilot, output = Path(parent).resolve(), Path(pilot).resolve(), Path(output).resolve()
    if output in (parent, pilot) or (output / "packet_manifest.json").exists():
        raise ValueError("Use a fresh remaining-packet directory, preserving prior packets.")
    original, previous = packet_manifest(parent), packet_manifest(pilot)
    reference = read_json(parent / "evaluation_reference.json")
    if digest(reference) != original["specification_sha256"] or previous.get("parent_packet_sha256") != digest(original):
        raise ValueError("Original reference or pilot parent binding changed.")
    if previous["budget_id"] != original["budget_id"] or previous["ledger_directory"] != original["ledger_directory"]:
        raise ValueError("The revised cohort must share the original ledger.")
    source_folder = pilot / "responses/M02-1"
    draft = load_draft(source_folder / "draft")
    if not draft["response_valid"] or draft["model_metadata"].get("execution_mode") != "live_model":
        raise ValueError("Reusing a pilot requires an actual valid model output.")
    _, approval = load_approved(source_folder / "review/approved_mapping.json", draft["request"]["source_schema"])
    if approval["document"]["draft"] != draft:
        raise ValueError("M02 approval is bound to a different pilot draft.")
    if token_counter is None:
        import tiktoken
        encoding = tiktoken.encoding_for_model(original["model"])
        token_counter = lambda wire: len(encoding.encode(json.dumps(wire, ensure_ascii=True, sort_keys=True), disallowed_special=())) + 1024
    ledger = SharedBudget(original).state()
    baseline_attempts = len(ledger["attempts"])
    output.mkdir(parents=True, exist_ok=True)
    shutil.copytree(parent / "cases", output / "cases")
    shutil.copytree(parent / "workbooks", output / "workbooks")
    write_json(output / "evaluation_reference.json", reference)
    wires = {}
    for case in reference["cases"]:
        folder = output / "cases" / case["case_id"]
        request = read_json(folder / "request.json")
        old_wire = read_json(folder / "outbound.json")
        if old_wire != wire_request(request):
            raise ValueError("Original prepared outbound request changed.")
        wire = candidate_wire_request(request) if case["task"] == "mapping" else old_wire
        wires[case["case_id"]] = wire
        # Only the newly copied preview is replaced. Original files stay intact.
        (folder / "outbound.json").write_text(json.dumps(wire, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    entries, reused, previews = [], [], []
    for original_entry in original["entries"]:
        case_id = original_entry["case_id"]
        entry = {**deepcopy(original_entry), "wire_sha256": digest(wires[case_id])}
        if case_id == "M02" and entry["repetition"] == 1:
            if (draft["request"] != read_json(output / entry["request_path"]) or
                    not any(e["wire_sha256"] == entry["wire_sha256"] for e in previous["entries"])):
                raise ValueError("Pilot repetition differs from the revised request/prompt/schema.")
            reused.append({**entry, "source_packet_directory": str(pilot), "source_packet_sha256": digest(previous),
                           "source_output_directory": "responses/M02-1", "draft_sha256": digest(draft)})
            continue
        estimate = token_counter(wires[case_id])
        if type(estimate) is not int or not 0 <= estimate <= LIMITS["input_tokens"]:
            raise ValueError("A remaining request exceeds the existing input estimate limit.")
        entries.append(entry)
        previews.append({"case_id": case_id, "repetition": entry["repetition"], "task": entry["task"],
                         "wire_sha256": entry["wire_sha256"], "request_id": entry["request_id"],
                         "prompt_version": CANDIDATE_PROMPT_VERSION if entry["task"] == "mapping" else PROMPT_VERSION,
                         "estimated_input_tokens_with_allowance": estimate, "output_token_cap": LIMITS["output_tokens"]})
    max_attempts = min(LIMITS["attempts"] - baseline_attempts, len(entries) * (LIMITS["retries"] + 1))
    if max_attempts < len(entries):
        raise ValueError("The shared attempt limit cannot accommodate the proposed planned calls.")
    packet = {**deepcopy(original), "source_snapshot": source_snapshot(), "prompt_version": CANDIDATE_PROMPT_VERSION,
              "mapping_response_format": "by_column_v2", "execution_scope": "remaining_revised_evaluation",
              "execution_policy": {"max_outputs": len(entries), "max_attempts": max_attempts},
              "entries": entries, "reused_outputs": reused, "parent_packet_sha256": digest(original),
              "pilot_packet_sha256": digest(previous), "preparation_decision": "D30",
              "approved_M02_mapping_path": str(source_folder / "review/approved_mapping.json")}
    write_json(output / "packet_manifest.json", packet)
    write_json(output / "authorization_template.json", {
        "version": 1, "kind": "ai_api_authorization", "decision": "pending", "packet_sha256": digest(packet),
        "budget_id": packet["budget_id"], "model": packet["model"], "authorize_install": False, "authorize_api": False,
        "reviewer": "", "approved_at": "", "rationale": "", "evidence_ref": ""})
    write_json(output / "api_execution_hold.json", {"decision": "hold", "reason": "Changed remaining packet awaits explicit owner outbound authorization; preparation is not execution consent."})
    committed = sum(item["charged_nano_usd"] for item in ledger["attempts"])
    estimate_inputs = sum(item["estimated_input_tokens_with_allowance"] for item in previews)
    bound_per_attempt = LIMITS["input_tokens"] * PRICES["input_nano_usd_per_token"] + LIMITS["output_tokens"] * PRICES["output_nano_usd_per_token"]
    costs = {"planned_new_calls": len(entries), "mapping_calls": sum(e["task"] == "mapping" for e in entries),
             "explanation_calls": sum(e["task"] == "explanation" for e in entries), "reused_outputs": len(reused),
             "full_revised_cohort_outputs": len(entries) + len(reused), "baseline_shared_attempts": baseline_attempts,
             "maximum_new_attempts_including_retries": max_attempts, "shared_cap_nano_usd": LIMITS["budget_nano_usd"],
             "existing_estimates_plus_reservations_nano_usd": committed,
             "remaining_budget_nano_usd": LIMITS["budget_nano_usd"] - committed,
             "estimated_input_tokens_with_allowance": estimate_inputs,
             "estimated_cost_at_local_inputs_and_1000_output_tokens_each_nano_usd": estimate_inputs * PRICES["input_nano_usd_per_token"] + len(entries) * 1000 * PRICES["output_nano_usd_per_token"],
             "estimated_cost_at_local_inputs_and_max_output_nano_usd": estimate_inputs * PRICES["input_nano_usd_per_token"] + len(entries) * LIMITS["output_tokens"] * PRICES["output_nano_usd_per_token"],
             "all_planned_calls_token_bound_estimate_nano_usd": len(entries) * bound_per_attempt,
             "all_available_new_attempts_token_bound_estimate_nano_usd": max_attempts * bound_per_attempt,
             "unknown_usage_reservation_per_attempt_nano_usd": PRICES["model_context_tokens"] * PRICES["input_nano_usd_per_token"] + LIMITS["output_tokens"] * PRICES["output_nano_usd_per_token"],
             "caveat": "Estimates at pinned uncached rates, not charges. Unknown-usage reservations may stop the batch early; no cap/ledger reset is allowed."}
    write_json(output / "outbound_index.json", {"packet_sha256": digest(packet), "requests": previews, "costs": costs,
               "scope": "M01 rerun for uniform revised mapping protocol; M02 repetitions 2/3; M03-M07 once; E01-E08 once plus E04/E06 repetitions 2/3. Reuse approved revised M02-1 by immutable source reference. No mapped-dataset narrative call."})
    report(output)
    return packet, costs
