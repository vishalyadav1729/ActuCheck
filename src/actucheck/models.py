"""Typed records retain their original cell evidence."""

from dataclasses import dataclass, field, replace
from datetime import date
from typing import Any


@dataclass(frozen=True)
class Scope:
    portfolio: str
    period_start: date
    period_end: date
    valuation_date: date


@dataclass(frozen=True)
class Source:
    role: str
    workbook: str
    sha256: str
    worksheet: str
    row: int = 0
    field: str = ""
    column: int = 0


@dataclass
class Finding:
    rule_id: str
    severity: str
    source: Source
    explanation: str
    source_value: Any = None
    related_sources: list[Source] = field(default_factory=list)


@dataclass
class Record:
    source: Source
    raw: dict[str, Any]
    cell_types: dict[str, str]
    columns: dict[str, int]
    values: dict[str, Any] = field(default_factory=dict)
    invalid_fields: set[str] = field(default_factory=set)
    duplicate: bool = False

    def source_for(self, name):
        return replace(self.source, field=name, column=self.columns[name])


@dataclass
class InputSheet:
    source: Source
    records: list[Record] = field(default_factory=list)
    available: bool = False
    mapping_audit: dict | None = None


@dataclass
class ClaimLink:
    claim_source: Source
    claim_id: Any
    policy_id: Any
    status: str
    explanation: str
    term_id: str = ""
    policy_source: Source | None = None
    candidates: list[Source] = field(default_factory=list)


def add_finding(findings, record, rule_id, severity, name, explanation, related=()):
    findings.append(Finding(
        rule_id, severity, record.source_for(name), explanation,
        record.raw.get(name), list(related),
    ))
    if severity == "blocking":
        record.invalid_fields.add(name)
