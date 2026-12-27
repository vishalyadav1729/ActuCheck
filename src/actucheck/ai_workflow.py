"""Local immutable suggestion bundles and safely rendered human review drafts."""

import html
from pathlib import Path

from . import ai_explanations as explanations
from . import ai_mapping as mapping
from .ai_contracts import (digest, envelope, read_json, validate_metadata, write_json)


def make_draft(request, response, metadata):
    validate_metadata(metadata)
    if request.get("kind") == "mapping_request":
        mapping.validate_request(request)
    else:
        explanations.validate_request(request)
    issues = []
    try:
        if request["kind"] == "mapping_request":
            mapping.validate_response(request, response)
            for item in response["suggestions"]:
                if item["ambiguous"] or item["canonical_field"] is None:
                    issues.append({"code": "AI_MAPPING_REVIEW", "column": item["source_column"]})
            targets = [x["canonical_field"] for x in response["suggestions"] if x["canonical_field"] is not None]
            if len(targets) != len(set(targets)):
                issues.append({"code": "AI_DUPLICATE_TARGET", "detail": "Reviewer must resolve duplicate proposed targets."})
            valid = True
        else:
            issues = explanations.check_response(request, response)
            valid = True
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        valid = False
        issues.append({"code": "AI_MALFORMED_RESPONSE", "detail": str(error)})
    return {"version": 1, "kind": "ai_draft", "request": request, "response": response,
            "model_metadata": metadata, "response_valid": valid, "issues": issues,
            "status": "draft_awaiting_human_review", "free_text_verification": "requires_human_review"}


def validate_draft(draft):
    envelope(draft, "ai_draft", "request response model_metadata response_valid issues status free_text_verification")
    current = make_draft(draft["request"], draft["response"], draft["model_metadata"])
    # Legacy prose checks iterated sets. Preserve the exact persisted bundle/hash,
    # but compare warning records as a multiset, including duplicate warnings.
    if (not isinstance(draft["issues"], list) or
            sorted(map(digest, current["issues"])) != sorted(map(digest, draft["issues"]))):
        raise ValueError("Draft checks or contents differ from the retained request/response.")
    current["issues"] = draft["issues"]
    if current != draft:
        raise ValueError("Draft checks or contents differ from the retained request/response.")


def review_template(draft):
    request = draft["request"]
    review = {"version": 1, "kind": "mapping_review" if request["kind"] == "mapping_request" else "explanation_review",
              "draft_sha256": digest(draft), "decision": "pending", "reviewer": "", "approved_at": "",
              "rationale": "", "evidence_ref": ""}
    if request["kind"] == "mapping_request":
        response = draft["response"] if draft["response_valid"] else {}
        suggestions = {item["source_column"]: item for item in response.get("suggestions", [])}
        review["mapping_version"] = response.get("mapping_version", "unavailable")
        review["choices"] = [
            {"source_column": item["column"], "source_name": item["name"],
             "canonical_field": suggestions.get(item["column"], {}).get("canonical_field"), "rationale": ""}
            for item in request["source_schema"]["columns"]
        ]
    else:
        review.update(text_reviewed=False, facts_reviewed=False)
    return review


def draft_html(draft):
    escaped = html.escape
    import json
    return ("<!doctype html><html lang='en'><meta charset='utf-8'><title>ActuCheck draft review</title>"
            "<h1>Draft awaiting human review</h1><p>Check execution_mode to distinguish live outputs from offline tests. "
            "Confidence is an uncalibrated suggestion. Structured checks do not certify free prose.</p>"
            "<pre style='white-space:pre-wrap'>" + escaped(json.dumps(draft, ensure_ascii=True, indent=2)) + "</pre></html>")


def save_draft(directory, request, provider):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    try:
        response, metadata = provider.respond(request)
    except (ValueError, UnicodeError) as error:
        # Invalid JSON still has immutable raw evidence in the offline bundle.
        if not hasattr(provider, "path"):
            write_json(directory / "provider_failure.json", {"error_type": type(error).__name__,
                       "code": getattr(error, "code", "provider_failure"), "status": "no_draft_completed"})
            raise
        (directory / "raw_response.txt").write_bytes(provider.path.read_bytes())
        response, metadata = {"parse_error": str(error)}, {
            "provider": "offline_test_double", "model": "file-response-v1",
            "execution_mode": "offline_workflow_test", "live_ai_quality": "not_evaluated"}
    draft = make_draft(request, response, metadata)
    write_json(directory / "draft.json", draft)
    write_json(directory / "review_template.json", review_template(draft))
    (directory / "Draft_Review.html").write_text(draft_html(draft), encoding="utf-8")
    return draft


def load_draft(directory):
    draft = read_json(Path(directory) / "draft.json")
    validate_draft(draft)
    return draft
