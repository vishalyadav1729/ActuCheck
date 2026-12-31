"""Offline source-lineage/formatting checks without revising the reference."""

from pathlib import Path
import shutil

import pytest
from openpyxl import load_workbook

from evaluation.ai_review_evidence import claim_grid, compare_claim_grids, control_cell_label, m03_evidence, claims_column_definitions
from evaluation.ai_human_review import ReviewBook
from evaluation.ai_reference_guide import repair_reference_guide, refresh_m03_claims_definitions
from src.actucheck.ai_contracts import read_json


ROOT = Path(__file__).resolve().parents[1]
SPEC = read_json(ROOT / "evaluation/ai_spec_v1.json")
HEADERS = next(c for c in SPEC["cases"] if c["case_id"] == "M03")["headers"]
LOCAL_EVIDENCE = (
    "runs/phase5bc-packet/workbooks/manifest.json",
    "runs/phase5bc-remaining-D30/workbooks/M03/Claims.xlsx",
    "runs/phase5bc-m03-v3-D34-final/cases/M03/request.json",
)
needs_local_evidence = pytest.mark.skipif(
    not all((ROOT / path).exists() for path in LOCAL_EVIDENCE),
    reason="Retained Phase 5 evidence under runs/ is local-only and absent from this checkout.",
)


def pair(tmp_path, defect=None):
    original = ROOT / "tests/fixtures/golden/Claims.xlsx"
    target = tmp_path / "Claims.xlsx"
    shutil.copyfile(original, target)
    book = load_workbook(target)
    sheet = book["Claims"]
    sheet.title = "Claims Export"
    for i, name in enumerate(HEADERS, 1): sheet.cell(1, i, name)
    if defect == "swapped_amounts":
        left, right = sheet.cell(2, 9).value, sheet.cell(3, 9).value
        sheet.cell(2, 9, right); sheet.cell(3, 9, left)
    elif defect == "swapped_headers":
        sheet.cell(1, 9, "Balance B"); sheet.cell(1, 10, "Balance A")
    elif defect == "omitted_claim": sheet.delete_rows(5)
    elif defect == "changed_type": sheet.cell(2, 9, str(sheet.cell(2, 9).value))
    book.save(target); book.close()
    return claim_grid(original, "Claims"), claim_grid(target, "Claims Export")


def test_all_four_claims_and_all_eleven_positions_are_verified(tmp_path):
    original, staged = pair(tmp_path)
    result = compare_claim_grids(original, staged, HEADERS)
    assert result["four_records_each"] and result["eleven_columns_each"]
    assert result["staged_headers_match_frozen_M03"] and result["all_four_records_preserved_in_original_order"]
    assert [r["staged_claim_id"] for r in result["row_checks"]] == ["C001", "C002", "C003", "C004"]
    assert result["aggregate_totals_used_as_proof"] is False


def test_equal_totals_do_not_establish_record_preservation(tmp_path):
    original, staged = pair(tmp_path, "swapped_amounts")
    assert sum(r["values"][8] for r in original["records"]) == sum(r["values"][8] for r in staged["records"])
    assert not compare_claim_grids(original, staged, HEADERS)["all_four_records_preserved_in_original_order"]


def test_omitted_claim_record_does_not_pass_four_record_check(tmp_path):
    original, staged = pair(tmp_path, "omitted_claim")
    result = compare_claim_grids(original, staged, HEADERS)
    assert not result["four_records_each"] and not result["all_four_records_preserved_in_original_order"]


@pytest.mark.parametrize("defect", ["swapped_headers", "changed_type"])
def test_positions_headers_and_literal_types_are_checked(tmp_path, defect):
    original, staged = pair(tmp_path, defect)
    result = compare_claim_grids(original, staged, HEADERS)
    assert not result["staged_headers_match_frozen_M03"] if defect == "swapped_headers" else not result["all_four_records_preserved_in_original_order"]


def test_blank_control_values_are_contextual_and_never_zero_defaults():
    assert "required value missing" in control_cell_label(None, True)
    assert "inapplicable" in control_cell_label(None, False)
    assert control_cell_label(0, True) == 0
    assert control_cell_label(4, True) == 4


def test_selective_syntax_repair_keeps_literal_header_question_mark():
    source = """Current D36 review book: old links
### M03 ? Claims

Balance A/B alone do not distinguish paid from reserves. The independent extract layout identifies A as cumulative paid and B as ending reserve; only explicit reviewer selection resolves this ambiguity.

### M04 ? Claims
| 3 | Undocumented Date? | null (unknown/unmapped) | false |
### E01 ? source case golden
| No findings expected | ? | ? | ? | note |
"""
    repaired = repair_reference_guide(source, {"verification_status": "unverified"})
    assert "### M04 - Claims" in repaired and "Undocumented Date?" in repaired
    assert "`null` (unmapped) | `false`" in repaired
    assert "not applicable" in repaired and "**unverified**" in repaired
    assert "null/false" not in source  # No frozen JSON is an output of this function.


def test_M04_expected_flag_is_not_reinterpreted_as_mapping_validity():
    label = next(c for c in SPEC["cases"] if c["case_id"] == "M04")["expected"][2]
    assert label == {"source_column": 3, "canonical_field": None, "ambiguous": False}


CLAIMS_SHARED_DEFINITIONS = {
    "period_start": (51, "Inclusive start of the reporting period associated with the snapshot."),
    "period_end": (52, "Exclusive end of that reporting period."),
    "valuation_date": (53, "Closing date through which cumulative payments and ending reserves are measured."),
    "currency": (54, "Currency of paid loss and reserve amounts."),
}


@needs_local_evidence
def test_m03_shared_definitions_use_claims_section_without_controls_overwrite():
    proof = m03_evidence(ROOT)
    assert proof["verification_status"] == "verified"
    for field, (line, definition) in CLAIMS_SHARED_DEFINITIONS.items():
        actual = proof["column_definitions"][field]
        assert actual["definition"] == definition
        assert actual["line"] == line and actual["required"] == "Yes"


@needs_local_evidence
def test_m03_reference_and_reviewer_evidence_cite_claims_definitions(tmp_path):
    book = ReviewBook(ROOT, tmp_path)
    case = book.mapping["M03"]
    for column in case["expected"][4:8]:
        _, evidence = book.mapping_evidence(case, column)
        dictionary = next(x for x in evidence if x["path"].endswith("DATA_DICTIONARY.md"))
        field = column["canonical_field"]
        assert dictionary["pointer"] == "Claims workbook, line " + str(CLAIMS_SHARED_DEFINITIONS[field][0]) + ": " + field


def test_claims_lookup_does_not_fall_back_to_another_workbook_role():
    lines = ["## Policies workbook", "| `valuation_date` | Date | Yes | Wrong policy meaning. |",
        "## Claims workbook", "| `currency` | Currency code | Yes | Claims currency. |",
        "## Financial control totals workbook", "| `valuation_date` | Date | Conditional | Wrong control meaning. |"]
    definitions = claims_column_definitions(lines)
    assert set(definitions) == {"currency"}
    assert definitions["currency"]["definition"] == "Claims currency."


@needs_local_evidence
def test_corrected_m03_definitions_render_in_reference_and_actual_views(tmp_path):
    book = ReviewBook(ROOT, tmp_path)
    book.mapping_references()
    mappings, _ = book.actuals()
    book.actual_mappings(mappings)
    references, actual = book.sections[0][1], book.sections[1][1]
    for _, definition in CLAIMS_SHARED_DEFINITIONS.values():
        for doc in (references, actual):
            assert definition in "\n".join(doc.md)
            assert definition in "\n".join(doc.html)
    item = next(i for i in book.items if i["item_id"] == "MAP-A011")
    assert item["recorded_decision"] == item["proposed_decision"] == "pending"
    assert all(p["decision"] == "pending" for p in item["reviewed_value"]["proposed_reviewer_resolutions"])
    book.m03_review_choices()
    combined = book.sections[-1][1]
    assert "REF-M03-C05" in "\n".join(combined.md) and "MAP-A011" in "\n".join(combined.md)
    assert len(book.items) == 84  # 72 references + 12 actual drafts; combined view adds no items.


@needs_local_evidence
def test_guide_refresh_keeps_one_definition_block_and_current_source_binding():
    proof = m03_evidence(ROOT)
    source = (ROOT / "docs/AI_REFERENCE_REVIEW_GUIDE.md").read_text(encoding="utf-8")
    updated = refresh_m03_claims_definitions(source, proof)
    assert refresh_m03_claims_definitions(updated, proof) == updated
    assert updated.count("#### Claims definitions corrected in D38") == 1
    assert proof["acceptance_record"]["file_sha256"] in updated
    for _, definition in CLAIMS_SHARED_DEFINITIONS.values():
        assert definition in updated


def test_unverified_source_cannot_refresh_guide():
    with pytest.raises(ValueError, match="verified Claims source evidence"):
        refresh_m03_claims_definitions("unchanged guide", {"verification_status": "unverified"})
