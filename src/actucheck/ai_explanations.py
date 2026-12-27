"""Evidence-bound draft explanations; factual checks never certify free prose."""

from hashlib import sha256
from pathlib import Path
import re

from .ai_contracts import (digest, envelope, fields, parse_json, review_metadata, scalar_equal,
                           seal_request, text, validate_request_id)


def source_ref(source):
    return {key: source[key] for key in ("role", "sha256", "worksheet", "row", "field", "column")}


def explanation_request(directory):
    directory = Path(directory)
    receipt_bytes = (directory / "run_receipt.json").read_bytes()
    receipt = parse_json(receipt_bytes)
    if receipt.get("processing_status") != "completed":
        raise ValueError("Explanations require a completed deterministic reconciliation run.")
    expected = {"Exception_Report.xlsx", "evidence.json", "Cleaned_Policies.xlsx", "Cleaned_Claims.xlsx",
                "Reconciliation_Report.xlsx", "Audit_Trail.xlsx"}
    if set(receipt.get("artifacts", {})) != expected:
        raise ValueError("The deterministic artifact set is incomplete.")
    for name, expected_hash in receipt["artifacts"].items():
        contents = (directory / name).read_bytes()
        if sha256(contents).hexdigest() != expected_hash:
            raise ValueError("Deterministic artifact hash mismatch; regenerate the run.")
        if name == "evidence.json":
            evidence_bytes = contents
    evidence = parse_json(evidence_bytes)
    if evidence["phase3"]["dataset_version"] != receipt["dataset_version"]:
        raise ValueError("Dataset version differs between evidence and receipt.")
    run_fields = ("portfolio", "period_start", "period_end", "valuation_date", "currency",
                  "dataset_version", "dataset_status", "validation_status")
    facts = [{"evidence_id": "run", "kind": "run", "values": {k: evidence["run"][k] for k in run_fields}, "sources": []}]
    for index, finding in enumerate(evidence["findings"], start=1):
        facts.append({"evidence_id": f"finding:{index:04d}", "kind": "finding",
                      "values": {"rule_id": finding["rule_id"], "severity": finding["severity"],
                                 "explanation": finding["explanation"]},
                      "sources": [source_ref(finding["source"]), *map(source_ref, finding["related_sources"])]})
    for kind in ("financial", "populations"):
        for item in evidence["phase3"][kind]:
            values = {key: value for key, value in item.items() if key not in ("source_refs", "control_refs", "blockers")
                      and (value is None or type(value) in (str, int, bool))}
            facts.append({"evidence_id": kind + ":" + item["metric"], "kind": kind, "values": values,
                          "sources": [*map(source_ref, item["source_refs"]), *map(source_ref, item["control_refs"])]})
    payload = {"version": 1, "kind": "explanation_request", "dataset_version": receipt["dataset_version"],
               "artifact_sha256": {**receipt["artifacts"], "run_receipt.json": sha256(receipt_bytes).hexdigest()},
               "facts": facts, "evidence_sha256": digest(facts)}
    return seal_request(payload)


def validate_request(request):
    envelope(request, "explanation_request", "request_id dataset_version artifact_sha256 facts evidence_sha256")
    text(request["dataset_version"])
    if not isinstance(request["artifact_sha256"], dict) or not isinstance(request["facts"], list) or not request["facts"]:
        raise ValueError("Explanation requests require hashed deterministic artifacts and facts.")
    for key, value in request["artifact_sha256"].items():
        text(key)
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
            raise ValueError("Invalid deterministic artifact hash.")
    seen = set()
    for fact in request["facts"]:
        fields(fact, "evidence_id kind values sources")
        text(fact["evidence_id"])
        if fact["evidence_id"] in seen or fact["kind"] not in ("run", "finding", "financial", "populations"):
            raise ValueError("Evidence IDs must be unique with a supported kind.")
        seen.add(fact["evidence_id"])
        if not isinstance(fact["values"], dict) or not isinstance(fact["sources"], list):
            raise ValueError("Facts require scalar values and source references.")
        for key, value in fact["values"].items():
            text(key)
            if value is not None and type(value) not in (int, str, bool):
                raise ValueError("Fact values must be exact scalar values; money is integer cents.")
        for source in fact["sources"]:
            fields(source, "role sha256 worksheet row field column")
            if source["role"] not in ("Policies", "Claims", "Controls"):
                raise ValueError("Unknown evidence workbook role.")
            if any(type(source[k]) is not int or source[k] < 0 for k in ("row", "column")):
                raise ValueError("Invalid evidence row/column.")
    if request["evidence_sha256"] != digest(request["facts"]):
        raise ValueError("Stale deterministic evidence binding.")
    validate_request_id(request)


def check_response(request, response):
    validate_request(request)
    envelope(response, "explanation_response", "request_id evidence_sha256 draft_text evidence_refs claims")
    if any(response[key] != request[key] for key in ("request_id", "evidence_sha256")):
        raise ValueError("Stale explanation response binding.")
    text(response["draft_text"])
    if not isinstance(response["evidence_refs"], list) or not response["evidence_refs"] or not isinstance(response["claims"], list) or not response["claims"]:
        raise ValueError("Explanations require explicit evidence references and factual claims.")
    facts = {fact["evidence_id"]: fact for fact in request["facts"]}
    refs = response["evidence_refs"]
    if len(refs) != len(set(refs)):
        raise ValueError("Evidence references must be unique.")
    issues = []
    if any(ref not in facts for ref in refs):
        issues.append({"code": "AI_UNKNOWN_EVIDENCE", "detail": "The response cites an unavailable fact."})
    seen, supported_values = set(), []
    for index, claim in enumerate(response["claims"], start=1):
        fields(claim, "evidence_id field value")
        text(claim["evidence_id"])
        text(claim["field"])
        if claim["value"] is not None and type(claim["value"]) not in (str, int, bool):
            raise ValueError("Claims must contain exact scalar values.")
        identity = (claim["evidence_id"], claim["field"])
        if identity in seen:
            raise ValueError("Duplicate factual claim.")
        seen.add(identity)
        fact = facts.get(claim["evidence_id"])
        values = fact["values"] if fact else {}
        if claim["evidence_id"] not in refs or claim["field"] not in values:
            issues.append({"code": "AI_UNSUPPORTED_CLAIM", "claim": index, "detail": "No cited deterministic field supports this claim."})
        elif not scalar_equal(claim["value"], values[claim["field"]]):
            issues.append({"code": "AI_INCONSISTENT_CLAIM", "claim": index, "expected": values[claim["field"]], "actual": claim["value"]})
        else:
            supported_values.append((claim["field"], claim["value"]))
    # These conservative checks flag recognizable uncited facts. They are not a prose verifier.
    prose = response["draft_text"]
    cited_words = {value for _, value in supported_values if isinstance(value, str)}
    for token in sorted(set(re.findall(r"\b(?:CAD|USD|EUR|GBP|blocking|review|informational|matched|variance|indeterminate)\b", prose))):
        if token not in cited_words:
            issues.append({"code": "AI_UNCITED_TEXT_FACT", "detail": token})
    for token in sorted(set(re.findall(r"\b[A-Z]{3}[0-9]{3}\b", prose))):
        if token not in cited_words:
            issues.append({"code": "AI_UNCITED_TEXT_FACT", "detail": token})
    cited_money = {value for field, value in supported_values if field.endswith("_cents") and type(value) is int}
    for match in re.finditer(r"\b(?:CAD|USD|EUR|GBP)\s+([+-]?[0-9]+(?:\.[0-9]{1,2})?)\b", prose):
        from decimal import Decimal
        cents = int(Decimal(match[1]) * 100)
        if cents not in cited_money:
            issues.append({"code": "AI_UNCITED_TEXT_AMOUNT", "detail": match[0]})
    return issues


def approve_explanation(draft, review, current_request):
    envelope(review, "explanation_review", "draft_sha256 decision text_reviewed facts_reviewed reviewer approved_at rationale evidence_ref")
    review_metadata(review)
    if review["draft_sha256"] != digest(draft) or current_request != draft["request"]:
        raise ValueError("Stale explanation approval: draft or deterministic artifacts changed.")
    if review["decision"] == "approve":
        if review["text_reviewed"] is not True or review["facts_reviewed"] is not True:
            raise ValueError("Explicit factual and full-text human review is required.")
        if check_response(current_request, draft["response"]):
            raise ValueError("Unsupported or inconsistent claims cannot be approved. Submit a corrected draft.")
    return {"version": 1, "kind": "explanation_decision", "draft": draft, "review": review,
            "status": "human_approved_draft" if review["decision"] == "approve" else "rejected",
            "dataset_release_approval": False}
