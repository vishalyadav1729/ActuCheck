"""Validate canonical cells and row relationships without changing source values."""

import re
from collections import defaultdict
from dataclasses import replace
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation

from .intake import is_blank
from .models import Finding, add_finding
from .schema import CONDITIONAL_FIELDS, CONTROL_BASES, ENUMS, FIELDS, KEYS


def parse_value(value, kind):
    if kind == "text":
        if not isinstance(value, str):
            raise ValueError("Use nonblank text and preserve the identifier exactly as supplied.")
        return value
    if kind == "date":
        if isinstance(value, datetime):
            if value.time() != time() or value.tzinfo is not None:
                raise ValueError("Use a date without a time of day or timezone.")
            return value.date()
        if isinstance(value, date):
            return value
        if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            return date.fromisoformat(value)
        raise ValueError("Use ISO YYYY-MM-DD text or a genuine Excel date.")
    if kind in ENUMS:
        if value not in ENUMS[kind]:
            raise ValueError(f"Use one of {', '.join(ENUMS[kind])}.")
        return value
    if kind == "count":
        if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
            raise ValueError("Use a nonnegative integer count in a numeric cell.")
        number = Decimal(str(value))
        if not number.is_finite() or number < 0 or number != number.to_integral_value():
            raise ValueError("Use a nonnegative integer count.")
        return int(number)
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise ValueError("Use a finite decimal number.")
    if isinstance(value, str) and not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)", value):
        raise ValueError("Use a plain signed decimal number without separators.")
    number = Decimal(str(value))
    precision = 2 if kind == "money" else 6
    if not number.is_finite() or number.as_tuple().exponent < -precision:
        raise ValueError(f"Use a finite number with at most {precision} decimal places.")
    if kind == "money":
        # Scaling the decimal tuple avoids rounding under Decimal's context precision.
        sign, digits, exponent = number.as_tuple()
        magnitude = int("".join(str(digit) for digit in digits))
        return (-1 if sign else 1) * magnitude * 10 ** (exponent + 2)
    return number


def require_value(record, name, findings):
    if is_blank(record.raw[name]):
        add_finding(
            findings, record, "VAL001", "blocking", name,
            f"The required field '{name}' is blank. Obtain source evidence before supplying a value.",
        )


def validate_cells(record, findings):
    role = record.source.role
    for name, kind in FIELDS[role].items():
        value = record.raw[name]
        required = role != "Controls" or name not in CONDITIONAL_FIELDS
        if is_blank(value):
            if required:
                require_value(record, name, findings)
            continue
        if record.cell_types[name] == "f":
            add_finding(
                findings, record, "VAL002", "blocking", name,
                "This cell contains a formula. Supply a literal source value for the canonical field.",
            )
            continue
        if record.cell_types[name] == "e":
            add_finding(
                findings, record, "VAL003", "blocking", name,
                "This cell contains an Excel error. Obtain a usable source value.",
            )
            continue
        try:
            record.values[name] = parse_value(value, kind)
        except (ValueError, InvalidOperation, OverflowError) as error:
            rule_id = "VAL004" if kind in ENUMS else "VAL003"
            add_finding(findings, record, rule_id, "blocking", name, str(error))


def validate_scope(record, scope, findings):
    for name, expected in (("period_start", scope.period_start), ("period_end", scope.period_end)):
        if name in record.values and record.values[name] != expected:
            add_finding(
                findings, record, "VAL005", "blocking", name,
                f"This reporting-period field must equal {expected.isoformat()} for the selected month.",
            )
    if "valuation_date" in record.values and record.values["valuation_date"] != scope.valuation_date:
        add_finding(
            findings, record, "VAL006", "blocking", "valuation_date",
            f"The closing valuation must be {scope.valuation_date.isoformat()}.",
        )


def validate_dates(record, findings):
    values = record.values
    if record.source.role == "Policies":
        if "coverage_start" in values and "coverage_end" in values:
            if values["coverage_end"] <= values["coverage_start"]:
                add_finding(
                    findings, record, "VAL007", "blocking", "coverage_end",
                    "Coverage end must be after coverage start. The end date is excluded from coverage.",
                )
    if record.source.role == "Claims":
        if "loss_date" in values and "reported_date" in values:
            if values["reported_date"] < values["loss_date"]:
                add_finding(
                    findings, record, "VAL007", "blocking", "reported_date",
                    "The reported date precedes the loss date. Review the source dates.",
                )
        if "reported_date" in values and "valuation_date" in values:
            if values["reported_date"] > values["valuation_date"]:
                add_finding(
                    findings, record, "VAL007", "blocking", "reported_date",
                    "The claim was reported after the selected closing valuation.",
                )


def validate_reviews(record, findings):
    for name, rule_id, message in (
        ("earned_premium", "REV001",
         "Signed premium adjustment. Retain the supplied sign and review its source rationale and period attribution."),
        ("paid_loss_to_date", "REV002",
         "Cumulative paid indemnity is negative. Investigate the ending balance and its source history."),
        ("case_reserve", "REV003",
         "The ending case reserve is negative. Review the balance and distinguish it from a reserve release."),
        ("earned_exposure", "REV004",
         "Earned exposure is negative. The owner must determine the adjustment's eligibility from source evidence."),
    ):
        if name in record.values and record.values[name] < 0:
            add_finding(findings, record, rule_id, "review", name, message)
    if record.values.get("claim_status") == "closed" and record.values.get("case_reserve", 0) != 0:
        add_finding(
            findings, record, "REV005", "review", "case_reserve",
            "A closed claim has a nonzero ending reserve. Review its status and reserve evidence.",
        )


def validate_control(record, findings):
    metric = record.values.get("metric")
    if metric is None:
        return
    if record.values.get("basis") is not None and record.values["basis"] != CONTROL_BASES[metric]:
        add_finding(
            findings, record, "CTL002", "blocking", "basis",
            f"The metric '{metric}' requires basis '{CONTROL_BASES[metric]}'.",
        )
    is_count = metric in ("policy_term_count", "claim_count")
    needs_valuation = metric not in ("earned_premium", "policy_term_count")
    for name, required in (
        ("valuation_date", needs_valuation),
        ("expected_count", is_count),
        ("control_amount", not is_count),
    ):
        if required:
            require_value(record, name, findings)
        elif not is_blank(record.raw[name]):
            add_finding(
                findings, record, "CTL001", "blocking", name,
                f"Leave '{name}' blank for the '{metric}' control.",
            )


def record_signature(record):
    return tuple(
        record.values[name] if name in record.values
        else (type(record.raw[name]).__name__, str(record.raw[name]), record.cell_types[name])
        for name in FIELDS[record.source.role]
    )


def validate_duplicates(sheet, findings):
    groups = defaultdict(list)
    fields = KEYS[sheet.source.role]
    for record in sheet.records:
        if all(name in record.values for name in fields):
            groups[tuple(record.values[name] for name in fields)].append(record)
    for group in groups.values():
        if len(group) < 2:
            continue
        exact = len({record_signature(record) for record in group}) == 1
        rule_id = "VAL008" if exact else "VAL009"
        description = "An exact duplicate row" if exact else "Conflicting rows"
        sources = [record.source_for(fields[0]) for record in group]
        for record in group:
            record.duplicate = True
            add_finding(
                findings, record, rule_id, "blocking", fields[0],
                f"{description} shares this business key. Preserve all physical rows and obtain an approved disposition.",
                sources,
            )


def validate_overlaps(policies, findings):
    grouped = defaultdict(list)
    for record in policies.records:
        needed = ("policy_id", "coverage_start", "coverage_end")
        if all(name in record.values and name not in record.invalid_fields for name in needed):
            grouped[record.values["policy_id"]].append(record)
    for records in grouped.values():
        for index, first in enumerate(records):
            for second in records[index + 1:]:
                if first.duplicate or second.duplicate:
                    continue
                if max(first.values["coverage_start"], second.values["coverage_start"]) < min(
                    first.values["coverage_end"], second.values["coverage_end"],
                ):
                    related = [first.source_for("coverage_start"), second.source_for("coverage_start")]
                    for record in (first, second):
                        add_finding(
                            findings, record, "VAL010", "review", "coverage_start",
                            "Coverage terms for this policy overlap. Review the source terms; affected claims may have ambiguous coverage.",
                            related,
                        )


def validate_inputs(inputs, scope, findings):
    for sheet in inputs.values():
        for record in sheet.records:
            validate_cells(record, findings)
            validate_scope(record, scope, findings)
            validate_dates(record, findings)
            validate_reviews(record, findings)
            if sheet.source.role == "Controls":
                validate_control(record, findings)
        validate_duplicates(sheet, findings)
    controls = inputs["Controls"]
    if controls.available:
        present = {record.values.get("metric") for record in controls.records}
        for metric in sorted(set(CONTROL_BASES) - present):
            findings.append(Finding(
                "CTL003", "blocking", replace(controls.source, field="metric"),
                f"The required '{metric}' control row is missing.",
            ))
    validate_overlaps(inputs["Policies"], findings)
