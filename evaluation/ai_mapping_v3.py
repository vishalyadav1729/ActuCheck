"""Prepare the exact reviewed M03 v3 pilot locally. Never authorize or call APIs."""

from copy import deepcopy
from pathlib import Path
import json
import shutil

from .runner import source_snapshot
from .ai_report import report, safe_path
from src.actucheck.ai_contracts import digest, read_json, write_json
from src.actucheck.provider_mapping_v3 import PROPOSED_PROMPT_VERSION, proposed_wire_request
from src.actucheck.provider_openai import packet_manifest, SharedBudget
from src.actucheck.provider_formats import PRICES, LIMITS


def prepare_m03_pilot(parent, proposal, output, *, token_counter=None):
    parent, proposal, output = Path(parent).resolve(), Path(proposal).resolve(), Path(output).resolve()
    if output.exists():
        raise ValueError("Use a fresh directory; preserve earlier packets and proposals.")
    previous = packet_manifest(parent)
    entry = deepcopy(next(e for e in previous["entries"] if e["case_id"] == "M03" and e["repetition"] == 1))
    request = read_json(safe_path(parent, entry["request_path"]))
    wire = proposed_wire_request(request)
    frozen = read_json(proposal / "proposal_manifest.json")
    if (request != read_json(proposal / "request.json") or wire != read_json(proposal / "outbound_proposed.json") or
            digest(wire) != frozen["proposed_M03_wire_sha256"] or digest(previous) != frozen["original_packet_sha256"]):
        raise ValueError("The reviewed D32 outbound candidate or its source binding changed.")
    if token_counter is None:
        import tiktoken
        encoding = tiktoken.encoding_for_model(previous["model"])
        token_counter = lambda data: len(encoding.encode(json.dumps(data, ensure_ascii=True, sort_keys=True), disallowed_special=())) + 1024
    estimate = token_counter(wire)
    if type(estimate) is not int or not 0 <= estimate <= LIMITS["input_tokens"]:
        raise ValueError("Input estimate exceeds the unchanged limit.")
    reference = read_json(parent / "evaluation_reference.json")
    if digest(reference) != previous["specification_sha256"]:
        raise ValueError("Reference changed; no expectation update is authorized.")
    state = SharedBudget(previous).state()
    guard = SharedBudget(previous).guard
    controls = guard.summary(state) if guard.installed else None
    entry["wire_sha256"] = digest(wire)
    packet = {**deepcopy(previous), "source_snapshot": source_snapshot(), "entries": [entry], "reused_outputs": [],
              "mapping_response_format": "by_column_v3", "prompt_version": PROPOSED_PROMPT_VERSION,
              "execution_scope": "single_m03_v3_pilot", "execution_policy": {"max_outputs": 1, "max_attempts": 2},
              "parent_packet_sha256": digest(previous), "preparation_decision": "D34_offline_only"}
    output.mkdir(parents=True)
    (output / "cases/M03").mkdir(parents=True)
    for relative, data in ((entry["request_path"], request), (entry["expected_path"], read_json(safe_path(parent, entry["expected_path"]))),
                           ("cases/M03/outbound.json", wire), ("evaluation_reference.json", reference), ("packet_manifest.json", packet)):
        write_json(output / relative, data)
    workbook = parent / "workbooks/M03/Claims.xlsx"
    if workbook.exists():
        (output / "workbooks/M03").mkdir(parents=True)
        shutil.copyfile(workbook, output / "workbooks/M03/Claims.xlsx")
    write_json(output / "authorization_template.json", {"version": 1, "kind": "ai_api_authorization", "decision": "pending",
        "packet_sha256": digest(packet), "budget_id": packet["budget_id"], "model": packet["model"], "authorize_install": False,
        "authorize_api": False, "reviewer": "", "approved_at": "", "rationale": "", "evidence_ref": ""})
    write_json(output / "api_execution_hold.json", {"decision": "hold", "reason": "Offline preparation only; revised packet and project API resume require explicit owner authorization."})
    costs = {"planned_calls": 1, "maximum_attempts_including_transient_retry": 2, "wire_sha256": digest(wire),
             "packet_sha256": digest(packet), "estimated_input_tokens_with_allowance": estimate,
             "planning_cost_nano_usd": estimate * PRICES["input_nano_usd_per_token"] + 1000 * PRICES["output_nano_usd_per_token"],
             "full_output_cost_nano_usd": estimate * PRICES["input_nano_usd_per_token"] + LIMITS["output_tokens"] * PRICES["output_nano_usd_per_token"],
             "budget_controls": controls, "new_api_calls": 0, "status": "pending_exact_outbound_authorization",
             "retry_warning": "One unknown-usage reservation can prevent a retry under the USD 0.42 allowance. The remaining sixteen requests are excluded."}
    write_json(output / "cost_review.json", costs)
    report(output)
    return packet, costs
