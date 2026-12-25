"""Independent population and exact-cent comparisons over submitted records."""

import json
from dataclasses import asdict, replace
from hashlib import sha256

from .approvals import (
    apply_corrections, check_review, check_scope, nonblank, read_submission, reject_submission,
)
from .linkage import link_claims, usable
from .models import Finding
from .reporting import json_safe
from .schema import CLAIM_LINK_FIELDS, CONTROL_BASES, POLICY_LINK_FIELDS
from .validation import validate_inputs


PHASE3_VERSION = "phase3-v1"
FINANCIAL_FIELDS = {
    "earned_premium": ("Policies", ("earned_premium",)),
    "paid_loss_to_date": ("Claims", ("paid_loss_to_date",)),
    "case_reserve": ("Claims", ("case_reserve",)),
    "reported_incurred_loss": ("Claims", ("paid_loss_to_date", "case_reserve")),
}
# Proposed conservative holds, recorded separately from owner-approved eligibility.
REVIEW_HOLDS = {
    "earned_premium": {"REV004"},
    "paid_loss_to_date": {"REV002"},
    "case_reserve": {"REV003"},
    "reported_incurred_loss": {"REV002", "REV003"},
}


def blocker(finding):
    return {
        "rule_id": finding.rule_id, "severity": finding.severity,
        "source": asdict(finding.source), "explanation": finding.explanation,
    }


def same_row(source, record):
    return (
        source.role, source.sha256, source.worksheet, source.row
    ) == (
        record.source.role, record.source.sha256, record.source.worksheet, record.source.row
    )


def load_inventory(path, scope, findings):
    document, metadata = read_submission(path, "INV001", findings)
    if document is None:
        return None, metadata
    try:
        check_scope(document, scope)
        allowed = {"version", "portfolio", "period_start", "period_end", "valuation_date",
                   "currency", "source_ref", "policy_terms", "claim_ids"}
        if set(document) - allowed or not nonblank(document.get("source_ref")):
            raise ValueError("Inventory requires source_ref and only documented properties.")
        if "policy_terms" not in document and "claim_ids" not in document:
            raise ValueError("Supply policy_terms, claim_ids or both.")
        for name in ("policy_terms", "claim_ids"):
            if name not in document:
                continue
            entries = document[name]
            if not isinstance(entries, list):
                raise ValueError(f"Inventory '{name}' must be a list.")
            if name == "policy_terms":
                if any(not isinstance(item, list) or len(item) != 2 or not all(nonblank(value) for value in item) for item in entries):
                    raise ValueError("policy_terms requires pairs of nonblank text identifiers.")
                keys = [tuple(item) for item in entries]
            else:
                if not all(nonblank(item) for item in entries):
                    raise ValueError("claim_ids requires nonblank text identifiers.")
                keys = entries
            if len(set(keys)) != len(keys):
                raise ValueError("The independent inventory contains repeated identifiers.")
    except (ValueError, TypeError) as error:
        reject_submission(metadata, "INV001", str(error), findings)
        return None, metadata
    return document, metadata


def control_record(metric, inputs, findings):
    controls = inputs["Controls"]
    records = [row for row in controls.records if row.values.get("metric") == metric]
    if controls.available and len(records) == 1 and not records[0].duplicate and not records[0].invalid_fields:
        return records[0], []
    reasons = [
        blocker(item) for item in findings
        if item.severity == "blocking" and item.source.role == "Controls"
        and (not controls.available or any(same_row(item.source, row) for row in records))
    ]
    if not reasons:
        reasons = [{
            "rule_id": "CTL003", "severity": "blocking",
            "source": asdict(replace(controls.source, field="metric")),
            "explanation": f"A unique valid independent control is unavailable for {metric}.",
        }]
    return None, reasons


def compare_population(role, original, inputs, links, inventory, inventory_metadata, findings, global_issues):
    sheet = inputs[role]
    metric = "policy_term_count" if role == "Policies" else "claim_count"
    key_fields = ("policy_id", "term_id") if role == "Policies" else ("claim_id",)
    common = POLICY_LINK_FIELDS if role == "Policies" else CLAIM_LINK_FIELDS | {"claim_status"}
    keys = {
        tuple(record.values[name] for name in key_fields)
        for record in sheet.records if all(name in record.values for name in key_fields)
    }
    distinct = len(keys)
    reasons = [blocker(item) for item in global_issues]
    if not sheet.available:
        reasons.extend(blocker(item) for item in findings if item.source.role == role and item.severity == "blocking")
    for record in sheet.records:
        if not usable(record, common):
            reasons.extend(
                blocker(item) for item in findings
                if item.severity == "blocking" and same_row(item.source, record)
                and (item.source.field in common or record.duplicate)
            )
    if role == "Claims":
        bad_rows = {link.claim_source.row for link in links if link.status != "matched"}
        reasons.extend(
            blocker(item) for item in findings
            if item.rule_id.startswith("LNK") and item.source.row in bad_rows
        )
    control, control_issues = control_record(metric, inputs, findings)
    reasons.extend(control_issues)
    expected_count = control.values["expected_count"] if control else None
    missing, unexpected = [], []
    identity_status = "not_supplied"
    inventory_field = "policy_terms" if role == "Policies" else "claim_ids"
    if inventory is not None and inventory_field in inventory:
        expected = {
            tuple(item) if role == "Policies" else (item,)
            for item in inventory[inventory_field]
        }
        if expected_count is not None and len(expected) != expected_count:
            item = Finding(
                "POP006", "blocking", control.source_for("expected_count"),
                "The independent identifier inventory and count control disagree. Resolve the control scope.",
                control.raw["expected_count"],
            )
            findings.append(item)
            reasons.append(blocker(item))
        missing, unexpected = sorted(expected - keys), sorted(keys - expected)
        identity_status = "variance" if missing or unexpected else "matched"
        for label, identifiers in (("POP004", missing), ("POP005", unexpected)):
            for identifier in identifiers:
                source = replace(
                    sheet.source, workbook=inventory_metadata["path"],
                    sha256=inventory_metadata["sha256"], worksheet="", field=inventory_field,
                )
                related = [
                    row.source for row in sheet.records
                    if tuple(row.values.get(name) for name in key_fields) == identifier
                ]
                item = Finding(
                    label, "blocking", source,
                    f"{'Missing expected' if label == 'POP004' else 'Unexpected'} {role.lower()} identifier {identifier}.",
                    list(identifier), related,
                )
                findings.append(item)
                reasons.append(blocker(item))
    raw_difference = distinct - expected_count if expected_count is not None else None
    # A known count difference remains a variance even when the ID inventory also identifies omissions.
    eligibility_reasons = [item for item in reasons if item["rule_id"] not in ("POP004", "POP005")]
    if eligibility_reasons or expected_count is None:
        status = "indeterminate"
    elif raw_difference:
        status = "variance"
    elif missing or unexpected:
        status = "indeterminate"
    else:
        status = "matched"
    verified = distinct if status != "indeterminate" else None
    variance = raw_difference if status != "indeterminate" else None
    if status != "matched":
        item = Finding(
            "POP001" if status == "variance" else "POP002", "blocking",
            control.source_for("expected_count") if control else replace(sheet.source, field=metric),
            f"The {metric} result is {status}. Observed distinct count {distinct}; independent control {expected_count}.",
            control.raw["expected_count"] if control else None,
            [row.source for row in sheet.records],
        )
        findings.append(item)
        reasons.append(blocker(item))
    return {
        "metric": metric, "basis": CONTROL_BASES[metric], "status": status,
        "input_physical_rows": len(original[role].records),
        "active_physical_rows": len(sheet.records), "observed_distinct_count": distinct,
        "control_count": expected_count, "verified_count": verified, "variance": variance,
        "raw_count_variance": raw_difference, "identifier_status": identity_status,
        "missing_ids": [list(item) if role == "Policies" else item[0] for item in missing],
        "unexpected_ids": [list(item) if role == "Policies" else item[0] for item in unexpected],
        "source_refs": [asdict(row.source) for row in sheet.records],
        "control_refs": [asdict(control.source_for("expected_count"))] if control else [],
        "blockers": reasons,
    }


def compare_financial(metric, inputs, population, findings):
    role, fields = FINANCIAL_FIELDS[metric]
    records = inputs[role].records
    control, reasons = control_record(metric, inputs, findings)
    if population["status"] != "matched":
        reasons = reasons + population["blockers"]
    for record in records:
        reasons.extend(
            blocker(item) for item in findings
            if same_row(item.source, record) and item.severity == "blocking" and item.source.field in fields
        )
    holds = [
        item for item in findings
        if item.rule_id in REVIEW_HOLDS[metric] and item.source.role == role
    ]
    reasons.extend({**blocker(item), "state": "unresolved_review"} for item in holds)
    complete = [
        record for record in records
        if record.values.get("currency") == "CAD" and all(name in record.values for name in fields)
    ]
    subtotal = sum(sum(record.values[name] for name in fields) for record in complete)
    expected = control.values["control_amount"] if control else None
    amount = subtotal if not reasons and expected is not None else None
    variance = amount - expected if amount is not None else None
    status = "indeterminate" if amount is None else "variance" if variance else "matched"
    if status != "matched":
        item = Finding(
            "REC001" if status == "variance" else "REC002", "blocking",
            control.source_for("control_amount") if control else replace(inputs[role].source, field=metric),
            f"The {metric} reconciliation is {status}. Diagnostic subtotal is {subtotal} CAD cents; resolve the listed evidence.",
            control.raw["control_amount"] if control else None,
            [record.source_for(name) for record in records for name in fields],
        )
        findings.append(item)
        reasons.append(blocker(item))
    return {
        "metric": metric, "basis": CONTROL_BASES[metric], "currency": "CAD",
        "control_cents": expected, "verified_cents": amount, "variance_cents": variance,
        "status": status, "diagnostic_subtotal_cents": subtotal,
        "diagnostic_complete_rows": len(complete), "active_physical_rows": len(records),
        "review_state": "unresolved_review" if holds else "none",
        "source_refs": [asdict(record.source_for(name)) for record in records for name in fields],
        "control_refs": [asdict(control.source_for("control_amount"))] if control else [],
        "blockers": reasons,
    }


def dataset_version(scope, inputs, inventory, correction_metadata):
    payload = {
        "version": PHASE3_VERSION, "scope": asdict(scope),
        "inputs": [
            {
                "role": role, "sha256": sheet.source.sha256, "worksheet": sheet.source.worksheet,
                "available": sheet.available,
                **({"schema_mapping": {key: value for key, value in sheet.mapping_audit.items() if key != "path"}}
                   if sheet.mapping_audit is not None else {}),
                "records": [
                    {"row": row.source.row, "raw": row.raw, "cell_types": row.cell_types}
                    for row in sheet.records
                ],
            } for role, sheet in inputs.items()
        ],
        "inventory": inventory,
        "corrections": correction_metadata["document"] if correction_metadata else None,
    }
    encoded = json.dumps(json_safe(payload), sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return "sha256:" + sha256(encoded).hexdigest()


def review_identity(item):
    return {
        "rule_id": item.rule_id, "workbook_role": item.source.role,
        "worksheet": item.source.worksheet, "row": item.source.row, "field": item.source.field,
    }


def release_status(path, version, results, findings):
    document, metadata = read_submission(path, "APR001", findings)
    if document is None:
        return "provisional", metadata
    try:
        allowed = {"version", "decision", "dataset_version", "reviewer", "approved_at",
                   "rationale", "evidence_ref", "acknowledged_reviews"}
        if set(document) - allowed:
            raise ValueError("Unknown property in release approval.")
        check_review(document)
        if document.get("decision") != "approve" or document.get("dataset_version") != version:
            raise ValueError("Release approval must explicitly approve the exact dataset_version.")
        if any(item["status"] != "matched" for item in results) or any(item.severity == "blocking" for item in findings):
            raise ValueError("Release approval is held because applicable checks have unresolved blockers or variances.")
        expected = [review_identity(item) for item in findings if item.severity == "review"]
        acknowledged = document.get("acknowledged_reviews", [])
        if not isinstance(acknowledged, list) or any(item not in acknowledged for item in expected):
            raise ValueError("Release approval must acknowledge every review finding for this dataset version.")
    except (ValueError, TypeError) as error:
        reject_submission(metadata, "APR001", str(error), findings)
        metadata["status"] = "rejected"
        return "provisional", metadata
    metadata["status"] = "approved"
    return "approved", metadata


def process_phase3(scope, original, original_findings, original_links, intake_findings, args):
    issues = []
    derived, audit, corrections = apply_corrections(args.corrections, original, issues)
    findings = list(intake_findings)
    validate_inputs(derived, scope, findings)
    links = link_claims(derived, findings)
    inventory, inventory_metadata = load_inventory(args.expected_inventory, scope, issues)
    findings.extend(issues)
    populations = [
        compare_population(role, original, derived, links, inventory, inventory_metadata, findings, issues)
        for role in ("Policies", "Claims")
    ]
    financial = [
        compare_financial(metric, derived, populations[0 if role == "Policies" else 1], findings)
        for metric, (role, _) in FINANCIAL_FIELDS.items()
    ]
    version = dataset_version(scope, derived, inventory, corrections)
    status, approval = release_status(args.release_approval, version, populations + financial, findings)
    context = {
        "version": PHASE3_VERSION, "dataset_version": version, "dataset_status": status,
        "populations": populations, "financial": financial,
        "original_inputs": original, "original_findings": original_findings,
        "original_links": original_links, "audit": audit, "corrections": corrections,
        "inventory": inventory_metadata, "release_approval": approval,
        "handling_policy_status": "proposed_pending_owner_decision",
        "limitations": [
            "Aggregate totals and counts can match despite offsetting record-level errors.",
            "Expected identifier inventories compare membership, not independent record-level financial amounts.",
            "Independent expected identifiers were supplied." if inventory else
            "No independent expected identifier inventory was supplied; membership substitutions can remain undetected.",
            "Local approval records capture reviewer assertions and evidence references; reviewer authentication is an external human process.",
        ],
    }
    return derived, findings, links, context
