"""Derived workbooks, reconciliation and approval evidence."""

import json
from dataclasses import asdict

from openpyxl import Workbook

from .reporting import append_sheet, json_safe
from .schema import FIELDS


def encoded(value):
    return json.dumps(json_safe(value), sort_keys=True, ensure_ascii=False)


def cents_text(value):
    if value is None:
        return None
    units, cents = divmod(abs(value), 100)
    return f"{'-' if value < 0 else ''}{units}.{cents:02d}"


def phase3_evidence(context):
    result = {key: value for key, value in context.items()
              if key not in ("original_inputs", "original_findings", "original_links")}
    result["original_inputs"] = [asdict(sheet) for sheet in context["original_inputs"].values()]
    result["original_findings"] = [asdict(item) for item in context["original_findings"]]
    result["original_links"] = [asdict(link) for link in context["original_links"]]
    return result


def new_workbook():
    workbook = Workbook()
    workbook.remove(workbook.active)
    return workbook


def write_phase3_artifacts(directory, scope, inputs, context):
    settings = {
        "phase3_rule_version": context["version"],
        "dataset_version": context["dataset_version"], "dataset_status": context["dataset_status"],
        "portfolio": scope.portfolio, "period_start": scope.period_start.isoformat(),
        "period_end": scope.period_end.isoformat(), "valuation_date": scope.valuation_date.isoformat(),
        "currency": "CAD", "processing_status": "completed",
        "handling_policy_status": context["handling_policy_status"],
    }
    for role in ("Policies", "Claims"):
        workbook = new_workbook()
        rows = []
        for record in inputs[role].records:
            values = []
            for name, kind in FIELDS[role].items():
                if name not in record.values:
                    value = json_safe(record.raw[name])
                elif kind == "money":
                    value = cents_text(record.values[name])
                else:
                    value = json_safe(record.values[name])
                values.append(value)
            rows.append((
                *values, record.source.workbook, record.source.sha256, record.source.worksheet,
                record.source.row, context["dataset_version"], context["dataset_status"],
            ))
        append_sheet(workbook, role, (
            *FIELDS[role], "_source_workbook", "_input_sha256", "_source_sheet",
            "_source_row", "_dataset_version", "_dataset_status",
        ), rows)
        append_sheet(workbook, "Dataset", ("setting", "value"), list(settings.items()))
        workbook.save(directory / f"Cleaned_{role}.xlsx")

    workbook = new_workbook()
    append_sheet(workbook, "Financial", (
        "metric", "basis", "currency", "control_cents", "verified_cents", "variance_cents",
        "status", "diagnostic_subtotal_cents", "control_CAD", "verified_CAD", "variance_CAD",
        "review_state", "diagnostic_complete_rows", "active_physical_rows",
        "source_refs", "control_refs", "blockers",
    ), [
        (
            row["metric"], row["basis"], row["currency"], row["control_cents"],
            row["verified_cents"], row["variance_cents"], row["status"],
            row["diagnostic_subtotal_cents"], cents_text(row["control_cents"]),
            cents_text(row["verified_cents"]), cents_text(row["variance_cents"]), row["review_state"],
            row["diagnostic_complete_rows"], row["active_physical_rows"],
            encoded(row["source_refs"]), encoded(row["control_refs"]), encoded(row["blockers"]),
        ) for row in context["financial"]
    ])
    append_sheet(workbook, "Population", (
        "metric", "basis", "input_physical_rows", "active_physical_rows",
        "observed_distinct_count", "control_count", "verified_count", "variance",
        "status", "raw_count_variance", "identifier_status", "missing_ids", "unexpected_ids",
        "source_refs", "control_refs", "blockers",
    ), [
        (
            row["metric"], row["basis"], row["input_physical_rows"], row["active_physical_rows"],
            row["observed_distinct_count"], row["control_count"], row["verified_count"],
            row["variance"], row["status"], row["raw_count_variance"], row["identifier_status"],
            encoded(row["missing_ids"]), encoded(row["unexpected_ids"]), encoded(row["source_refs"]),
            encoded(row["control_refs"]), encoded(row["blockers"]),
        ) for row in context["populations"]
    ])
    append_sheet(workbook, "Limitations", ("limitation",), [(item,) for item in context["limitations"]])
    append_sheet(workbook, "Run", ("setting", "value"), list(settings.items()))
    workbook.save(directory / "Reconciliation_Report.xlsx")

    workbook = new_workbook()
    append_sheet(workbook, "Actions", (
        "action_id", "action", "workbook_role", "worksheet", "source_row",
        "input_sha256", "reviewer", "approved_at", "rationale", "evidence_ref",
        "retained", "before", "after", "approval",
    ), [
        (
            item["approval"]["action_id"], item["action"], item["source"]["role"],
            item["source"]["worksheet"], item["source"]["row"], item["source"]["sha256"],
            item["approval"]["reviewer"], item["approval"]["approved_at"],
            item["approval"]["rationale"], item["approval"]["evidence_ref"],
            item["retained"], encoded(item["before"]), encoded(item["after"]), encoded(item["approval"]),
        ) for item in context["audit"]
    ])
    active = {
        (role, record.source.row): record
        for role, sheet in inputs.items() for record in sheet.records
    }
    append_sheet(workbook, "Original_Rows", (
        "workbook_role", "workbook", "input_sha256", "worksheet", "source_row",
        "retained", "before", "after",
    ), [
        (
            role, row.source.workbook, row.source.sha256, row.source.worksheet, row.source.row,
            (role, row.source.row) in active, encoded(row.raw),
            encoded(active[role, row.source.row].raw) if (role, row.source.row) in active else None,
        ) for role, sheet in context["original_inputs"].items() for row in sheet.records
    ])
    append_sheet(workbook, "Original_Findings", (
        "rule_id", "severity", "source", "source_value", "explanation",
    ), [
        (item.rule_id, item.severity, encoded(asdict(item.source)),
         str(item.source_value) if item.source_value is not None else None, item.explanation)
        for item in context["original_findings"]
    ])
    mappings = [sheet for sheet in context["original_inputs"].values() if sheet.mapping_audit is not None]
    if mappings:
        append_sheet(workbook, "Mappings", ("workbook_role", "worksheet", "input_sha256", "mapping_audit"), [
            (sheet.source.role, sheet.source.worksheet, sheet.source.sha256, encoded(sheet.mapping_audit)) for sheet in mappings
        ])
    append_sheet(workbook, "Original_Inputs", (
        "workbook_role", "workbook", "worksheet", "input_sha256", "schema_available", "physical_rows",
    ), [
        (role, sheet.source.workbook, sheet.source.worksheet, sheet.source.sha256,
         sheet.available, len(sheet.records)) for role, sheet in context["original_inputs"].items()
    ])
    append_sheet(workbook, "Review_Inputs", ("kind", "path", "sha256", "status", "document", "error"), [
        (
            name, item["path"], item["sha256"], item.get("status", "supplied"),
            encoded(item["document"]), item.get("error"),
        ) for name in ("corrections", "inventory", "release_approval")
        if (item := context[name]) is not None
    ])
    append_sheet(workbook, "Run", ("setting", "value"), list(settings.items()))
    workbook.save(directory / "Audit_Trail.xlsx")
