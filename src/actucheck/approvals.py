"""Read local, explicit reviewer records and apply them to derived records."""

import json
from copy import deepcopy
from dataclasses import asdict
from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

from .models import Finding, Source
from .schema import FIELDS, KEYS
from .validation import parse_value


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON property '{key}'.")
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError(f"Invalid JSON number {value}.")


def read_submission(path, rule_id, findings):
    if path is None:
        return None, None
    path = Path(path)
    metadata = {"path": str(path.resolve()), "sha256": "", "document": None}
    try:
        contents = path.read_bytes()
        metadata["sha256"] = sha256(contents).hexdigest()
        document = json.loads(
            contents.decode("utf-8-sig"), parse_float=Decimal,
            object_pairs_hook=unique_object,
            parse_constant=invalid_constant,
        )
        if not isinstance(document, dict) or type(document.get("version")) is not int or document["version"] != 1:
            raise ValueError("Use a JSON object with integer version 1.")
        metadata["document"] = document
        return document, metadata
    except (OSError, UnicodeError, ValueError) as error:
        metadata["error"] = str(error)
        reject_submission(metadata, rule_id, str(error), findings)
        return None, metadata


def reject_submission(metadata, rule_id, message, findings):
    findings.append(Finding(
        rule_id, "blocking",
        Source("Controls", metadata["path"], metadata["sha256"], "", field="review_document"),
        message,
    ))
    metadata["error"] = message


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def check_review(item):
    for name in ("reviewer", "approved_at", "rationale", "evidence_ref"):
        if not nonblank(item.get(name)):
            raise ValueError(f"Reviewer record requires nonblank '{name}'.")
    timestamp = datetime.fromisoformat(item["approved_at"].replace("Z", "+00:00"))
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("Approval timestamps require an explicit timezone.")


def check_scope(document, scope):
    expected = {
        "portfolio": scope.portfolio, "period_start": scope.period_start.isoformat(),
        "period_end": scope.period_end.isoformat(), "valuation_date": scope.valuation_date.isoformat(),
        "currency": "CAD",
    }
    for name, value in expected.items():
        if document.get(name) != value:
            raise ValueError(f"Review document '{name}' must equal the selected run scope.")


def same_original(expected, actual):
    if isinstance(actual, bool):
        return type(expected) is bool and expected == actual
    if isinstance(actual, (int, float, Decimal)):
        return not isinstance(expected, bool) and isinstance(expected, (int, float, Decimal)) and expected == actual
    if isinstance(actual, (date, datetime)):
        try:
            return parse_value(expected, "date") == parse_value(actual, "date")
        except ValueError:
            return False
    return type(expected) is type(actual) and expected == actual


def bound_record(item, inputs):
    role = item.get("workbook_role")
    if role not in inputs:
        raise ValueError("Reviewer record has an unknown workbook_role.")
    sheet = inputs[role]
    supplied_hash = item.get("input_sha256")
    if not isinstance(supplied_hash, str) or supplied_hash.lower() != sheet.source.sha256 or not sheet.source.sha256:
        raise ValueError("Stale reviewer record: the input SHA-256 differs.")
    if item.get("worksheet") != sheet.source.worksheet:
        raise ValueError("Stale reviewer record: the worksheet differs.")
    row = item.get("row")
    if type(row) is not int:
        raise ValueError("Reviewer records require an integer Excel row.")
    records = [record for record in sheet.records if record.source.row == row]
    if len(records) != 1:
        raise ValueError("Stale reviewer record: the source row is unavailable.")
    return records[0]


def check_original_row(item, record):
    original = item.get("original_values")
    if not isinstance(original, dict) or set(original) != set(record.raw):
        raise ValueError("A row decision requires every canonical original_values field.")
    if not all(same_original(original[name], value) for name, value in record.raw.items()):
        raise ValueError("Stale reviewer record: original row values differ.")


def correction_plan(document, inputs):
    allowed = {"version", "corrections", "duplicate_dispositions", "exclusions"}
    if set(document) - allowed:
        raise ValueError("Unknown property in correction document.")
    plan, identifiers, cells, selected_rows, excluded_rows = [], set(), set(), set(), set()
    for kind in ("corrections", "duplicate_dispositions", "exclusions"):
        items = document.get(kind, [])
        if not isinstance(items, list):
            raise ValueError(f"'{kind}' must be a list.")
        for item in items:
            if not isinstance(item, dict):
                raise ValueError("Each reviewer action must be an object.")
            common = {"action_id", "workbook_role", "input_sha256", "worksheet",
                      "reviewer", "approved_at", "rationale", "evidence_ref"}
            extra = {
                "corrections": {"row", "field", "original_value", "replacement_value"},
                "duplicate_dispositions": {"rows", "retained_row"},
                "exclusions": {"row", "original_values", "comparable_controls_sha256", "control_scope_ref"},
            }[kind]
            if set(item) - (common | extra):
                raise ValueError("Unknown property in a reviewer action.")
            check_review(item)
            action_id = item.get("action_id")
            if not nonblank(action_id) or action_id in identifiers:
                raise ValueError("Every reviewer action requires a unique action_id.")
            identifiers.add(action_id)
            if kind == "duplicate_dispositions":
                rows = item.get("rows")
                if not isinstance(rows, list) or len(rows) < 2:
                    raise ValueError("Duplicate disposition requires the complete source-row group.")
                records = []
                for row in rows:
                    if not isinstance(row, dict) or set(row) != {"row", "original_values"}:
                        raise ValueError("Duplicate rows require row and original_values.")
                    record = bound_record({**item, "row": row.get("row")}, inputs)
                    check_original_row(row, record)
                    records.append(record)
                retained = item.get("retained_row")
                row_numbers = [record.source.row for record in records]
                if type(retained) is not int or retained not in row_numbers or len(set(row_numbers)) != len(row_numbers):
                    raise ValueError("Duplicate disposition requires one retained row from its unique source rows.")
                role = records[0].source.role
                keys = KEYS[role]
                key = tuple(records[0].values.get(name) for name in keys)
                group = [
                    record for record in inputs[role].records
                    if tuple(record.values.get(name) for name in keys) == key
                ]
                if not all(record.duplicate for record in records) or set(row_numbers) != {record.source.row for record in group}:
                    raise ValueError("Disposition rows must be the complete existing duplicate business-key group.")
                coordinates = {(role, row) for row in row_numbers}
                if selected_rows.intersection(coordinates) or excluded_rows.intersection(coordinates):
                    raise ValueError("Conflicting row dispositions.")
                selected_rows.update(coordinates)
                excluded_rows.update((role, row) for row in row_numbers if row != retained)
                plan.append((kind, item, records))
                continue
            record = bound_record(item, inputs)
            coordinate = record.source.role, record.source.row
            if kind == "corrections":
                name = item.get("field")
                if name not in FIELDS[record.source.role] or "original_value" not in item or "replacement_value" not in item:
                    raise ValueError("A correction requires field, original_value and replacement_value.")
                if not same_original(item["original_value"], record.raw[name]):
                    raise ValueError("Stale correction: the original cell value differs.")
                if isinstance(item["replacement_value"], (dict, list)):
                    raise ValueError("A replacement must be a literal scalar cell value.")
                replacement = item["replacement_value"]
                if isinstance(replacement, str) and (len(replacement) > 32767 or ILLEGAL_CHARACTERS_RE.search(replacement)):
                    raise ValueError("A replacement must fit a literal Excel cell without unsupported control characters.")
                cell = (*coordinate, name)
                if cell in cells:
                    raise ValueError("Conflicting corrections target the same source cell.")
                cells.add(cell)
            else:
                check_original_row(item, record)
                if record.source.role not in ("Policies", "Claims") or record.duplicate:
                    raise ValueError("Use duplicate_dispositions for duplicate rows; population exclusions cover Policies or Claims.")
                if coordinate in excluded_rows or coordinate in selected_rows:
                    raise ValueError("Conflicting row exclusions.")
                controls = inputs["Controls"]
                control_hash = item.get("comparable_controls_sha256")
                if not isinstance(control_hash, str) or control_hash.lower() != controls.source.sha256 or not controls.source.sha256:
                    raise ValueError("A population exclusion requires the submitted comparable Controls SHA-256.")
                scope_ref = item.get("control_scope_ref")
                metrics = {"policy_term_count", "earned_premium"}
                if record.source.role == "Claims":
                    metrics = {"claim_count", "paid_loss_to_date", "case_reserve", "reported_incurred_loss"}
                relevant = [row for row in controls.records if row.values.get("metric") in metrics]
                if (
                    not nonblank(scope_ref) or len(relevant) != len(metrics)
                    or {row.values.get("metric") for row in relevant} != metrics
                    or any(row.invalid_fields or row.duplicate or row.values.get("control_source_ref") != scope_ref for row in relevant)
                ):
                    raise ValueError("Every affected independent control requires the matching control_scope_ref.")
                excluded_rows.add(coordinate)
            plan.append((kind, item, [record]))
    if not plan:
        raise ValueError("The correction document contains no reviewer actions.")
    if any((role, row) in excluded_rows for role, row, _ in cells):
        raise ValueError("A corrected cell cannot also be excluded by a row decision.")
    return plan, excluded_rows


def apply_corrections(path, original_inputs, findings):
    derived = deepcopy(original_inputs)
    document, metadata = read_submission(path, "COR001", findings)
    audit = []
    if document is not None:
        try:
            plan, excluded = correction_plan(document, original_inputs)
        except (ValueError, TypeError, KeyError) as error:
            reject_submission(metadata, "COR002", str(error), findings)
            metadata["status"] = "rejected"
        else:
            records = {
                (role, record.source.row): record
                for role, sheet in derived.items() for record in sheet.records
            }
            for kind, item, sources in plan:
                for source in sources:
                    target = records[source.source.role, source.source.row]
                    before = deepcopy(target.raw)
                    if kind == "corrections":
                        name = item["field"]
                        value = item["replacement_value"]
                        target.raw[name] = value
                        target.cell_types[name] = "s" if isinstance(value, str) else "n"
                        if isinstance(value, bool):
                            target.cell_types[name] = "b"
                    audit.append({
                        "action": kind, "approval": item, "source": asdict(source.source),
                        "before": before, "after": deepcopy(target.raw),
                        "retained": (source.source.role, source.source.row) not in excluded,
                    })
            for role, sheet in derived.items():
                sheet.records = [record for record in sheet.records if (role, record.source.row) not in excluded]
            metadata["status"] = "applied"
    elif metadata is not None:
        metadata["status"] = "rejected"
    for sheet in derived.values():
        for record in sheet.records:
            record.values.clear()
            record.invalid_fields.clear()
            record.duplicate = False
    return derived, audit, metadata
