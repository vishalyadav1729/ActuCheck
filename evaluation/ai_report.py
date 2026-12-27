"""Render actual AI output evidence and pending gates without inventing quality scores."""

import html
import json
from pathlib import Path
import platform
import sys
from importlib.metadata import version, PackageNotFoundError

from .ai_prepare import expected_claims
from .ai_score import score_mapping, score_explanation, normalized_response, ratio, malformed_mapping_score, malformed_explanation_score
from .runner import source_snapshot
from src.actucheck.ai_contracts import digest, read_json, review_metadata
from src.actucheck.ai_workflow import load_draft
from src.actucheck.ai_mapping import load_approved
from src.actucheck.ai_explanations import approve_explanation, explanation_request
from src.actucheck.provider_openai import packet_manifest, SharedBudget, atomic_json
from src.actucheck.provider_execution import retained_usage_attempt, OUTPUT_FAILURE_CODES


def safe_path(root, relative):
    result = (root / relative).resolve()
    if not result.is_relative_to(root.resolve()):
        raise ValueError("Packet path leaves the packet directory.")
    return result


def human_decision(folder, draft, source_run_directory):
    directory = folder / "review"
    if not (directory / "review_outcome.json").exists():
        return {"status": "pending"}
    outcome = read_json(directory / "review_outcome.json")
    if outcome.get("status") != "recorded":
        return {"status": "rejected_submission", "outcome": outcome}
    submitted = read_json(directory / "submitted_review.json")
    review = submitted["review"]
    review_metadata(review)
    if submitted["draft"] != draft or review["draft_sha256"] != digest(draft):
        raise ValueError("Human decision differs from the actual model draft.")
    result = {"status": "approved" if review["decision"] == "approve" else "rejected", "review": review}
    if draft["request"]["kind"] == "mapping_request":
        if review["decision"] == "approve":
            _, record = load_approved(directory / "approved_mapping.json", draft["request"]["source_schema"])
            if record["document"]["draft"] != draft:
                raise ValueError("Human mapping approval refers to another model output.")
            suggested = {item["source_column"]: item["canonical_field"] for item in draft["response"]["suggestions"]}
            result["overrides_or_resolutions"] = sum(choice["canonical_field"] != suggested.get(choice["source_column"]) for choice in review["choices"])
    else:
        decision = approve_explanation(draft, review, explanation_request(source_run_directory))
        if read_json(directory / "explanation_decision.json") != decision:
            raise ValueError("Narrative review artifact differs from the recorded decision.")
    return result


def end_to_end_status(directory):
    folder = directory / "e2e"
    path = folder / "e2e_processing_result.json"
    if not path.exists():
        return {"status": "not_evaluated", "reason": "Actual model mappings need explicit human approval before processing."}
    processing = read_json(path)
    if processing["status"] != "passed":
        return {"status": "failed", "processing": processing}
    from .application import read_bundle
    bundle = read_bundle(folder / "run")
    inputs = bundle["evidence"]["phase3"]["original_inputs"]
    if any((sheet.get("mapping_audit") or {}).get("document", {}).get("draft", {}).get("model_metadata", {}).get("execution_mode") != "live_model" for sheet in inputs):
        return {"status": "not_evaluated", "reason": "Offline mappings cannot establish a live end-to-end path."}
    narrative = folder / "narrative_packet/responses/E2E-1"
    if not (narrative / "draft/draft.json").exists():
        return {"status": "pending_narrative", "processing": processing}
    draft = load_draft(narrative / "draft")
    if draft["model_metadata"].get("execution_mode") != "live_model":
        return {"status": "not_evaluated", "reason": "Narrative came from an offline test."}
    decision = human_decision(narrative, draft, folder / "run")
    return {"status": "passed" if decision["status"] == "approved" else "pending_narrative_review", "processing": processing, "narrative_review": decision}


def report(directory):
    directory = Path(directory).resolve()
    packet = packet_manifest(directory)
    reference = read_json(directory / "evaluation_reference.json")
    if digest(reference) != packet["specification_sha256"]:
        raise ValueError("The frozen AI evaluation reference changed.")
    cases = {case["case_id"]: case for case in reference["cases"]}
    outcomes, offline = [], []
    reused = packet.get("reused_outputs", [])
    for entry in packet["entries"] + reused:
        identifier = entry["case_id"] + "-" + str(entry["repetition"])
        folder = directory / "responses" / identifier
        item = {"case_id": entry["case_id"], "repetition": entry["repetition"], "task": entry["task"], "status": "not_evaluated"}
        if "source_packet_directory" in entry:
            source = Path(entry["source_packet_directory"]).resolve()
            source_packet = packet_manifest(source)
            if digest(source_packet) != entry["source_packet_sha256"]:
                raise ValueError("Reused output source packet changed.")
            if not any(e["request_id"] == entry["request_id"] and e["wire_sha256"] == entry["wire_sha256"]
                       for e in source_packet["entries"]):
                raise ValueError("Reused output request or exact wire differs from the cohort.")
            folder = safe_path(source, entry["source_output_directory"])
            item["reused_from"] = {"packet_sha256": entry["source_packet_sha256"], "draft_sha256": entry["draft_sha256"]}
        draft_path = folder / "draft" / "draft.json"
        if (folder / "failure.json").exists():
            item["failure"] = read_json(folder / "failure.json")
        if draft_path.exists():
            draft = load_draft(folder / "draft")
            if "draft_sha256" in entry and digest(draft) != entry["draft_sha256"]:
                raise ValueError("Reused actual draft changed.")
            if draft["request"]["request_id"] != entry["request_id"]:
                raise ValueError("AI output is bound to another request.")
            if draft["model_metadata"].get("execution_mode") != "live_model":
                offline.append({**item, "status": "offline_test_excluded"})
                continue
            case = cases[entry["case_id"]]
            expected = {"mapping": case["expected"]} if entry["task"] == "mapping" else {"claims": expected_claims(case, draft["request"])}
            if read_json(safe_path(directory, entry["expected_path"])) != expected:
                raise ValueError("Prepared expected values differ from the frozen reference.")
            score = score_mapping(expected["mapping"], draft) if entry["task"] == "mapping" else score_explanation(expected["claims"], draft)
            item.update(status="evaluated", score=score, model_metadata=draft["model_metadata"], response_digest=normalized_response(draft),
                        human_review=human_decision(folder, draft, Path(packet.get("source_run_directory", directory / "cases" / entry["case_id"] / "deterministic/run"))))
        elif (folder / "failure.json").exists():
            item.update(status="execution_error", failure=read_json(folder / "failure.json"))
            if entry["task"] == "mapping":
                for raw_path in sorted((folder / "provider").glob("attempt-*/raw_mapping_response.json")):
                    context = read_json(raw_path.parent / "response_context.json")
                    if context.get("execution_mode") != "live_model":
                        continue
                    if context.get("wire_sha256") != entry["wire_sha256"]:
                        raise ValueError("Failed actual response is bound to another wire request.")
                    expected = {"mapping": cases[entry["case_id"]]["expected"]}
                    if read_json(safe_path(directory, entry["expected_path"])) != expected:
                        raise ValueError("Failed-response reference differs from the frozen specification.")
                    request = read_json(safe_path(directory, entry["request_path"]))
                    item.update(retained_failed_model_output=True,
                                score=malformed_mapping_score(expected["mapping"], request, [item["failure"]]))
                    review_path = folder / "failure_review.json"
                    if review_path.exists():
                        review = read_json(review_path)
                        review_metadata(review)
                        if (review["decision"] != "reject" or review.get("choices") not in (None, []) or
                                review.get("packet_sha256") != digest(packet) or
                                review.get("request_sha256") != digest(request) or
                                review.get("wire_sha256") != entry["wire_sha256"] or
                                review.get("response_sha256") != digest(read_json(raw_path))):
                            raise ValueError("Failed-response review must reject the exact retained response without mapping choices.")
                        item["human_review"] = {"status": "rejected", "review_kind": "failed_response_rejection_only", "review": review}
                    break
            if ("score" not in item and item["failure"].get("code") in OUTPUT_FAILURE_CODES and
                    retained_usage_attempt(folder, entry, packet)):
                request = read_json(safe_path(directory, entry["request_path"]))
                expected = ({"mapping": cases[entry["case_id"]]["expected"]} if entry["task"] == "mapping" else
                            {"claims": expected_claims(cases[entry["case_id"]], request)})
                if read_json(safe_path(directory, entry["expected_path"])) != expected:
                    raise ValueError("Failed-response reference differs from the frozen specification.")
                score = (malformed_mapping_score(expected["mapping"], request, [item["failure"]]) if entry["task"] == "mapping" else
                         malformed_explanation_score(expected["claims"], [item["failure"]]))
                item.update(retained_failed_model_output=True, score=score)
        outcomes.append(item)
    live = [item for item in outcomes if item["status"] == "evaluated"]
    errors = [item for item in outcomes if "failure" in item]
    usable = [item for item in live if item["score"]["status"] != "malformed" and
              "usage" in item["model_metadata"] and "failure" not in item]
    budget_path = Path(packet["ledger_directory"]) / "budget.json"
    budget = SharedBudget(packet).state() if budget_path.exists() else {"attempts": []}
    variability = []
    for case_id in reference.get("repeat_cases", []):
        repeats = [item for item in live if item["case_id"] == case_id]
        variability.append({"case_id": case_id, "planned_repetitions": reference["repetitions"], "completed": len(repeats),
                            "distinct_normalized_outputs": len({item["response_digest"] for item in repeats}),
                            "status": "evaluated" if len(repeats) == reference["repetitions"] else "not_evaluated"})
    mapping_scores = [item["score"] for item in outcomes if item["task"] == "mapping" and "score" in item]
    narrative_scores = [item["score"] for item in outcomes if item["task"] == "explanation" and "score" in item]
    correct = sum(score["correct"] for score in mapping_scores)
    wrong = sum(score["incorrect"] for score in mapping_scores)
    missed = sum(score["missed"] for score in mapping_scores)
    narrative_correct = sum(score["correct_required_claims"] for score in narrative_scores)
    narrative_required = sum(score["required_claims"] for score in narrative_scores)
    ref_review = "candidate_pending_independent_review"
    if (directory / "reference_review.json").exists():
        decision = read_json(directory / "reference_review.json")
        review_metadata(decision)
        if decision.get("reference_sha256") != packet["specification_sha256"]:
            raise ValueError("Reference review refers to different expected values.")
        if decision["decision"] == "approve":
            ref_review = "independently_reviewed"
    result = {"version": 1, "classification": "actual_model_output_evaluation", "status": "pending",
              "reference_review_status": ref_review, "packet_sha256": digest(packet),
              "live_model": "evaluated" if len(live) == len(packet["entries"]) + len(reused) else "partially_evaluated" if live else "not_evaluated", "prepared_cases": len(cases),
              "planned_outputs": len(packet["entries"]) + len(reused), "planned_new_calls": len(packet["entries"]),
              "reused_outputs": len(reused), "evaluated_outputs": len(live), "execution_errors": len(errors),
              "retained_failed_model_outputs": sum(item.get("retained_failed_model_output", False) for item in outcomes),
              "received_model_outputs": len(live) + sum(item.get("retained_failed_model_output", False) for item in outcomes),
              "usable_outputs": len(usable),
              "cases": outcomes, "offline_outputs_excluded": offline, "variability": variability,
              "shared_attempt_count": len(budget["attempts"]),
              "estimated_or_reserved_cost_nano_usd": sum(item["charged_nano_usd"] for item in budget["attempts"]),
              "usage_evidence": {
                  "reported_attempts": sum("usage" in item for item in budget["attempts"]),
                  "unknown_usage_attempts": sum("usage" not in item for item in budget["attempts"]),
                  "input_tokens": sum(item.get("usage", {}).get("input_tokens", 0) for item in budget["attempts"]),
                  "output_tokens": sum(item.get("usage", {}).get("output_tokens", 0) for item in budget["attempts"]),
                  "usage_based_estimated_cost_nano_usd": sum(item["charged_nano_usd"] for item in budget["attempts"] if "usage" in item),
                  "unknown_usage_reservations_nano_usd": sum(item["charged_nano_usd"] for item in budget["attempts"] if "usage" not in item),
                  "remaining_budget_nano_usd": packet["limits"]["budget_nano_usd"] - sum(item["charged_nano_usd"] for item in budget["attempts"])},
              "cost_kind": "published_rate_estimates_plus_conservative_unknown_usage_reservations; not an invoice",
              "metrics": {"mapping_precision": ratio(correct, correct + wrong), "mapping_recall": ratio(correct, correct + missed),
                          "correct_mappings": correct, "incorrect_mappings": wrong, "missed_mappings": missed,
                          "required_narrative_claim_accuracy": ratio(narrative_correct, narrative_required),
                          "completed_output_fraction": ratio(len(live), len(packet["entries"]) + len(reused)),
                          "usable_output_fraction": ratio(len(usable), len(packet["entries"]) + len(reused)),
                          "response_latencies_ms": [item["model_metadata"]["latency_ms"] for item in live],
                          "malformed_outputs": sum(score["status"] == "malformed" for score in mapping_scores + narrative_scores)},
              "human_decisions": {status: sum(item.get("human_review", {}).get("status") == status for item in outcomes)
                                  for status in ("approved", "rejected", "pending", "rejected_submission")},
              "human_mapping_review": "pending" if any(item["status"] != "evaluated" or
                  item.get("human_review", {}).get("status") not in ("approved", "rejected")
                  for item in outcomes if item["task"] == "mapping") or not any(item["task"] == "mapping" for item in outcomes) else "decisions_recorded",
              "human_narrative_review": "pending" if any(item["status"] != "evaluated" or
                  item.get("human_review", {}).get("status") not in ("approved", "rejected")
                  for item in outcomes if item["task"] == "explanation") or not any(item["task"] == "explanation" for item in outcomes) else "decisions_recorded",
              "end_to_end_live_path": end_to_end_status(directory),
              "prior_failed_executions": [read_json(path) for path in sorted((directory / "archived_failures").glob("*/failure.json"))],
              "gates": reference["gates"], "phase5_complete": False}
    result["api_execution"] = "owner_deferred" if (directory / "api_execution_hold.json").exists() and not (directory / "api_execution_resume.json").exists() else "explicit_authorization_required_or_checked_at_execution"
    if (directory / "api_execution_pause.json").exists() and not (directory / "api_execution_pause_resume.json").exists():
        result["api_execution"] = "owner_paused"
    project_budget = SharedBudget(packet).guard
    if project_budget.installed:
        try:
            result["project_budget"] = project_budget.summary(budget)
        except (OSError, ValueError, KeyError, TypeError):
            result["project_budget"] = {"status": "invalid_accounting_API_calls_blocked"}
    result["gates"] = {**result["gates"], "actual_model_outputs": result["live_model"],
                       "new_ai_reference": ref_review,
                       "live_ai_quality": "pending_independent_reference_and_human_review" if live else "not_evaluated"}
    result["software"] = source_snapshot()
    dependencies = {}
    for name in ("openai", "tiktoken", "openpyxl", "pytest"):
        try:
            dependencies[name] = version(name)
        except PackageNotFoundError:
            dependencies[name] = "not_installed"
    result["environment"] = {"python": sys.version, "platform": platform.platform(), "dependencies": dependencies}
    result["phase5_complete"] = (len(live) == len(packet["entries"]) + len(reused) and not errors and
        ref_review == "independently_reviewed" and result["end_to_end_live_path"]["status"] == "passed" and
        all(item.get("human_review", {}).get("status") in ("approved", "rejected") for item in live))
    if result["phase5_complete"]:
        result["status"] = "component_evaluated_and_reviewed"
    verification = directory / "local_verification.json"
    if verification.exists():
        result["offline_verification"] = read_json(verification)
    atomic_json(directory / "phase5_results.json", result)
    escaped = lambda value: html.escape(json.dumps(value, ensure_ascii=True, indent=2))
    document = ("<!doctype html><html lang='en'><meta charset='utf-8'><title>ActuCheck Phase 5 validation</title>"
                "<style>body{font:16px/1.5 system-ui;max-width:1200px;margin:40px auto;padding:20px}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f2f5f8;padding:16px}table{border-collapse:collapse}td,th{border:1px solid #ccd;padding:8px}</style>"
                "<h1>ActuCheck Phase 5 validation report</h1><p>" + ("Phase 5 component evaluated and reviewed. " if result["phase5_complete"] else "Phase 5 completion pending. ") + "Offline tests are separate from actual model evidence. "
                "New expectations await independent review. No zero-call quality score is reported.</p>"
                "<h2>Scope, requests and cost</h2><pre>" + escaped({k: v for k, v in result.items() if k not in ("cases", "offline_outputs_excluded", "variability")}) + "</pre>"
                "<h2>Per-case actual evidence</h2>" + "".join("<details><summary>" + html.escape(item["case_id"] + "/" + str(item["repetition"]) + " " + item["status"]) + "</summary><pre>" + escaped(item) + "</pre></details>" for item in outcomes)
                + "<h2>Repeated-run variability</h2><pre>" + escaped(variability) + "</pre>"
                "<h2>Limits and decisions</h2><p>Metrics apply only to this constructed sample. Unknown usage is conservatively reserved. "
                "Structured factual checks cannot certify all free prose. Owner mapping/narrative decisions, independently reviewed references, "
                "Phase 4 finding-mapping approval, blind evaluation and D16/D18 remain separate gates.</p></html>")
    target = directory / ".Validation_Report.html"
    target.write_text(document, encoding="utf-8")
    target.replace(directory / "Validation_Report.html")
    return result
