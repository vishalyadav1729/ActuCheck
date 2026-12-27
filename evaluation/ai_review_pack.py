"""Consolidate retained evidence for human review; never make a review decision."""

from pathlib import Path
from hashlib import sha256
import json

from src.actucheck.ai_contracts import read_json, digest
from src.actucheck.ai_workflow import load_draft
from src.actucheck.provider_budget import atomic_json


def identity(path):
    path = Path(path).resolve()
    if not path.is_file():
        return {"path": str(path), "status": "not_yet_available"}
    result = {"path": str(path), "file_sha256": "sha256:" + sha256(path.read_bytes()).hexdigest()}
    if path.suffix == ".json":
        value = read_json(path)
        result["json_sha256"] = digest(value)
        if isinstance(value, dict):
            result["version"] = value.get("version")
            result["kind"] = value.get("kind", value.get("classification"))
    return result


def build_review_pack(output, packets, *, source_evidence=(), historical_packets=(), historical_decisions=(), execution_status=None):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    manifest = {"version": 1, "kind": "consolidated_phase5_human_review_pack",
        "execution_status": execution_status or {"status": "not_yet_executed"},
        "references": [], "actual_outputs": [], "source_layout_evidence": [identity(p) for p in source_evidence],
        "proposed_human_choices": [], "packet_reports": {}, "historical_packets": [identity(Path(p) / "packet_manifest.json") for p in historical_packets],
        "historical_human_decisions": [identity(p) for p in historical_decisions],
        "new_human_approvals": [], "phase5_complete": False,
        "pending_gates": ["M03/M07 explicit human mapping decisions", "Independent evaluation-reference approval",
            "Review of actual explanations", "Approved mapped deterministic workflow and source/links/counts/totals checks",
            "Separately authorized mapped-dataset narrative and human review", "Phase 4 finding mappings", "Owner-held blind evaluation",
            "D16/D18 eligibility decisions", "Dataset release"]}
    for label, directory in packets.items():
        directory = Path(directory).resolve()
        packet = read_json(directory / "packet_manifest.json")
        result = read_json(directory / "phase5_results.json")
        manifest["packet_reports"][label] = {"packet": identity(directory / "packet_manifest.json"),
            "report": identity(directory / "phase5_results.json"), "html": identity(directory / "Validation_Report.html"),
            "received_outputs": result["received_model_outputs"], "usable_outputs": result["usable_outputs"],
            "metrics": result["metrics"], "human_decisions": result["human_decisions"], "shared_usage": result["usage_evidence"],
            "budget": result.get("project_budget"), "protocol": packet.get("mapping_response_format", "array_v1")}
        manifest["references"].append({"packet": label, "independent_approval": result["reference_review_status"],
            "reference": identity(directory / "evaluation_reference.json"), "specification_sha256": packet["specification_sha256"]})
        for entry in packet["entries"]:
            folder = directory / "responses" / (entry["case_id"] + "-" + str(entry["repetition"]))
            case = next(x for x in result["cases"] if x["case_id"] == entry["case_id"] and x["repetition"] == entry["repetition"])
            item = {"packet": label, "case_id": entry["case_id"], "repetition": entry["repetition"], "task": entry["task"],
                "status": case["status"], "score": case.get("score"), "failure": case.get("failure"),
                "request": identity(directory / entry["request_path"]), "authorized_wire_sha256": entry["wire_sha256"],
                "candidate_expected_values": identity(directory / entry["expected_path"]), "response_directory": str(folder),
                "retained_files": [identity(p) for p in sorted(folder.rglob("*")) if p.is_file()] if folder.exists() else []}
            draft_path = folder / "draft/draft.json"
            if draft_path.exists():
                draft = load_draft(folder / "draft")
                item["draft_sha256"] = digest(draft)
                item["response_sha256"] = digest(draft["response"])
                item["model_metadata"] = draft["model_metadata"]
                item["response_valid"] = draft["response_valid"]
                if entry["task"] == "mapping" and entry["case_id"] in ("M03", "M07") and draft["response_valid"] and not case.get("failure"):
                    manifest["proposed_human_choices"].append({"packet": label, "case_id": entry["case_id"],
                        "exact_draft_sha256": digest(draft), "source_schema_sha256": draft["request"]["schema_sha256"],
                        "mapping_version": draft["response"]["mapping_version"], "decision": "pending", "approval_supplied": False,
                        "columns": [{"source_column": x["source_column"], "source_name": x["source_name"],
                            "model_suggestion": x["canonical_field"], "ambiguous": x["ambiguous"], "alternatives": x["alternatives"],
                            "model_evidence": x["evidence"], "owner_choice": None, "owner_decision_recorded": False}
                            for x in draft["response"]["suggestions"]]})
            manifest["actual_outputs"].append(item)
    atomic_json(output / "review_manifest.json", manifest)
    atomic_json(output / "pending_human_choices.json", {"version": 1, "kind": "pending_choices_not_approval",
        "choices": manifest["proposed_human_choices"], "recorded_owner_decisions": []})
    lines = ["# Consolidated Phase 5 human review", "", "No mapping, reference, explanation or dataset release is approved by this pack.",
        "Review references, actual outputs, independent source layout and proposed human choices separately.", "",
        "Execution status: " + json.dumps(manifest["execution_status"], ensure_ascii=True), "",
        "## Exact evidence index", "", "`review_manifest.json` records absolute paths, JSON versions/kinds, file hashes, canonical hashes, protocols, scores, usage and retained response files.",
        "`pending_human_choices.json` contains model suggestions and blank owner choices only. It is not a submitted review or approved mapping.", "",
        "## Actual outputs", "", "| Packet | Case | Repetition | Task | Status | Failed |", "| --- | --- | ---: | --- | --- | --- |"]
    for item in manifest["actual_outputs"]:
        lines.append("| " + " | ".join(str(item.get(k, "")) for k in ("packet", "case_id", "repetition", "task", "status")) + " | " + str(bool(item.get("failure"))) + " |")
    lines += ["", "## Review sequence", "",
        "1. Preserve the existing approved M02 pilot and its ambiguity false positive. Historical failed M02/M03 and their scores stay separate.",
        "2. Review the corrected actual M03 draft only if usable. Compare its exact source columns/suggestions with independent source-layout evidence; record no field choice by inference.",
        "3. Review actual M07 separately if obtained and usable. A failed mapping cannot be used in deterministic processing.",
        "4. Independently check the candidate reference derivations using docs/AI_REFERENCE_REVIEW_GUIDE.md. Agreement with model output is not proof.",
        "5. Review each actual explanation in its safely rendered Draft_Review.html, beside the request's deterministic facts and candidate expected claims. Structured checks do not certify free prose.",
        "6. Approved mapped processing and its separately authorized later narrative remain pending. No mapped-dataset narrative was authorized here.", "",
        "The original remaining cohort and corrected pilot are reported separately. Do not erase the old failed score or silently replace it with a new pilot score.",
        "Financial estimates, unknown reservations and confirmed billing are separate in the packet reports. Honor any budget halt; do not submit another request or reset accounting.", ""]
    (output / "REVIEW.md").write_text("\n".join(lines), encoding="utf-8")
    return manifest
