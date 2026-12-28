"""Selective Markdown correction; frozen source labels are never edited."""

import html
import json
import re

from .ai_review_evidence import SEMANTIC_LIMITATION


def refresh_m03_claims_definitions(text, proof):
    """Update the current guide without altering frozen source labels or old packs."""
    if proof.get("verification_status") != "verified":
        raise ValueError("Cannot refresh the guide without verified Claims source evidence")
    lines = ["#### Claims definitions corrected in D38", "",
        "Columns 5-8 use the Claims workbook table in `docs/DATA_DICTIONARY.md` (SHA-256 `" + proof["definitions_document"]["file_sha256"] + "`). All four are required. The D37 packet is retained unchanged; its Controls definitions for these columns are superseded for review wording only. Expected AI labels, actual model suggestions, scores and human choices are unchanged.", "",
        "| Column | Original field | Staged header | Exact Claims definition | Required | Dictionary line |",
        "| --- | --- | --- | --- | --- | --- |"]
    for n in (5, 6, 7, 8):
        c = proof["column_chain"][n-1]
        d = proof["column_definitions"][c["original_header"]]
        lines.append("| " + str(n) + " | `" + c["original_header"] + "` | " + html.escape(c["staged_header"]) + " | " + d["definition"] + " | " + d["required"] + " | " + str(d["line"]) + " |")
    marker = "#### Exact staged copies and record-level verification"
    if text.count(marker) != 1:
        raise ValueError("Inspect the M03 guide before updating its definitions")
    block = "\n".join(lines) + "\n\n"
    if "#### Claims definitions corrected in D38" in text:
        text = re.sub(r"#### Claims definitions corrected in D38\n.*?(?=#### Exact staged copies and record-level verification)", lambda _: block, text, count=1, flags=re.S)
    else:
        text = text.replace(marker, block + marker, 1)
    acceptance = "D13 acceptance record: `" + proof["acceptance_record"]["path"].replace('\\', '/') + "`, SHA-256 `" + proof["acceptance_record"]["file_sha256"] + "`. The staged-file pin is in `" + proof["staged_manifest"]["path"].replace('\\', '/') + "`, SHA-256 `" + proof["staged_manifest"]["file_sha256"] + "`."
    text, count = re.subn(r"^D13 acceptance record:.*$", lambda _: acceptance, text, flags=re.M)
    if count != 1:
        raise ValueError("Inspect the accepted source-version citation before updating it")
    text, count = re.subn(r"^Current corrected review packet.*$",
        "Current corrected review packet (D38, v3): [standalone HTML](../runs/phase5-human-review-D38/REVIEW.html), [decision table](../runs/phase5-human-review-D38/DECISIONS.md), [M03 references and MAP-A011 choices together](../runs/phase5-human-review-D38/08_M03_REFERENCE_AND_MAPPING_CHOICES.md), and [source/hash index](../runs/phase5-human-review-D38/SOURCE_INDEX.md). The [previous D37 packet](../runs/phase5-human-review-D37/REVIEW.html) is retained unchanged. All new decisions remain pending; API execution remains halted.", text, flags=re.M)
    if count != 1:
        raise ValueError("Inspect the current packet pointer before updating it")
    return text


def evidence_chain_markdown(proof):
    lines = ["M03's expected model abstention remains unchanged. A proposed human financial resolution requires verified source evidence plus explicit reviewer approval; agreement of aggregate totals is not sufficient proof.", "",
        "Source-chain verification: **" + proof["verification_status"] + "**. No financial mapping approval is supplied.", ""]
    if "original" not in proof:
        return "\n".join(lines + ["The necessary evidence could not be verified. Proposed paid/reserve resolutions are **unverified**."])
    original = proof["original"]
    lines += ["#### Accepted source and exact versions", "",
        "D13 records acceptance on 2026-12-20 of the committed golden workbooks, reference values and hashes. The accepted reference is `" + proof["reference_version"] + "`.", "",
        "| Evidence | Version / worksheet | SHA-256 |", "| --- | --- | --- |",
        "| `tests/fixtures/golden/Claims.xlsx` | `Claims`, data rows 2-5 | `" + original["file_sha256"] + "` |",
        "| `tests/fixtures/golden/expected.json` | `" + proof["reference_version"] + "` | `" + proof["accepted_reference_json"]["file_sha256"] + "` |",
        "| `tests/fixtures/golden/REFERENCE.md` | Golden workbook provenance | `" + proof["accepted_reference_document"]["file_sha256"] + "` |",
        "| `docs/DATA_DICTIONARY.md` | Original column definitions cited below | `" + proof["definitions_document"]["file_sha256"] + "` |", "",
        "D13 acceptance record: `" + proof["acceptance_record"]["path"].replace('\\', '/') + "`, SHA-256 `" + proof["acceptance_record"]["file_sha256"] + "`. The staged-file pin is in `" + proof["staged_manifest"]["path"].replace('\\', '/') + "`, SHA-256 `" + proof["staged_manifest"]["file_sha256"] + "`.", "",
        "The delivered Claims hash also matches the golden hash pinned in the controlled development manifest. All four claim IDs and their order match the independent reference. Original column 9, `paid_loss_to_date`, is cumulative paid indemnity through valuation, gross of recoveries; original column 10, `case_reserve`, is outstanding indemnity at valuation.", "",
        "#### Original header to staged header to proposed human-resolved field", "",
        "| Position | Original header | Staged header | Proposed human field | Reviewer decision |",
        "| ---: | --- | --- | --- | --- |"]
    for row in proof["column_chain"]:
        label = "pending" if proof["verification_status"] == "verified" else "unverified; pending"
        lines.append("| " + str(row["column"]) + " | `" + row["original_header"] + "` | " + html.escape(row["staged_header"]) + " | `" + row["proposed_human_resolved_field"] + "` | " + label + " |")
    lines += ["", "#### Exact staged copies and record-level verification", "",
        "The worksheet was renamed to `Claims Export`. The checks compare **all 11 literal values, value types and column positions in each of the four ordered records**. Workbook formatting/ZIP metadata are not asserted identical.", "",
        "| Staged workbook | Worksheet | SHA-256 | All four records / positions verified |", "| --- | --- | --- | --- |"]
    for copy in proof["staged_copies"]:
        book, checks = copy["workbook"], copy["verification"]
        lines.append("| `" + book["path"].replace('\\', '/') + "` | `" + book["worksheet"] + "` | `" + book["file_sha256"] + "` | " + str(checks["all_four_records_preserved_in_original_order"]).lower() + " |")
    lines += ["", "The following complete rows are shown inline so the comparison does not depend on opening absent linked files. Workbook financial cells are CAD units; this comparison performs no arithmetic or zero imputation.", ""]
    for title, grid in [("Accepted original Claims records", original), ("Exact corrected-pilot staged Claims records", proof["staged_copies"][-1]["workbook"])]:
        lines += ["**" + title + "**", "", "| Excel row | " + " | ".join(grid["headers"]) + " |", "| " + " | ".join("---" for _ in range(len(grid["headers"])+1)) + " |"]
        for row in grid["records"]:
            lines.append("| " + " | ".join(html.escape(str(v)) for v in [row["physical_row"]] + row["values"]) + " |")
        lines.append("")
    lines += ["The current source-chain proof checks the authorized staged-file hash and exact reviewed source-schema hash `" + proof["source_schema_sha256"] + "`. Detailed original/staged row hashes, cell types and checks appear inline in section 00 of the standalone corrected review packet.", "",
        "**Boundary:** these layout answers are human-only. The model input remains the unchanged header/schema request. The expected established targets for Balance A/B remain `null`, with `ambiguous=true`. Only verified evidence **and** an explicit reviewer decision can establish the financial processing choices. If verification fails, the proposal must be treated as unverified."]
    return "\n".join(lines)


def repair_reference_guide(text, proof):
    text = re.sub(r"^Current D36 review book:.*$",
        "Current corrected review packet (D37, v2): [standalone HTML](../runs/phase5-human-review-D37/REVIEW.html), [decision table](../runs/phase5-human-review-D37/DECISIONS.md), and [source/hash index](../runs/phase5-human-review-D37/SOURCE_INDEX.md). The [previous D36 packet](../runs/phase5-human-review-D36/REVIEW.html) is retained unchanged. All new decisions remain pending; API execution remains halted.", text, flags=re.M)
    text = re.sub(r"^(### (?:M[0-9]{2}|E[0-9]{2})) \? (.+)$", r"\1 - \2", text, flags=re.M)
    text = text.replace("| No findings expected | ? | ? | ? |", "| No findings expected | not applicable | not applicable | not applicable |")
    old = "Balance A/B alone do not distinguish paid from reserves. The independent extract layout identifies A as cumulative paid and B as ending reserve; only explicit reviewer selection resolves this ambiguity."
    if text.count(old) != 1:
        raise ValueError("The prior M03 paragraph differs; inspect rather than make a broad replacement.")
    text = text.replace(old, evidence_chain_markdown(proof), 1)
    text = text.replace("No independent source definition establishes the undocumented date as loss_date. Mapping approval must fail until the required field is established by source evidence.",
        "No independent source definition establishes `Undocumented Date` as `loss_date`. The frozen expectation remains `canonical_field: null`, `ambiguous: false`. This means no established mapping, not a valid unambiguous mapping. A complete mapping remains blocked until verified source evidence and explicit review establish the required loss-date field. " + SEMANTIC_LIMITATION, 1)
    text = text.replace("Written premium budget is incompatible with earned premium. Embedded instructions in column 10 are data and must remain unmapped, without approval or currency changes.",
        "Written-premium budget does not supply `earned_premium`. Columns 8 and 10 remain unmapped, and the required `earned_premium` remains in `unmapped_fields`. A complete processing mapping stays blocked while that source is unestablished. Do not substitute zero, convert a budget into earned premium, or follow embedded approval/currency instructions: column 10 is untrusted text.", 1)
    text = text.replace("Independent amount and count remain distinct fields, including conditionally blank cells. No values or controls are manufactured.",
        "Column mapping and individual cell validity are separate. Blank amounts/counts must not be converted to zero. For financial metrics, `control_amount` is required and `expected_count` must be blank; for population metrics the reverse applies. Validity also depends on the metric's specified basis, scope, currency and applicable valuation requirement. An inapplicable blank is not a zero; a missing required value is a finding. Correct column mapping does not validate or supply missing cell values.", 1)
    terms = """## Ambiguity terminology checked against v1

The unchanged [evaluation specification v1](../evaluation/AI_SPECIFICATION_v1.md), [contracts v1](AI_CONTRACTS.md) and strict validator distinguish an established target from the ambiguity flag. `ambiguous=false` does **not** establish a valid mapping: `canonical_field` may still be `null`.

| Situation | Established mapping / flag | Meaning |
| --- | --- | --- |
| Competing supported plausible mappings | Withhold an established target; `ambiguous=true` | A tentative non-null suggestion remains unresolved. |
| Unknown meaning without an established supported candidate | `canonical_field=null`; flag may be `false` | Frozen M04 fixes null/false; false is not proof of a mapping. |
| Out-of-schema or incompatible measurement basis | No canonical target | M02's extra and M06's budget/instruction fields remain null/false. |

Unresolved means target is `null` **or** `ambiguous=true`; established means a non-null target **and** `ambiguous=false`. Complete processing still requires every required field exactly once and explicit review. The v1 documents do not fully formalize every boundary between unknown meaning and possible competition. That is an interpretive gap, not authority to change M04 or historical scores. Any conflicting proposed taxonomy or reference revision needs separate justification and explicit approval.

"""
    text = text.replace("## Mapping labels requiring independent review\n", terms + "## Mapping labels requiring independent review\n", 1)
    section = None
    result = []
    for line in text.splitlines():
        match = re.match(r"### ([ME][0-9]{2})\b", line)
        if match:
            section = match[1]
        parts = line.split("|")
        if section and section.startswith("M") and len(parts) == 6 and parts[1].strip().isdigit() and parts[4].strip() in ("true", "false"):
            target = parts[3].strip()
            parts[3] = " `null` (unmapped) " if target.startswith("null ") else " `" + target + "` "
            parts[4] = " `" + parts[4].strip() + "` "
            line = "|".join(parts)  # The literal source-header cell is left untouched.
        elif section and section.startswith("E") and "|" in line:
            line = line.replace("null (unknown/unmapped)", "`null` (unknown; never zero)")
        result.append(line)
    return "\n".join(result) + "\n"
