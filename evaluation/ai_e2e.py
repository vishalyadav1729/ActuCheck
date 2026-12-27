"""Stage unfamiliar workbooks and process only real, explicitly reviewed mappings."""

import json
import shutil
from pathlib import Path
from copy import deepcopy
from hashlib import sha256

from openpyxl import load_workbook

from .runner import ROOT, source_snapshot
from .application import execute, read_bundle
from .ai_prepare import read_spec
from src.actucheck.ai_contracts import read_json, write_json, digest
from src.actucheck.ai_mapping import mapping_request, schema_from_workbook, load_approved
from src.actucheck.ai_explanations import explanation_request
from src.actucheck.provider_formats import wire_request
from src.actucheck.provider_openai import packet_manifest


def stage_workbooks(directory):
    directory = Path(directory).resolve()
    packet = packet_manifest(directory)
    reference = read_json(directory / "evaluation_reference.json")
    if digest(reference) != packet["specification_sha256"]:
        raise ValueError("The frozen reference changed.")
    target = directory / "workbooks"
    target.mkdir(exist_ok=False)
    hashes = {}
    for case in reference["cases"]:
        if case["task"] != "mapping":
            continue
        folder = target / case["case_id"]
        folder.mkdir()
        path = folder / (case["role"] + ".xlsx")
        shutil.copyfile(ROOT / "tests/fixtures/golden" / path.name, path)
        book = load_workbook(path)
        try:
            sheet = book[case["role"]]
            sheet.title = case["worksheet"]
            for column, name in enumerate(case["headers"], 1):
                sheet.cell(1, column, name).data_type = "s"
            book.save(path)
        finally:
            book.close()
        expected_request = read_json(directory / "cases" / case["case_id"] / "request.json")
        if mapping_request(schema_from_workbook(path, case["role"], case["worksheet"])) != expected_request:
            raise ValueError("Staged workbook schema differs from the authorized model request.")
        hashes[path.relative_to(directory).as_posix()] = sha256(path.read_bytes()).hexdigest()
    write_json(target / "manifest.json", {"version": 1, "sha256": hashes, "source_reference_sha256": packet["specification_sha256"]})
    return hashes


def process_reviewed(directory, mappings, output):
    import sys
    directory, output = Path(directory).resolve(), Path(output).resolve()
    packet = packet_manifest(directory)
    staged = read_json(directory / "workbooks/manifest.json")
    for name, expected in staged["sha256"].items():
        path = (directory / name).resolve()
        if not path.is_relative_to(directory) or sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("The staged original workbook changed; do not silently alter consequential values.")
    output.mkdir(parents=True, exist_ok=False)
    command = [sys.executable, "-m", "src.actucheck"]
    approvals = {}
    for role, case_id in (("Policies", "M02"), ("Claims", "M03"), ("Controls", "M07")):
        path = directory / "workbooks" / case_id / (role + ".xlsx")
        schema = schema_from_workbook(path, role, role + " Export")
        _, record = load_approved(mappings[role], schema)
        draft = record["document"]["draft"]
        if draft["model_metadata"].get("execution_mode") != "live_model":
            raise ValueError("The live end-to-end path requires an actual model draft, not a test double.")
        request = read_json(directory / "cases" / case_id / "request.json")
        if draft["request"] != request:
            raise ValueError("Approved mapping is from another prepared schema request.")
        approvals[role] = record
        command += ["--" + role.lower(), str(path), "--" + role.lower() + "-sheet", role + " Export",
                    "--" + role.lower() + "-mapping", str(Path(mappings[role]).resolve())]
    command += ["--portfolio", "DEMO_AUTO", "--month", "2025-01", "--reconcile", "--output-dir", str(output / "run")]
    execution = execute(command, ROOT, output / "logs")
    write_json(output / "mapping_processing.json", {"packet_sha256": digest(packet), "execution": execution, "approvals": approvals})
    bundle = read_bundle(output / "run")
    # Independent constants from the accepted hand reference, never model suggestions.
    expected = {"earned_premium": 45000, "paid_loss_to_date": 55000, "case_reserve": 30000, "reported_incurred_loss": 85000}
    actual = {item["metric"]: item["verified_cents"] for item in bundle["evidence"]["phase3"]["financial"]}
    counts = {item["metric"]: item["verified_count"] for item in bundle["evidence"]["phase3"]["populations"]}
    checks = {"golden_amounts": actual == expected, "golden_counts": counts == {"policy_term_count": 5, "claim_count": 4},
              "all_four_links_matched": len(bundle["evidence"]["links"]) == 4 and all(item["status"] == "matched" for item in bundle["evidence"]["links"]),
              "dataset_provisional": bundle["receipt"]["dataset_status"] == "provisional",
              "source_workbooks_preserved": all(sha256((directory / name).read_bytes()).hexdigest() == expected_hash for name, expected_hash in staged["sha256"].items())}
    write_json(output / "e2e_processing_result.json", {"status": "passed" if all(checks.values()) else "failed", "checks": checks,
               "live_mapping_provenance": True, "narrative_review": "pending", "software": source_snapshot()})
    return checks


def derived_packet(parent, run_directory, output):
    """Create a new hash-bound request; it requires new authorization, same budget."""
    parent, output = Path(parent).resolve(), Path(output).resolve()
    packet = packet_manifest(parent)
    output.mkdir(parents=True, exist_ok=False)
    request = explanation_request(Path(run_directory))
    folder = output / "cases/E2E"
    folder.mkdir(parents=True)
    write_json(folder / "request.json", request)
    write_json(folder / "outbound.json", wire_request(request))
    from .ai_prepare import expected_claims
    reference = read_json(parent / "evaluation_reference.json")
    gold = next(case for case in reference["cases"] if case.get("reference_case") == "golden")
    policy_case = next(item for item in reference["cases"] if item["case_id"] == "M02")
    expected_findings = [{"rule_id": "INT007", "severity": "informational", "role": "Policies", "row": 1,
                          "field": policy_case["headers"][9]}]
    case = {"case_id": "E2E", "task": "explanation", "expected_financial": gold["expected_financial"],
            "expected_populations": gold["expected_populations"], "expected_findings": expected_findings, "description": "Narrative after actual human-approved mapped processing."}
    expected = expected_claims(case, request)
    facts = {fact["evidence_id"]: fact["values"] for fact in request["facts"]}
    from src.actucheck.ai_contracts import scalar_equal
    if any(not scalar_equal(facts[claim["evidence_id"]].get(claim["field"]), claim["value"]) for claim in expected):
        raise ValueError("Mapped deterministic results differ from the independent end-to-end reference.")
    if len([fact for fact in request["facts"] if fact["kind"] == "finding"]) != 1:
        raise ValueError("The mapped run has unexpected findings; retain them and investigate.")
    write_json(folder / "expected.json", {"claims": expected})
    derived_reference = {**reference, "cases": [case], "repeat_cases": [], "repetitions": 1, "parent_packet_sha256": digest(packet)}
    write_json(output / "evaluation_reference.json", derived_reference)
    from src.actucheck.provider_formats import PROMPT_VERSION, LIMITS
    updated = {**packet, "source_snapshot": source_snapshot(), "specification_sha256": digest(derived_reference),
               "mapping_response_format": "array_v1", "prompt_version": PROMPT_VERSION,
               "execution_scope": "derived_mapped_narrative", "reused_outputs": [],
               "execution_policy": {"max_outputs": 1, "max_attempts": LIMITS["retries"] + 1},
               "source_run_directory": str(Path(run_directory).resolve()),
               "parent_packet_sha256": digest(packet), "entries": [{"case_id": "E2E", "task": "explanation", "repetition": 1,
               "request_path": "cases/E2E/request.json", "expected_path": "cases/E2E/expected.json", "request_id": request["request_id"], "wire_sha256": digest(wire_request(request))}]}
    write_json(output / "packet_manifest.json", updated)
    template = read_json(parent / "authorization_template.json")
    write_json(output / "authorization_template.json", {**template, "decision": "pending", "authorize_api": False,
        "authorize_install": False, "reviewer": "", "approved_at": "", "rationale": "", "evidence_ref": "",
        "packet_sha256": digest(updated)})
    write_json(output / "api_execution_hold.json", {"decision": "hold", "reason": "Derived mapped narrative requires its own exact outbound authorization and shared project budget resume."})
    return updated
