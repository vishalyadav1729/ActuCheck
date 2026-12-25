"""Publish stable exception and linkage evidence with inert spreadsheet text."""

import json
import math
import os
from dataclasses import asdict
from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

from .schema import FIELDS, ROLE_ORDER, RULE_VERSION, SCHEMA_VERSION


def json_safe(value):
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if isinstance(value, set):
        return sorted(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal) or isinstance(value, float) and not math.isfinite(value):
        return str(value)
    return value


def source_json(sources):
    return json.dumps([asdict(source) for source in sources], ensure_ascii=False, sort_keys=True)


def append_sheet(workbook, name, headers, rows):
    sheet = workbook.create_sheet(name)
    sheet.append(headers)
    for row in rows:
        sheet.append([None] * len(headers))
        for column, value in enumerate(row, start=1):
            cell = sheet.cell(sheet.max_row, column)
            if type(value) is int and abs(value) >= 10 ** 15:
                value = str(value)
            if isinstance(value, str):
                value = ILLEGAL_CHARACTERS_RE.sub(
                    lambda match: f"[U+{ord(match.group()):04X}]", value,
                )
                if len(value) > 32767:
                    value = value[:32720] + " [full value in evidence.json]"
                cell.value = value
                cell.data_type = "s"
            else:
                cell.value = value
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for cell in sheet[1]:
        cell.font = Font(bold=True)
        sheet.column_dimensions[cell.column_letter].width = min(45, max(15, len(str(cell.value)) + 2))


def write_reports(output_directory, scope, inputs, findings, links, phase3=None):
    findings.sort(key=lambda item: (
        ROLE_ORDER[item.source.role], item.source.worksheet, item.source.row,
        item.source.column, item.source.field, item.rule_id, item.explanation,
        source_json(item.related_sources),
    ))
    counts = {severity: sum(item.severity == severity for item in findings)
              for severity in ("blocking", "review", "informational")}
    status = "clean"
    if counts["review"]:
        status = "review_required"
    if counts["blocking"]:
        status = "blocked"
    workbook = Workbook()
    workbook.remove(workbook.active)
    mappings = [sheet for sheet in inputs.values() if sheet.mapping_audit is not None]
    if mappings:
        append_sheet(workbook, "Mappings", ("workbook_role", "worksheet", "input_sha256", "mapping_audit"), [
            (sheet.source.role, sheet.source.worksheet, sheet.source.sha256,
             json.dumps(sheet.mapping_audit, ensure_ascii=True, sort_keys=True)) for sheet in mappings
        ])
    append_sheet(workbook, "Findings", (
        "rule_id", "severity", "workbook_role", "workbook", "sha256", "worksheet",
        "excel_row", "field", "excel_column", "source_value", "related_sources", "explanation",
    ), [
        (
            item.rule_id, item.severity, item.source.role, item.source.workbook,
            item.source.sha256, item.source.worksheet, item.source.row or None,
            item.source.field, item.source.column or None,
            str(item.source_value) if item.source_value is not None else None,
            source_json(item.related_sources), item.explanation,
        ) for item in findings
    ])
    append_sheet(workbook, "Claim_Links", (
        "claim_id", "policy_id", "term_id", "link_status", "claim_workbook", "claim_sha256",
        "claim_worksheet", "claim_row", "policy_workbook", "policy_sha256",
        "policy_worksheet", "policy_row", "candidate_sources", "explanation",
    ), [
        (
            str(link.claim_id) if link.claim_id is not None else None,
            str(link.policy_id) if link.policy_id is not None else None,
            link.term_id, link.status, link.claim_source.workbook, link.claim_source.sha256,
            link.claim_source.worksheet, link.claim_source.row,
            link.policy_source.workbook if link.policy_source else None,
            link.policy_source.sha256 if link.policy_source else None,
            link.policy_source.worksheet if link.policy_source else None,
            link.policy_source.row if link.policy_source else None,
            source_json(link.candidates), link.explanation,
        ) for link in links
    ])
    append_sheet(workbook, "Inputs", (
        "workbook_role", "workbook", "worksheet", "sha256", "data_rows_read", "schema_available",
    ), [
        (sheet.source.role, sheet.source.workbook, sheet.source.worksheet, sheet.source.sha256,
         len(phase3["original_inputs"][sheet.source.role].records) if phase3 else len(sheet.records),
         sheet.available) for sheet in inputs.values()
    ])
    settings = {
        "schema_version": SCHEMA_VERSION, "rule_version": RULE_VERSION,
        "portfolio": scope.portfolio, "period_start": scope.period_start.isoformat(),
        "period_end": scope.period_end.isoformat(), "valuation_date": scope.valuation_date.isoformat(),
        "currency": "CAD", "validation_status": status,
        "blocking_findings": counts["blocking"], "review_findings": counts["review"],
        "informational_findings": counts["informational"],
    }
    if phase3 is not None:
        settings.update({
            "phase3_rule_version": phase3["version"], "dataset_version": phase3["dataset_version"],
            "dataset_status": phase3["dataset_status"], "processing_status": "completed",
        })
    append_sheet(workbook, "Run", ("setting", "value"), list(settings.items()))
    evidence = {
        "run": settings,
        "field_types": FIELDS,
        "money_unit": "integer CAD cents in parsed records",
        "inputs": [asdict(sheet.source) for sheet in inputs.values()],
        "records": [asdict(record) for sheet in inputs.values() for record in sheet.records],
        "findings": [asdict(item) for item in findings],
        "links": [asdict(link) for link in links],
    }
    if mappings:
        evidence["schema_mappings"] = {sheet.source.role: sheet.mapping_audit for sheet in mappings}
    if phase3 is not None:
        from .phase3_reporting import phase3_evidence
        evidence["phase3"] = phase3_evidence(phase3)
    output_directory = Path(output_directory)
    with TemporaryDirectory(prefix=".actucheck-", dir=output_directory) as staging:
        staging = Path(staging)
        (staging / "evidence.json").write_text(
            json.dumps(json_safe(evidence), ensure_ascii=False, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        workbook.save(staging / "Exception_Report.xlsx")
        artifacts = ["evidence.json"]
        if phase3 is not None:
            from .phase3_reporting import write_phase3_artifacts
            write_phase3_artifacts(staging, scope, inputs, phase3)
            artifacts.extend((
                "Cleaned_Policies.xlsx", "Cleaned_Claims.xlsx",
                "Reconciliation_Report.xlsx", "Audit_Trail.xlsx",
            ))
        artifacts.append("Exception_Report.xlsx")
        if phase3 is not None:
            receipt = {
                "processing_status": "completed", "validation_status": status,
                "dataset_version": phase3["dataset_version"], "dataset_status": phase3["dataset_status"],
                "artifacts": {name: sha256((staging / name).read_bytes()).hexdigest() for name in artifacts},
            }
            (staging / "run_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
            artifacts.append("run_receipt.json")
        for name in artifacts:
            os.replace(staging / name, output_directory / name)
    return status, counts
