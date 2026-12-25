"""Prepare synthetic outbound requests and immutable previews without any provider."""

import json
from hashlib import sha256
from pathlib import Path
from copy import deepcopy

from .application import run_application, compare_case
from .runner import ROOT, DEFAULT_SPEC, load_spec, source_snapshot
from src.actucheck.ai_contracts import digest, read_json, write_json
from src.actucheck.ai_mapping import source_schema, mapping_request
from src.actucheck.ai_explanations import explanation_request
from src.actucheck.provider_formats import MODEL, PROMPT_VERSION, LIMITS, PRICES, DEPENDENCIES, wire_request


AI_SPEC = ROOT / "evaluation/ai_spec_v1.json"


def read_spec(path=AI_SPEC):
    spec = read_json(path)
    if spec["version"] != 1 or spec["review_status"] not in ("candidate_pending_independent_review", "independently_approved"):
        raise ValueError("Use the versioned AI reference with explicit review status.")
    ids = [case["case_id"] for case in spec["cases"]]
    if len(ids) != len(set(ids)) or any(not name.isalnum() for name in ids):
        raise ValueError("AI case IDs must be unique safe names.")
    for name, expected in spec["references"].items():
        if sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError("The independent AI reference source changed.")
    return spec


def expected_claims(case, request):
    claims = []
    for key, fields in (("financial", case["expected_financial"]), ("populations", case["expected_populations"])):
        names = ("metric", "basis", "currency", "verified_cents", "control_cents", "variance_cents", "status") if key == "financial" else ("status", "control_count", "verified_count")
        for metric, values in fields.items():
            for name in names:
                value = metric if name == "metric" else values[name] if name in values else "CAD" if name == "currency" else None
                claims.append({"evidence_id": key + ":" + metric, "field": name, "value": value})
    for label in case["expected_findings"]:
        candidates = [f for f in request["facts"] if f["kind"] == "finding" and f["values"]["rule_id"] == label["rule_id"]
                      and any(s["role"] == label["role"] and s["row"] == label["row"] and s["field"] == label["field"] for s in f["sources"][:1])]
        if len(candidates) != 1:
            raise ValueError("Independent finding did not match a unique deterministic evidence record.")
        for field in ("rule_id", "severity"):
            claims.append({"evidence_id": candidates[0]["evidence_id"], "field": field, "value": label[field]})
    return claims


def prepare(directory):
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=False)
    spec = read_spec()
    write_json(directory / "evaluation_reference.json", spec)
    baseline = load_spec(DEFAULT_SPEC)
    definitions = {c["case_id"]: c for c in baseline["cases"]}
    entries = []
    for case in spec["cases"]:
        print("Preparing " + case["case_id"], flush=True)
        folder = directory / "cases" / case["case_id"]
        folder.mkdir(parents=True)
        if case["task"] == "mapping":
            request = mapping_request(source_schema(case["role"], case["worksheet"], [(s, "s") for s in case["headers"]]))
            expected = {"mapping": case["expected"]}
        else:
            definition = deepcopy(definitions[case["reference_case"]])
            extras = []
            if definition.get("inventory"):
                inventory = folder / "inventory.json"
                write_json(inventory, baseline["inventories"][definition["inventory"]])
                extras = ["--expected-inventory", str(inventory)]
            run = run_application(definition, ROOT / "tests/fixtures", folder / "deterministic", ROOT, extras)
            comparison = compare_case(definition, run)
            write_json(folder / "deterministic_comparison.json", comparison)
            if comparison["status"] != "passed":
                raise ValueError("Deterministic preflight failed; no model request prepared.")
            request = explanation_request(folder / "deterministic/run")
            expected = {"claims": expected_claims(case, request)}
        write_json(folder / "request.json", request)
        write_json(folder / "expected.json", expected)
        wire = wire_request(request)
        write_json(folder / "outbound.json", wire)
        repetitions = spec["repetitions"] if case["case_id"] in spec["repeat_cases"] else 1
        for repetition in range(1, repetitions + 1):
            entries.append({"case_id": case["case_id"], "repetition": repetition, "task": case["task"],
                            "request_path": f"cases/{case['case_id']}/request.json", "request_id": request["request_id"],
                            "wire_sha256": digest(wire), "expected_path": f"cases/{case['case_id']}/expected.json"})
    manifest = {"version": 1, "kind": "ai_packet", "specification_sha256": digest(spec),
                "source_snapshot": source_snapshot(), "provider": "OpenAI", "model": MODEL,
                "prompt_version": PROMPT_VERSION, "limits": LIMITS, "prices": PRICES, "dependencies": DEPENDENCIES,
                "entries": entries, "reference_review_status": spec["review_status"],
                "outbound_fields": "See docs/AI_INTEGRATION_PROPOSAL.md; exact payloads are cases/*/outbound.json",
                "budget_id": "actucheck-phase5-2026-12-25", "ledger_directory": str((ROOT / "runs/phase5-shared-budget").resolve())}
    write_json(directory / "packet_manifest.json", manifest)
    write_json(directory / "authorization_template.json", {"version": 1, "kind": "ai_api_authorization", "decision": "pending",
                "packet_sha256": digest(manifest), "budget_id": manifest["budget_id"], "model": MODEL,
                "authorize_install": False, "authorize_api": False, "reviewer": "", "approved_at": "", "rationale": "", "evidence_ref": ""})
    write_json(directory / "phase5_results.json", {"status": "pending_authorization", "live_model": "not_evaluated", "live_calls": 0,
                "cost_nano_usd": 0, "cost_kind": "no_live_calls", "prepared_cases": len(spec["cases"]), "planned_calls": len(entries),
                "gates": spec["gates"]})
    print("Authorization packet: " + str(directory / "packet_manifest.json"))
    return manifest
