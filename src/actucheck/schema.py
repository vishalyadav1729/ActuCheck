"""Canonical workbook schema and Phase 2 rule version."""

SCHEMA_VERSION = "1"
RULE_VERSION = "phase2-v1"
ROLE_ORDER = {"Policies": 0, "Claims": 1, "Controls": 2}

FIELDS = {
    "Policies": {
        "policy_id": "text", "term_id": "text", "coverage_start": "date",
        "coverage_end": "date", "period_start": "date", "period_end": "date",
        "currency": "currency", "earned_premium": "money", "earned_exposure": "exposure",
    },
    "Claims": {
        "claim_id": "text", "policy_id": "text", "loss_date": "date",
        "reported_date": "date", "period_start": "date", "period_end": "date",
        "valuation_date": "date", "currency": "currency", "paid_loss_to_date": "money",
        "case_reserve": "money", "claim_status": "claim_status",
    },
    "Controls": {
        "period_start": "date", "period_end": "date", "currency": "currency",
        "metric": "metric", "basis": "basis", "valuation_date": "date",
        "control_amount": "money", "expected_count": "count", "control_source_ref": "text",
    },
}
KEYS = {
    "Policies": ("policy_id", "term_id", "period_start", "period_end"),
    "Claims": ("claim_id", "valuation_date"),
    "Controls": ("period_start", "period_end", "currency", "metric"),
}
CONTROL_BASES = {
    "earned_premium": "period_total",
    "paid_loss_to_date": "cumulative_at_valuation",
    "case_reserve": "balance_at_valuation",
    "reported_incurred_loss": "cumulative_at_valuation",
    "policy_term_count": "reporting_population",
    "claim_count": "population_at_valuation",
}
ENUMS = {
    "currency": ("CAD",),
    "claim_status": ("open", "closed", "reopened"),
    "metric": tuple(CONTROL_BASES),
    "basis": tuple(dict.fromkeys(CONTROL_BASES.values())),
}
CONDITIONAL_FIELDS = {"valuation_date", "control_amount", "expected_count"}
POLICY_LINK_FIELDS = {
    "policy_id", "term_id", "coverage_start", "coverage_end", "period_start",
    "period_end", "currency",
}
CLAIM_LINK_FIELDS = {
    "claim_id", "policy_id", "loss_date", "reported_date", "period_start",
    "period_end", "valuation_date", "currency",
}

PHASE3_ARTIFACTS = (
    "Cleaned_Policies.xlsx", "Cleaned_Claims.xlsx", "Reconciliation_Report.xlsx",
    "Audit_Trail.xlsx", "run_receipt.json",
)
