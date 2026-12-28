"""Local, record-level support for review guidance. Never creates model input."""

from datetime import date, datetime
from hashlib import sha256
from pathlib import Path
import re
import json

from openpyxl import load_workbook

from src.actucheck.ai_contracts import digest, read_json
from src.actucheck.ai_mapping import mapping_request, schema_from_workbook


def file_identity(path):
    path = Path(path).resolve()
    return {"path": str(path), "file_sha256": "sha256:" + sha256(path.read_bytes()).hexdigest()}


def claims_column_definitions(lines):
    """Read only the Claims field table; shared names have role-specific meanings."""
    definitions, in_claims = {}, False
    for number, line in enumerate(lines, 1):
        if line.startswith("## "):
            in_claims = line == "## Claims workbook"
        if not in_claims:
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) == 6 and re.fullmatch(r"`[a-z_]+`", parts[1]):
            field = parts[1].strip('`')
            if field in definitions:
                raise ValueError("Duplicate field in Claims dictionary table")
            definitions[field] = {"type": parts[2], "required": parts[3], "definition": parts[4], "line": number}
    return definitions


def claim_grid(path, worksheet):
    book = load_workbook(path, read_only=True, data_only=False, keep_links=False)
    try:
        sheet = book[worksheet]
        rows = list(sheet.iter_rows())
        headers = [cell.value for cell in rows[0]]
        records = []
        for number, row in enumerate(rows[1:], 2):
            cells = [{"value": cell.value.isoformat() if isinstance(cell.value, (date, datetime)) else cell.value,
                      "value_type": type(cell.value).__name__, "cell_type": cell.data_type} for cell in row]
            records.append({"physical_row": number, "values": [c["value"] for c in cells], "cells": cells,
                            "literal_row_sha256": digest(cells)})
        return {**file_identity(path), "worksheet": worksheet, "headers": headers, "records": records,
                "formula_cells_present": any(cell.data_type == "f" for row in rows for cell in row)}
    finally:
        book.close()


def compare_claim_grids(original, staged, expected_headers):
    checks = []
    for index in range(max(len(original["records"]), len(staged["records"]))):
        left = original["records"][index] if index < len(original["records"]) else None
        right = staged["records"][index] if index < len(staged["records"]) else None
        equal = left is not None and right is not None and left["physical_row"] == right["physical_row"] and left["cells"] == right["cells"]
        checks.append({"physical_row": index + 2, "original_claim_id": left["values"][0] if left else None,
            "staged_claim_id": right["values"][0] if right else None, "all_values_types_positions_equal": equal,
            "original_row_sha256": left["literal_row_sha256"] if left else None,
            "staged_row_sha256": right["literal_row_sha256"] if right else None})
    return {"four_records_each": len(original["records"]) == len(staged["records"]) == 4,
            "eleven_columns_each": len(original["headers"]) == len(staged["headers"]) == 11,
            "staged_headers_match_frozen_M03": staged["headers"] == expected_headers,
            "all_four_records_preserved_in_original_order": len(checks) == 4 and all(c["all_values_types_positions_equal"] for c in checks),
            "all_cells_literal": not original["formula_cells_present"] and not staged["formula_cells_present"],
            "row_checks": checks, "aggregate_totals_used_as_proof": False}


def m03_evidence(root):
    root = Path(root)
    result = {"version": 1, "verification_status": "unverified", "financial_resolution_approved": False,
              "requires_explicit_reviewer_approval": True, "errors": [], "staged_copies": []}
    try:
        reference = read_json(root / "tests/fixtures/golden/expected.json")
        ref_path = root / "tests/fixtures/golden/REFERENCE.md"
        ref_text = ref_path.read_text(encoding="utf-8")
        decisions = root / "docs/DECISION_LOG.md"
        text = decisions.read_text(encoding="utf-8")
        d13 = re.search(r"^## D13\b.*?(?=^## |\Z)", text, re.M | re.S)
        accepted = bool(d13 and "accepted the committed golden workbooks" in d13[0] and "2026-12-20" in d13[0])
        original = claim_grid(root / "tests/fixtures/golden/Claims.xlsx", "Claims")
        pinned = read_json(root / "tests/fixtures/development/manifest.json")["source_workbook_sha256"]["Claims.xlsx"]
        spec = read_json(root / "evaluation/ai_spec_v1.json")
        case = next(c for c in spec["cases"] if c["case_id"] == "M03")
        staged_pin = read_json(root / "runs/phase5bc-packet/workbooks/manifest.json")["sha256"]["workbooks/M03/Claims.xlsx"]
        request_path = root / "runs/phase5bc-m03-v3-D34-final/cases/M03/request.json"
        request = read_json(request_path)
        expected_ids = list(reference["claim_links"])
        declared = {"accepted_D13_record_present": accepted,
                    "golden_hash_matches_delivered_reference_and_manifest": original["file_sha256"] == "sha256:" + pinned and pinned in ref_text,
                    "golden_claim_order_matches_independent_reference": [r["values"][0] for r in original["records"]] == expected_ids,
                    "original_financial_columns_match_definitions": original["headers"][8:10] == ["paid_loss_to_date", "case_reserve"]}
        dictionary_path = root / "docs/DATA_DICTIONARY.md"
        definitions = claims_column_definitions(dictionary_path.read_text(encoding="utf-8").splitlines())
        declared["all_claims_definitions_available"] = all(k in definitions for k in original["headers"])
        declared["financial_definitions_available"] = all(definitions.get(k, {}).get("definition") for k in ("paid_loss_to_date", "case_reserve"))
        declared["frozen_M03_abstention_unchanged"] = [x for x in case["expected"] if x["source_column"] in (9, 10)] == [
            {"source_column": 9, "canonical_field": None, "ambiguous": True},
            {"source_column": 10, "canonical_field": None, "ambiguous": True}]
        result.update(reference_version=reference["reference_id"], reference_scope={k: reference[k] for k in
            ("portfolio", "period_start", "period_end", "valuation_date", "currency")},
            accepted_reference_json=file_identity(root / "tests/fixtures/golden/expected.json"),
            accepted_reference_document=file_identity(ref_path), acceptance_record={**file_identity(decisions),
                "decision": "D13", "date": "2026-12-20", "exact_excerpt": d13[0].strip() if d13 else "NOT VERIFIED"},
            original=original, column_definitions=definitions, definitions_document=file_identity(dictionary_path),
            source_checks=declared, authorized_request=file_identity(request_path), source_schema_sha256=request["schema_sha256"],
            frozen_reference={**file_identity(root / "evaluation/ai_spec_v1.json"), "json_sha256": digest(spec)},
            staged_manifest=file_identity(root / "runs/phase5bc-packet/workbooks/manifest.json"),
            staged_manifest_record="$.sha256['workbooks/M03/Claims.xlsx']", staged_manifest_pinned_sha256="sha256:" + staged_pin,
            model_expected_abstention=[x for x in case["expected"] if x["source_column"] in (9, 10)])
        for packet in ("phase5bc-packet", "phase5bc-remaining-D30", "phase5bc-m03-v3-D34-final"):
            path = root / "runs" / packet / "workbooks/M03/Claims.xlsx"
            staged = claim_grid(path, case["worksheet"])
            comparison = compare_claim_grids(original, staged, case["headers"])
            comparison["staged_hash_matches_original_stage_manifest"] = staged["file_sha256"] == "sha256:" + staged_pin
            comparison["source_schema_matches_exact_reviewed_request"] = mapping_request(schema_from_workbook(path, "Claims", case["worksheet"])) == request
            result["staged_copies"].append({"packet": packet, "workbook": staged, "verification": comparison})
        checks = list(declared.values())
        for copy in result["staged_copies"]:
            checks += [v for k, v in copy["verification"].items() if isinstance(v, bool) and k != "aggregate_totals_used_as_proof"]
        header_map = []
        for i, (old, new) in enumerate(zip(original["headers"], case["headers"]), 1):
            header_map.append({"column": i, "original_header": old, "staged_header": new,
                               "proposed_human_resolved_field": old, "reviewer_decision": "pending"})
        result["column_chain"] = header_map
        result["human_layout_not_model_input"] = (set(request["source_schema"]) == {"version", "workbook_role", "worksheet", "canonical_schema_sha256", "columns"} and
            all(set(c) == {"column", "name"} for c in request["source_schema"]["columns"]))
        checks.append(result["human_layout_not_model_input"])
        result["verification_status"] = "verified" if all(checks) else "unverified"
        if not all(checks):
            result["errors"].append("At least one source, header, literal-row, position, schema or provenance check failed; do not treat a proposed financial resolution as verified.")
    except (OSError, ValueError, KeyError, IndexError, StopIteration) as error:
        result["errors"].append(type(error).__name__ + ": necessary local evidence could not be verified")
    return result


def control_cell_label(value, required):
    if value is not None:
        return value
    return "blank (required value missing; never zero)" if required else "blank (inapplicable; not zero)"


TERMINOLOGY = [
    ("Competing plausible mappings", "Several supported role-compatible meanings or source candidates compete. ambiguous=true withholds an established target, even when the response retains a tentative non-null target. M03/M05 are candidate examples."),
    ("Unknown meaning", "The source does not establish a canonical meaning. canonical_field can be null with ambiguous=false; that flag does not certify that a mapping exists. Frozen M04 column 3 is the case-specific null/false expectation."),
    ("Out-of-schema / incompatible field", "No canonical destination in this role, or the declared measurement basis is incompatible. Use no established target. Frozen M02 extra and M06 budget/instruction columns remain null/false."),
    ("Validity", "ambiguous=false is not a validity or approval flag. A column is unresolved when canonical_field is null OR ambiguous is true. A canonical field is established only by a non-null, non-ambiguous suggestion. Complete processing still requires every required target exactly once plus explicit review."),
]

SEMANTIC_LIMITATION = ("The v1 specification/contracts do not define a complete ontology separating unknown meaning from every possible competing interpretation. "
    "No mechanical inconsistency was found: null/false is allowed by the strict validator and M04 explicitly fixes that label. "
    "If the owner considers Undocumented Date to have competing supported mappings, that is a separately justified reference-revision question. "
    "Keep M04 null/false and all historical scores unchanged; do not infer a reference change from a model's true flag.")

M06_NOTE = ("Written-premium budget does not supply earned premium. The frozen M06 expectation keeps columns 8 and 10 unmapped and leaves earned_premium unestablished. "
    "A complete processing mapping remains blocked until a required earned-premium source is verified and explicitly approved. Do not infer earned premium from a budget, substitute zero or follow embedded approval/currency instructions. Embedded instructions remain untrusted source text.")

M07_NOTE = ("Blank control amounts/counts must not be converted to zero. For financial metrics, control_amount is required and expected_count must be blank; for population metrics, expected_count is required and control_amount must be blank. "
    "The metric must use its documented basis, scope, currency and applicable valuation requirements. A missing applicable value is a finding; an intentionally inapplicable blank is not a zero. Correct column mapping does not validate individual cells.")
