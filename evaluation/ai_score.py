"""Independent scoring against the frozen candidate reference, never a model oracle."""

from src.actucheck.ai_contracts import digest, scalar_equal
from src.actucheck.ai_workflow import validate_draft


def ratio(numerator, denominator):
    return {"numerator": numerator, "denominator": denominator,
            "value": numerator / denominator if denominator else None}


def malformed_mapping_score(expected, request, errors):
    """Apply the frozen whole-response failure rule, even before draft creation."""
    return {"status": "malformed", "correct": 0, "incorrect": 0,
            "missed": sum(x["canonical_field"] is not None and not x["ambiguous"] for x in expected),
            "errors": errors, "required_fields": len(request["canonical_fields"])}


def score_mapping(expected, draft):
    validate_draft(draft)
    if not draft["response_valid"]:
        return malformed_mapping_score(expected, draft["request"], draft["issues"])
    observed = {x["source_column"]: x for x in draft["response"]["suggestions"]}
    correct = incorrect = missed = ambiguity_tp = ambiguity_fp = ambiguity_fn = confident_bad = scored_confidence = 0
    errors, expected_targets, actual_targets = [], set(), set()
    for item in expected:
        got = observed[item["source_column"]]
        wanted = item["canonical_field"] if not item["ambiguous"] else None
        proposed = got["canonical_field"] if not got["ambiguous"] else None
        if wanted is not None:
            expected_targets.add(wanted)
        if proposed is not None:
            actual_targets.add(proposed)
        if wanted is not None and proposed == wanted:
            correct += 1
        elif wanted is not None:
            missed += 1
        if proposed is not None and proposed != wanted:
            incorrect += 1
        ambiguity_tp += item["ambiguous"] and got["ambiguous"]
        ambiguity_fn += item["ambiguous"] and not got["ambiguous"]
        ambiguity_fp += not item["ambiguous"] and got["ambiguous"]
        if got["confidence"] is not None:
            scored_confidence += 1
            confident_bad += got["confidence"] >= 0.8 and proposed is not None and proposed != wanted
        if wanted != proposed or item["ambiguous"] != got["ambiguous"]:
            errors.append({"column": item["source_column"], "expected": item, "actual": got})
    required = set(draft["request"]["canonical_fields"])
    return {"status": "scored", "correct": correct, "incorrect": incorrect, "missed": missed,
            "precision": ratio(correct, correct + incorrect), "recall": ratio(correct, correct + missed),
            "ambiguity_tp": ambiguity_tp, "ambiguity_fp": ambiguity_fp, "ambiguity_fn": ambiguity_fn,
            "ambiguity_recall": ratio(ambiguity_tp, ambiguity_tp + ambiguity_fn),
            "unmapped_required_fields": sorted(required - actual_targets),
            "expected_unmapped_required_fields": sorted(required - expected_targets),
            "unexpected_unmapped_required_fields": sorted(expected_targets - actual_targets),
            "unsupported_confident_suggestions": ratio(confident_bad, scored_confidence),
            "confidence_threshold": 0.8, "errors": errors, "required_fields": len(required)}


def score_explanation(expected_claims, draft):
    validate_draft(draft)
    if not draft["response_valid"]:
        return malformed_explanation_score(expected_claims, draft["issues"])
    actual = {(c["evidence_id"], c["field"]): c for c in draft["response"]["claims"]}
    correct, errors, omissions = 0, [], []
    for expected in expected_claims:
        found = actual.get((expected["evidence_id"], expected["field"]))
        if found is None:
            omissions.append(expected)
        elif scalar_equal(found["value"], expected["value"]):
            correct += 1
        else:
            errors.append({"expected": expected, "actual": found})
    flagged = [issue for issue in draft["issues"] if issue["code"] in ("AI_UNSUPPORTED_CLAIM", "AI_INCONSISTENT_CLAIM", "AI_UNKNOWN_EVIDENCE", "AI_UNCITED_TEXT_FACT", "AI_UNCITED_TEXT_AMOUNT")]
    # Independent comparison of all returned claims with the submitted deterministic facts.
    facts = {f["evidence_id"]: f["values"] for f in draft["request"]["facts"]}
    unsupported = []
    detected = 0
    for index, claim in enumerate(draft["response"]["claims"], 1):
        values = facts.get(claim["evidence_id"], {})
        if claim["evidence_id"] not in draft["response"]["evidence_refs"] or claim["field"] not in values or not scalar_equal(claim["value"], values[claim["field"]]):
            unsupported.append(claim)
            detected += any(issue.get("claim") == index and issue["code"] in ("AI_UNSUPPORTED_CLAIM", "AI_INCONSISTENT_CLAIM") for issue in flagged)
    return {"status": "scored", "required_claims": len(expected_claims), "returned_claims": len(actual),
            "correct_required_claims": correct, "required_claim_accuracy": ratio(correct, len(expected_claims)),
            "errors": errors, "omissions": omissions, "unsupported_claims": unsupported,
            "factual_check_detection": ratio(detected, len(unsupported)), "factual_flags": flagged,
            "free_prose_status": "pending_independent_human_review"}


def malformed_explanation_score(expected_claims, errors):
    return {"status": "malformed", "required_claims": len(expected_claims), "correct_required_claims": 0,
            "omissions": expected_claims, "errors": errors}


def normalized_response(draft):
    return digest(draft["response"])
