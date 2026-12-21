"""Establish one coverage term per physical claim row."""

from collections import defaultdict

from .models import ClaimLink, add_finding
from .schema import CLAIM_LINK_FIELDS, POLICY_LINK_FIELDS


def usable(record, fields):
    return not record.duplicate and not record.invalid_fields.intersection(fields) and all(
        name in record.values for name in fields
    )


def link_claims(inputs, findings):
    policies = inputs["Policies"]
    grouped = defaultdict(list)
    unknown_policy_rows = []
    for term in policies.records:
        if "policy_id" in term.values:
            grouped[term.values["policy_id"]].append(term)
        else:
            unknown_policy_rows.append(term)
    links = []
    for claim in inputs["Claims"].records:
        claim_id = claim.values.get("claim_id", claim.raw["claim_id"])
        policy_id = claim.values.get("policy_id", claim.raw["policy_id"])
        if not usable(claim, CLAIM_LINK_FIELDS):
            links.append(ClaimLink(
                claim.source, claim_id, policy_id, "invalid",
                "Claim fields or the claim business key require resolution before coverage can be established.",
            ))
            continue
        terms = grouped[policy_id]
        invalid_terms = [term for term in terms if not usable(term, POLICY_LINK_FIELDS)]
        if not policies.available or unknown_policy_rows or invalid_terms:
            candidates = [term.source for term in terms + unknown_policy_rows]
            add_finding(
                findings, claim, "LNK002", "blocking", "policy_id",
                "Coverage cannot be established from the available policy rows. Resolve the policy input or candidate keys and dates.",
                candidates or [policies.source],
            )
            links.append(ClaimLink(
                claim.source, claim_id, policy_id, "invalid",
                "Policy input or candidate coverage evidence is incomplete or invalid.", candidates=candidates,
            ))
            continue
        loss_date = claim.values["loss_date"]
        covered = [
            term for term in terms
            if term.values["coverage_start"] <= loss_date < term.values["coverage_end"]
        ]
        if not covered:
            name = "loss_date" if terms else "policy_id"
            add_finding(
                findings, claim, "LNK001", "blocking", name,
                "No policy term covers this claim's loss date. Match the policy ID and include the start date while excluding the end date.",
                [term.source_for("coverage_end") for term in terms],
            )
            links.append(ClaimLink(
                claim.source, claim_id, policy_id, "missing",
                "No covered term was found.", candidates=[term.source for term in terms],
            ))
        elif len(covered) > 1:
            sources = [term.source for term in covered]
            add_finding(
                findings, claim, "LNK003", "blocking", "loss_date",
                "More than one policy term covers this loss. Review the candidate source rows before selecting a term.",
                sources,
            )
            links.append(ClaimLink(
                claim.source, claim_id, policy_id, "ambiguous",
                "Several terms cover the loss date.", candidates=sources,
            ))
        else:
            term = covered[0]
            links.append(ClaimLink(
                claim.source, claim_id, policy_id, "matched", "Exactly one valid term covers the loss date.",
                term.values["term_id"], term.source, [term.source],
            ))
    return links
