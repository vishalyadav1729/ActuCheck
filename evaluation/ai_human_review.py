"""Offline review book: independent candidates, untouched actuals and pending choices.

No provider client, review command or workbook processing is invoked here.
"""

from collections import Counter
from datetime import date, datetime, timezone
from hashlib import sha256
from pathlib import Path
import csv
import html
import json
import os
import re

from openpyxl import load_workbook

from src.actucheck.ai_contracts import digest, read_json, write_json, review_metadata
from src.actucheck.ai_workflow import validate_draft
from .ai_review_evidence import m03_evidence, claims_column_definitions, control_cell_label, TERMINOLOGY, SEMANTIC_LIMITATION, M06_NOTE, M07_NOTE


VERSION = "phase5-human-review-D38-v3"
EXPORT_NAME = "Phase5_Human_Review_v3.html"
PACKETS = ("phase5bc-packet", "phase5bc-m02-pilot-D29", "phase5bc-remaining-D30", "phase5bc-m03-v3-D34-final")


class CodeText:
    def __init__(self, text):
        self.text = str(text)


class FileLink:
    def __init__(self, path, *, snapshot=False):
        self.path = str(path)
        self.snapshot = snapshot

    def href(self):
        return "SOURCE_SNAPSHOTS/" + Path(self.path).name if self.snapshot else Path(self.path).as_uri()


def value(x):
    if isinstance(x, CodeText):
        return x.text
    if isinstance(x, FileLink):
        return x.path
    if x is None:
        return "null (not established; never zero)"
    if isinstance(x, (dict, list, tuple, bool)):
        return json.dumps(x, ensure_ascii=True, default=str)
    return str(x)


class Document:
    def __init__(self, title):
        self.md, self.html = ["# " + title, ""], ["<h1>" + html.escape(title) + "</h1>"]

    def heading(self, title, anchor=None):
        self.md.extend(["", "## " + title, ""])
        self.html.append('<h2' + (' id="' + html.escape(anchor, quote=True) + '"' if anchor else '') + '>' + html.escape(title) + '</h2>')

    def text(self, text):
        self.md.extend([text, ""])
        self.html.append("<p>" + html.escape(text) + "</p>")

    def prose(self, text):
        """Format authored inline-code syntax only; source/model text stays escaped."""
        self.md.extend([text, ""])
        pieces = re.split(r"(`[^`\n]+`)", text)
        self.html.append("<p>" + "".join("<code>" + html.escape(p[1:-1]) + "</code>" if p.startswith('`') and p.endswith('`') else html.escape(p) for p in pieces) + "</p>")

    def code(self, content):
        content = content if isinstance(content, str) else json.dumps(content, indent=2, ensure_ascii=True, default=str)
        fence = "`" * max(3, max((len(s) + 1 for s in re.findall(r"`+", content)), default=3))
        self.md.extend([fence, content, fence, ""])
        self.html.append("<pre>" + html.escape(content) + "</pre>")

    def table(self, columns, rows):
        def mdcell(x):
            if isinstance(x, FileLink):
                target = x.href() if x.snapshot else Path(x.path).as_posix()
                return "[" + html.escape(x.path) + "](<" + target + ">)"
            if isinstance(x, CodeText):
                return "`" + html.escape(x.text).replace("|", "&#124;") + "`"
            return html.escape(value(x)).replace("|", "&#124;").replace("\n", "<br>")
        def htmlcell(x):
            if isinstance(x, FileLink):
                return '<a href="' + html.escape(x.href(), quote=True) + '">' + html.escape(x.path) + '</a>'
            if isinstance(x, CodeText):
                return "<code>" + html.escape(x.text) + "</code>"
            return html.escape(value(x))
        self.md.extend(["| " + " | ".join(columns) + " |", "| " + " | ".join("---" for _ in columns) + " |"])
        self.html.append('<div class="scroll"><table><thead><tr>' + "".join('<th scope="col">' + html.escape(c) + "</th>" for c in columns) + "</tr></thead><tbody>")
        for row in rows:
            self.md.append("| " + " | ".join(mdcell(x) for x in row) + " |")
            self.html.append("<tr>" + "".join("<td>" + htmlcell(x) + "</td>" for x in row) + "</tr>")
        self.md.append("")
        self.html.append("</tbody></table></div>")


class ReviewBook:
    def __init__(self, root, output):
        self.root, self.output = Path(root).resolve(), Path(output).resolve()
        self.catalog, self.items, self.sections = {}, [], []
        self.spec = read_json(self.root / "evaluation/ai_spec_v1.json")
        self.base = read_json(self.root / "evaluation/spec_v1.json")
        self.gold = read_json(self.root / "tests/fixtures/golden/expected.json")
        self.dev = read_json(self.root / "tests/fixtures/development/manifest.json")
        self.acceptance = read_json(self.root / "tests/fixtures/phase1c/reference_v1.json")
        self.mapping = {c["case_id"]: c for c in self.spec["cases"] if c["task"] == "mapping"}
        self.explanations = {c["case_id"]: c for c in self.spec["cases"] if c["task"] == "explanation"}
        self.base_cases = {c["case_id"]: c for c in self.base["cases"]}
        self.offline = read_json(self.root / "tests/fixtures/ai_offline/reference_v1.json")
        self.dictionary = (self.root / "docs/DATA_DICTIONARY.md").read_text(encoding="utf-8").splitlines()
        self.golden_headers = {}
        self.m03 = m03_evidence(self.root)

    def guidance(self, case):
        if case["case_id"] == "M03":
            return ("Expected model abstention is unchanged. A human financial resolution requires the explicit source chain in section 00, verified literal claim records/column positions, and explicit reviewer approval. Current source-chain status: " + self.m03["verification_status"] + ".")
        if case["case_id"] == "M04":
            return ("Undocumented Date has no established source definition. Frozen expected canonical_field=null and ambiguous=false remain unchanged. False is not a valid-mapping flag. Loss-date mapping and complete processing remain blocked until verified source evidence and explicit review establish it. " + SEMANTIC_LIMITATION)
        if case["case_id"] == "M06":
            return M06_NOTE
        if case["case_id"] == "M07":
            return M07_NOTE
        return case["description"]

    def corrections_evidence(self):
        doc = Document("0. Corrected evidence chain and review terminology - version 3")
        doc.prose("This packet supersedes D37 for review presentation only and corrects M03 columns 5-8 to the Claims definitions. D37 is retained unchanged. Frozen labels, responses, scores and existing decisions are unchanged. Every new proposed decision is `pending`; the API halt remains in force.")
        doc.heading("Ambiguity, unknown meaning and out-of-schema fields", "ambiguity-terminology")
        doc.table(["Term", "Version-1 interpretation / limits"], TERMINOLOGY)
        doc.prose("`ambiguous=false` does not establish a mapping: `canonical_field` can still be `null`. Unresolved = null target OR ambiguous. Established = non-null target AND not ambiguous.")
        doc.text(SEMANTIC_LIMITATION)
        contract = self.source("docs/AI_CONTRACTS.md", "mapping response/review v1", "unchanged contract")
        spec = self.source("evaluation/AI_SPECIFICATION_v1.md", "M03-M07 cases and scoring", "unchanged versioned evaluation specification")
        doc.table(["Versioned source", "SHA-256"], [[FileLink(x["path"]), x["file_sha256"]] for x in (contract, spec)])
        doc.heading("M03: accepted source to exact staged workbook", "m03-evidence-chain")
        proof = self.m03
        doc.prose("Source verification status: `" + proof["verification_status"] + "`. This is evidence verification, not mapping approval. Matching aggregate totals are not sufficient proof and are not used by these checks. Financial resolution requires verified source evidence plus explicit reviewer approval.")
        if proof["verification_status"] != "verified":
            doc.code({"unverified_resolution": True, "errors": proof["errors"]})
        if "original" in proof:
            doc.prose("Accepted reference version: `" + proof["reference_version"] + "`. Golden worksheet: `Claims`. The staged worksheet is `Claims Export`; workbook bytes differ because the export changes headers and sheet name. Only the stated literal cell/type/position preservation is certified, not byte-identical workbook formatting.")
            identities = [proof["accepted_reference_json"], proof["accepted_reference_document"], proof["definitions_document"], proof["acceptance_record"], proof["staged_manifest"]]
            doc.table(["Accepted/reference evidence", "SHA-256"], [[FileLink(x["path"]), x["file_sha256"]] for x in identities])
            doc.heading("Existing acceptance record - not a new approval")
            doc.code(proof["acceptance_record"]["exact_excerpt"])
            doc.code({"scope": proof["reference_scope"], "source_checks": proof["source_checks"], "model_expected_abstention_unchanged": proof["model_expected_abstention"]})
            doc.code({"staged_manifest_record": proof["staged_manifest_record"], "pinned_staged_workbook_sha256": proof["staged_manifest_pinned_sha256"]})
            doc.table(["Column", "Original header", "Staged header", "Proposed human-resolved field", "Original type", "Original definition", "Owner decision"],
                [[c["column"], CodeText(c["original_header"]), c["staged_header"], CodeText(c["proposed_human_resolved_field"]),
                  proof["column_definitions"].get(c["original_header"], {}).get("type", "unverified"), proof["column_definitions"].get(c["original_header"], {}).get("definition", "definition unverified"), "pending"] for c in proof["column_chain"]])
            doc.prose("Workbook money cells below are in CAD units; reference totals elsewhere are integer CAD cents. For example, raw workbook `100` CAD equals `10000` cents. The proof compares literal values and types, without totals or conversions.")
            original = proof["original"]
            doc.prose("Golden Claims SHA-256: `" + original["file_sha256"] + "`.")
            doc.table(["Original Excel row"] + original["headers"], [[r["physical_row"]] + r["values"] for r in original["records"]])
            for copy in proof["staged_copies"]:
                staged, verification = copy["workbook"], copy["verification"]
                doc.heading("Exact staged copy: " + copy["packet"])
                doc.table(["Workbook", "Worksheet", "SHA-256"], [[FileLink(staged["path"]), staged["worksheet"], staged["file_sha256"]]])
                doc.table(["Staged Excel row"] + staged["headers"], [[r["physical_row"]] + r["values"] for r in staged["records"]])
                doc.table(["Row", "Original claim", "Staged claim", "All 11 values/types/positions equal", "Original row hash", "Staged row hash"],
                    [[r["physical_row"], r["original_claim_id"], r["staged_claim_id"], r["all_values_types_positions_equal"], r["original_row_sha256"], r["staged_row_sha256"]] for r in verification["row_checks"]])
                doc.code({k: v for k, v in verification.items() if k != "row_checks"})
                self.source(staged["path"], "M03 full row-by-row preservation proof", "human-only evidence")
            doc.prose("The exact reviewed request remains header/schema-only. `Balance A` and `Balance B` still have expected established target `null` and expected ambiguity `true`. These human-only layout answers and record values are not added to any model input.")
            doc.code({"source_schema_sha256": proof["source_schema_sha256"], "human_layout_not_model_input": proof["human_layout_not_model_input"], "financial_resolution_approved": False})
        doc.heading("M07: mapping does not validate individual cells", "m07-blank-controls")
        doc.text(M07_NOTE)
        path = self.root / "runs/phase5bc-remaining-D30/workbooks/M07/Controls.xlsx"
        book = load_workbook(path, read_only=True, data_only=True, keep_links=False)
        try:
            rows = list(book["Controls Export"].iter_rows(values_only=True))
        finally:
            book.close()
        doc.table(["Excel row", "Metric", "Basis", "Control amount", "Expected count", "Applicable requirement; no zero default"],
            [[i, row[3], row[4], control_cell_label(row[6], row[3] not in ("policy_term_count", "claim_count")),
              control_cell_label(row[7], row[3] in ("policy_term_count", "claim_count")),
              "count required; amount must be blank" if row[3] in ("policy_term_count", "claim_count") else "amount required; count must be blank"] for i, row in enumerate(rows[1:], 2)])
        doc.text("These are the retained cell values. A blank required value, incorrect metric/basis, scope, currency or applicable valuation remains invalid even when the column mapping is correct; no new cell validation or approval is asserted by this table.")
        self.source(path, "Controls Export rows 2-7", "literal conditional blank examples")
        doc.heading("M06: complete processing remains blocked", "m06-processing-block")
        doc.text(M06_NOTE)
        doc.prose("Unchanged expected unmapped columns: `8` and `10`. Unchanged expected required field without an established source: `earned_premium`. A correct abstention is not a complete processing mapping.")
        self.sections.append(("00_CORRECTIONS_EVIDENCE.md", doc))

    def source(self, path, pointer="", role="independent evidence"):
        path = Path(path)
        if not path.is_absolute():
            path = self.root / path
        path = path.resolve()
        key = str(path)
        if key not in self.catalog:
            data = path.read_bytes()
            info = {"path": key, "file_sha256": "sha256:" + sha256(data).hexdigest(), "bytes": len(data)}
            if path.suffix == ".json":
                obj = read_json(path)
                info["json_sha256"] = digest(obj)
                if isinstance(obj, dict):
                    for name in ("version", "manifest_version", "kind", "reference_id", "specification_id", "prepared_on"):
                        if name in obj:
                            info[name] = obj[name]
            self.catalog[key] = info
        return {"path": key, "pointer": pointer, "evidence_role": role, "file_sha256": self.catalog[key]["file_sha256"]}

    def add(self, item_id, category, title, payload, *, recorded="pending", existing_evidence=None, route=None):
        item = {"item_id": item_id, "category": category, "title": title,
                "reviewed_value_sha256": digest(payload), "reviewed_value": payload,
                "recorded_decision": recorded, "proposed_decision": "pending",
                "existing_decision_evidence": existing_evidence or [], "recording_route": route or {"type": "hash_bound_reference_item"}}
        self.items.append(item)
        return item

    def decision(self, doc, item):
        if item["recorded_decision"] != "pending":
            doc.text("Already recorded: " + item["recorded_decision"] + ". No repeat review is requested for this exact item.")
        else:
            doc.text("Your decision: pending. Reply " + item["item_id"] + " approve / reject / pending, with any rationale or explicit field changes.")
        doc.text("Exact reviewed-value digest: " + item["reviewed_value_sha256"])

    def dictionary_evidence(self, fields, *, claims=False):
        result = []
        definitions = claims_column_definitions(self.dictionary) if claims else {}
        for field in fields:
            if claims:
                line = definitions[field]["line"]
            else:
                line = next((i for i, text in enumerate(self.dictionary, 1) if "|" in text and field in text), None)
            result.append(self.source("docs/DATA_DICTIONARY.md", ("Claims workbook, " if claims else "") + "line " + str(line) + ": " + field))
        return result

    def m03_definition(self, case, column):
        if case["case_id"] == "M03" and column in (5, 6, 7, 8):
            field = case["expected"][column-1]["canonical_field"]
            return self.m03["column_definitions"][field]
        return None

    def mapping_evidence(self, case, column):
        header = case["headers"][column["source_column"] - 1]
        fields = [column["canonical_field"]] if column["canonical_field"] else []
        cid, number = case["case_id"], column["source_column"]
        special = {("M03", 9): ["paid_loss_to_date", "case_reserve"], ("M03", 10): ["paid_loss_to_date", "case_reserve"],
                   ("M04", 3): ["loss_date"], ("M05", 9): ["paid_loss_to_date"], ("M05", 12): ["paid_loss_to_date"], ("M06", 8): ["earned_premium"]}
        fields = fields or special.get((cid, number), [])
        evidence = self.dictionary_evidence(fields, claims=cid == "M03")
        for old in self.offline["cases"]:
            if old["role"] == case["role"]:
                for i, definition in enumerate(old["columns"]):
                    if definition[0] == header:
                        evidence.append(self.source("tests/fixtures/ai_offline/reference_v1.json",
                            "$.cases[case_id=" + old["case_id"] + "].columns[" + str(i) + "]; earlier source-definition candidate, not an approved oracle"))
        role = case["role"]
        golden_path = self.root / "tests/fixtures/golden" / (role + ".xlsx")
        if role not in self.golden_headers:
            golden = load_workbook(golden_path, read_only=True, data_only=True, keep_links=False)
            try:
                self.golden_headers[role] = [c.value for c in next(golden[role].iter_rows())]
            finally:
                golden.close()
        original = self.golden_headers[role][number-1] if number <= len(self.golden_headers[role]) else "no original column at this position"
        evidence.append(self.source(golden_path, role + "!row 1, column " + str(number) + ": " + str(original) +
            "; orientation/source-layout evidence only, not authority to infer a missing or incompatible renamed definition", "independent pre-model golden source header"))
        workbook = self.root / "runs/phase5bc-remaining-D30/workbooks" / cid / (case["role"] + ".xlsx")
        evidence.append(self.source(workbook, case["worksheet"] + "!row 1, column " + str(number), "literal submitted source header"))
        reason = "Literal header '" + header + "' and the explicit workbook role are checked against the dictionary; no actual model output supplies this expectation. " + self.guidance(case)
        if cid == "M03" and number in (9, 10):
            reason += " The golden extract layout supports a separate HUMAN resolution only; it is not part of the model's header-only input. An ambiguous tentative target is not an established mapping."
        if cid in ("M04", "M05", "M06"):
            reason += " Fixture construction position does not supply an authoritative missing source definition or justify choosing between competing financial fields."
        if cid in ("M02", "M03", "M07"):
            evidence.append(self.source("runs/phase5bc-remaining-D30/source_layout_review_D31.json", "source layout and original golden headers; relevant case if present", "human-only source-layout evidence"))
        return reason, evidence

    def mapping_references(self):
        doc = Document("1. All 72 candidate mapping labels")
        doc.text("These are independent-review candidates, not approved references. Null means no established target, not a zero amount. For M03, a tentative non-null target with ambiguous=true is still withheld; the candidate target below is the established/unambiguous target. Existing M02 mapping approval does not approve these expected ambiguity labels.")
        for cid, case in self.mapping.items():
            doc.heading(cid + " — " + case["role"] + " / " + case["worksheet"])
            doc.text(self.guidance(case))
            for column in case["expected"]:
                number = column["source_column"]
                item_id = "REF-" + cid + "-C" + str(number).zfill(2)
                reason, evidence = self.mapping_evidence(case, column)
                payload = {"case_id": cid, "source_column": number, "source_header": case["headers"][number-1],
                    "expected_target": column["canonical_field"], "expected_ambiguity": column["ambiguous"],
                    "independent_rationale": reason, "evidence": evidence,
                    "candidate": self.source("evaluation/ai_spec_v1.json", "$.cases[case_id=" + cid + "].expected[column=" + str(number) + "]", "candidate under review")}
                definition = self.m03_definition(case, number)
                if definition:
                    payload["claims_source_definition"] = definition
                item = self.add(item_id, "mapping_reference", cid + " column " + str(number) + ": " + payload["source_header"], payload)
                doc.heading(item_id, item_id)
                doc.table(["Column", "Source header", "Expected established target", "Expected ambiguity"], [[number, payload["source_header"], CodeText("null" if payload["expected_target"] is None else payload["expected_target"]), CodeText(json.dumps(payload["expected_ambiguity"]))]])
                if definition:
                    doc.table(["Claims source definition", "Type", "Required", "Dictionary location"], [[definition["definition"], definition["type"], definition["required"], "Claims workbook, line " + str(definition["line"])]])
                doc.text(reason)
                doc.table(["Independent/source evidence path", "Exact location / qualification"], [[e["path"], e["pointer"]] for e in evidence])
                self.decision(doc, item)
        self.sections.append(("01_MAPPING_REFERENCES.md", doc))

    def workbook_rows(self, directory):
        books = []
        for role in ("Policies", "Claims", "Controls"):
            path = directory / (role + ".xlsx")
            book = load_workbook(path, read_only=True, data_only=True, keep_links=False)
            try:
                sheet = book[role]
                rows = list(sheet.iter_rows(values_only=True))
                normalized = [[v.isoformat() if isinstance(v, (date, datetime)) else v for v in row] for row in rows]
                books.append({"role": role, "source": self.source(path, role + "!all literal rows", "independent input values; not a model result"),
                              "headers": normalized[0], "rows": normalized[1:]})
            finally:
                book.close()
        return books

    def explanation_reference_payload(self, case):
        original = self.base_cases[case["reference_case"]]
        directory = self.root / "tests/fixtures" / original["data_directory"]
        books = self.workbook_rows(directory)
        if case["reference_case"] == "golden" or case["reference_case"].startswith("B"):
            independent = self.gold
            inventory = {"policy_term_keys": independent["policy_term_keys"], "claim_ids": list(independent["claim_links"]),
                         "independently_specified_claim_links": independent["claim_links"],
                         "qualification": "Golden independently specified identities; for development cases compare the prescribed edits and submitted rows below. No independently supplied runtime inventory is asserted for B cases."}
            evidence = [self.source("tests/fixtures/golden/REFERENCE.md"), self.source("tests/fixtures/golden/expected.json")]
            changes = []
            if case["reference_case"].startswith("B"):
                change_case = next(c for c in self.dev["cases"] if c["case_id"] == case["reference_case"])
                changes = change_case["changes"]
                evidence += [self.source("tests/fixtures/development/manifest.json", "$.cases[case_id=" + case["reference_case"] + "]"), self.source("tests/fixtures/development/README.md")]
        else:
            change_case = next(c for c in self.acceptance["acceptance_cases"] if c["case_id"] == case["reference_case"])
            inventory = self.acceptance["acceptance_expected_inventory"]
            changes = change_case["changes"]
            evidence = [self.source("tests/fixtures/phase1c/REFERENCE_v1.md"), self.source("tests/fixtures/phase1c/reference_v1.json", "$.acceptance_source; $.acceptance_expected_inventory; $.acceptance_cases[case_id=" + case["reference_case"] + "]")]
        identifiers = {}
        for book in books[:2]:
            fields = ["policy_id", "term_id"] if book["role"] == "Policies" else ["claim_id", "policy_id"]
            identifiers[book["role"]] = [{"physical_row": i, **{f: row[book["headers"].index(f)] for f in fields}} for i, row in enumerate(book["rows"], 2)]
        return {"case_id": case["case_id"], "reference_case": case["reference_case"],
            "expected_scope": {"portfolio": original["portfolio"], "evaluation_scope": self.base["scope"]},
            "expected_financial": case["expected_financial"], "expected_populations": case["expected_populations"],
            "expected_dataset_status": original["expected"]["dataset_status"],
            "expected_validation_exit": original["expected"]["exit_code"],
            "independently_specified_baseline_inventory": inventory, "submitted_identifiers_by_physical_row": identifiers,
            "prescribed_source_changes": changes, "independent_evidence": evidence, "source_workbooks": books,
            "candidate": self.source("evaluation/ai_spec_v1.json", "$.cases[case_id=" + case["case_id"] + "]", "candidate under review"),
            "crosswalk_review_separate": True}

    def explanation_references(self):
        doc = Document("2. All eight explanation-reference cases")
        doc.text("Money is integer CAD cents. Null verified amounts/counts are unknown, not zero; diagnostic subtotals are not verified totals. Submitted identifiers are source observations, not proof of completeness. Original Phase 1C preparation metadata is historical: D15 accepted the five baseline reference cases, but the AI expectations and finding crosswalks remain separate pending reviews.")
        for cid, case in self.explanations.items():
            payload = self.explanation_reference_payload(case)
            item = self.add("REF-" + cid, "explanation_reference", cid + " / " + case["reference_case"], payload)
            doc.heading(item["item_id"] + " — source " + case["reference_case"], item["item_id"])
            doc.table(["Metric", "Basis", "Currency", "Control cents", "Verified cents", "Variance cents", "Status", "Diagnostic subtotal cents"],
                [[metric] + [v.get(k) for k in ("basis", "currency", "control_cents", "verified_cents", "variance_cents", "status", "diagnostic_subtotal_cents")] for metric, v in case["expected_financial"].items()])
            doc.table(["Population", "Basis", "Physical / active", "Observed distinct", "Control count", "Verified count", "Variance", "Status", "Identifier status", "Missing IDs", "Unexpected IDs"],
                [[metric, v["basis"], [v["input_physical_rows"], v["active_physical_rows"]], v["observed_distinct_count"], v["control_count"], v["verified_count"], v["variance"], v["status"], v["identifier_status"], v["missing_ids"], v["unexpected_ids"]] for metric, v in case["expected_populations"].items()])
            doc.text("Dataset status: " + payload["expected_dataset_status"] + "; expected validation exit: " + str(payload["expected_validation_exit"]) + ". This is not dataset-release approval.")
            doc.code({"expected_scope": payload["expected_scope"]})
            doc.heading("Independent identities and exact prescribed edits")
            doc.code({k: payload[k] for k in ("independently_specified_baseline_inventory", "submitted_identifiers_by_physical_row", "prescribed_source_changes")})
            doc.table(["Independent reference path", "Location"], [[e["path"], e["pointer"]] for e in payload["independent_evidence"]])
            for book in payload["source_workbooks"]:
                doc.heading(book["role"] + " independent literal source rows")
                doc.text(book["source"]["path"] + " — " + book["source"]["file_sha256"])
                doc.table(["Physical row"] + list(book["headers"]), [[i] + row for i, row in enumerate(book["rows"], 2)])
            self.decision(doc, item)
        self.sections.append(("02_EXPLANATION_REFERENCES.md", doc))

    def findings(self):
        doc = Document("3. All 26 candidate finding crosswalk labels")
        doc.text("Each physical source finding and downstream dependency is a separate candidate label. Stage/severity/rule attribution requires independent review; passing the application or matching model output is not proof. Inventory-only missing/unexpected-ID events have no physical row: stored row 0 is not Excel row zero. Related actual source rows are listed separately.")
        for cid, case in self.explanations.items():
            independent = self.explanation_reference_payload(case)
            for index, finding in enumerate(case["expected_findings"], 1):
                item_id = "XW-" + cid + "-" + str(index).zfill(2)
                rationale = finding["mapping_reason"]
                if finding["stage"] == "downstream":
                    rationale += " This is a consequence of unresolved primary completeness/eligibility or source-amount evidence; do not treat it as a second independent physical input error. Check the independent case edits, population inventory and dictionary propagation rules."
                else:
                    rationale += " Check the direct source fact or independent comparison, rather than attributing this label from the model's prose."
                payload = {"case_id": cid, "reference_case": case["reference_case"], **finding,
                    "review_rationale": rationale, "independent_sources": independent["independent_evidence"],
                    "source_workbooks": [b["source"] for b in independent["source_workbooks"]],
                    "dictionary": self.dictionary_evidence([finding["rule_id"]]),
                    "candidate": self.source("evaluation/ai_spec_v1.json", "$.cases[case_id=" + cid + "].expected_findings[" + str(index-1) + "]", "candidate under review")}
                item = self.add(item_id, "finding_crosswalk", cid + " " + finding["rule_id"] + " " + value(finding["record"]), payload)
                doc.heading(item_id, item_id)
                location = (finding["role"] + " / " + finding["worksheet"] + " / row " + str(finding["row"]) + " / " + finding["field"]) if finding["row"] else "No physical row: independent inventory comparison, " + finding["field"]
                doc.table(["Rule", "Severity", "Source location", "Record", "Primary/downstream"], [[finding["rule_id"], finding["severity"], location, finding["record"], finding["stage"]]])
                doc.text(rationale)
                doc.code({"related_source_records": finding["related_records"]})
                doc.table(["Source evidence path", "Specific location"], [[e["path"], e["pointer"]] for e in payload["independent_sources"] + payload["source_workbooks"] + payload["dictionary"]])
                self.decision(doc, item)
        self.sections.append(("03_FINDING_CROSSWALK.md", doc))

    def existing_review(self, folder, draft, response, packet, request, entry):
        if (folder / "review/review_outcome.json").exists():
            outcome = read_json(folder / "review/review_outcome.json")
            if outcome.get("status") == "recorded":
                submitted = read_json(folder / "review/submitted_review.json")
                review_metadata(submitted["review"])
                if (submitted["draft"] != draft or submitted["review"]["draft_sha256"] != digest(draft) or
                        submitted["review"]["decision"] != outcome["decision"]):
                    raise ValueError("Existing owner review does not bind the exact retained draft.")
                files = [self.source(folder / "review/review_outcome.json", role="existing owner decision"),
                         self.source(folder / "review/submitted_review.json", role="existing exact reviewed draft and owner choices")]
                if (folder / "review/approved_mapping.json").exists():
                    approved = read_json(folder / "review/approved_mapping.json")
                    if (approved["draft"] != draft or approved["review"] != submitted["review"] or
                            approved["approval_sha256"] != digest({k: v for k, v in approved.items() if k != "approval_sha256"})):
                        raise ValueError("Existing mapping approval differs from its reviewed version.")
                    files.append(self.source(folder / "review/approved_mapping.json", role="existing approved mapping"))
                return outcome["decision"], files
        if (folder / "failure_review.json").exists():
            review = read_json(folder / "failure_review.json")
            review_metadata(review)
            if (review["decision"] != "reject" or review.get("choices") not in (None, []) or
                    review["response_sha256"] != digest(response) or review["packet_sha256"] != digest(packet) or
                    review["request_sha256"] != digest(request) or review["wire_sha256"] != entry["wire_sha256"]):
                raise ValueError("Existing failure rejection differs from the exact retained response.")
            return review["decision"], [self.source(folder / "failure_review.json", role="existing owner rejection of exact failed response")]
        return "pending", []

    def actuals(self):
        mappings, explanations = [], []
        for packet_name in PACKETS:
            directory = self.root / "runs" / packet_name
            packet = read_json(directory / "packet_manifest.json")
            results = read_json(directory / "phase5_results.json")
            self.source(directory / "packet_manifest.json", role="exact original packet")
            for entry in packet["entries"]:
                folder = directory / "responses" / (entry["case_id"] + "-" + str(entry["repetition"]))
                for attempt_dir in sorted((folder / "provider").glob("attempt-*")):
                    raw_envelope = attempt_dir / "provider_response.json"
                    if not raw_envelope.exists():
                        continue
                    number = int(attempt_dir.name.split("-")[-1])
                    draft_path = folder / "draft/draft.json"
                    draft = read_json(draft_path) if draft_path.exists() else None
                    if draft:
                        validate_draft(draft)
                    if (attempt_dir / "raw_mapping_response.json").exists():
                        response = read_json(attempt_dir / "raw_mapping_response.json")
                    elif (attempt_dir / "response_text.txt").exists():
                        response = json.loads((attempt_dir / "response_text.txt").read_text(encoding="utf-8"))
                    else:
                        response = draft["response"] if draft else None
                    score = next((x.get("score") for x in results["cases"] if x["case_id"] == entry["case_id"] and x["repetition"] == entry["repetition"]), None)
                    request = read_json(directory / entry["request_path"])
                    context = read_json(attempt_dir / "response_context.json")
                    if (request["request_id"] != entry["request_id"] or
                            digest(read_json(attempt_dir / "outbound.json")) != entry["wire_sha256"] or
                            context["wire_sha256"] != entry["wire_sha256"] or context["model"] != packet["model"] or
                            draft is not None and draft["request"] != request):
                        raise ValueError("Actual response provenance differs from its original authorized request.")
                    binding_path = attempt_dir / "normalization_binding.json"
                    if binding_path.exists():
                        binding = read_json(binding_path)
                        if (binding["request_sha256"] != digest(request) or binding["raw_response_sha256"] != digest(response) or
                                draft is None or binding["normalized_response_sha256"] != digest(draft["response"])):
                            raise ValueError("Retained raw and normalized response bindings do not match.")
                    status, old = self.existing_review(folder, draft, response, packet, request, entry)
                    metadata = {"packet": self.source(directory / "packet_manifest.json"), "packet_sha256": digest(packet),
                        "protocol": packet.get("mapping_response_format", "array_v1"), "attempt": number,
                        "case_id": entry["case_id"], "repetition": entry["repetition"], "task": entry["task"],
                        "request": request, "request_file": self.source(directory / entry["request_path"]),
                        "original_model_response": response, "response_json_sha256": digest(response),
                        "original_response_file": self.source(attempt_dir / ("raw_mapping_response.json" if (attempt_dir / "raw_mapping_response.json").exists() else "response_text.txt")),
                        "provider_envelope": self.source(raw_envelope), "outbound": self.source(attempt_dir / "outbound.json"),
                        "wire_sha256": entry["wire_sha256"], "raw_usage": read_json(raw_envelope).get("usage"),
                        "draft": draft, "draft_file": self.source(draft_path) if draft else None,
                        "score": score, "score_report": self.source(directory / "phase5_results.json", "$.cases[" + entry["case_id"] + "/" + str(entry["repetition"]) + "].score"),
                        "failure": read_json(folder / "failure.json") if (folder / "failure.json").exists() else None,
                        "existing_decision": status, "existing_decision_evidence": old, "response_directory": str(folder)}
                    (mappings if entry["task"] == "mapping" else explanations).append(metadata)
        return sorted(mappings, key=lambda x: x["attempt"]), sorted(explanations, key=lambda x: x["attempt"])

    def actual_mappings(self, actuals):
        doc = Document("4. Every actual mapping response and separate proposed reviewer resolution")
        doc.text("Original model targets, flags, evidence and inventories below are untouched. A non-null ambiguous target is tentative. Derived v3 inventories are application normalization, not fields returned by the model. Proposed resolutions are separate, pending human decisions; no failed response is repaired. Approve an eligible mapping row means approve the displayed proposed choices after source review. M04/M05/M06 cannot be approved as the displayed incomplete/unresolved mapping; they need additional explicit source evidence and complete choices. No mapping approval approves a reference or releases a dataset.")
        for actual in actuals:
            case = self.mapping[actual["case_id"]]
            raw = actual["original_model_response"]
            suggestions = raw.get("suggestions", {})
            suggestions = list(suggestions.values()) if isinstance(suggestions, dict) else suggestions
            by_column = {x["source_column"]: x for x in suggestions}
            proposed, rows = [], []
            for expected in case["expected"]:
                column = expected["source_column"]
                observed = by_column.get(column)
                target = expected["canonical_field"]
                reason, evidence = self.mapping_evidence(case, expected)
                if case["case_id"] == "M03" and column in (9, 10):
                    verified = getattr(self, "m03", {}).get("verification_status") == "verified"
                    target = ("paid_loss_to_date" if column == 9 else "case_reserve") if verified else None
                    reason = ("Verified D13 golden-source to staged-source chain in section 00, all four records and exact positions, supports this HUMAN proposal; explicit reviewer approval is still required. This is not a new model suggestion." if verified else
                              "UNVERIFIED: necessary source chain is not verified. No established human financial resolution is proposed or approved.")
                proposed.append({"source_column": column, "source_name": case["headers"][column-1], "proposed_reviewer_target": target,
                                 "rationale": reason, "source_evidence": evidence, "decision": "pending"})
                definition = self.m03_definition(case, column)
                if definition:
                    proposed[-1]["claims_source_definition"] = definition
                rows.append([column, case["headers"][column-1], CodeText("null" if observed and observed["canonical_field"] is None else observed["canonical_field"]) if observed else "NO EXPLICIT SUGGESTION",
                    CodeText(json.dumps(observed["ambiguous"])) if observed else "not returned", observed.get("alternatives", []) if observed else [],
                    observed.get("confidence") if observed else "not returned", observed.get("evidence", []) if observed else [], CodeText("null" if target is None else target), "pending"])
            good = bool(actual["draft"] and actual["draft"]["response_valid"] and not actual["failure"])
            blocking = case["case_id"] in ("M04", "M05", "M06") or not good
            if case["case_id"] == "M03" and getattr(self, "m03", {}).get("verification_status") != "verified":
                blocking = True
            workbook = self.root / "runs/phase5bc-packet/workbooks" / case["case_id"] / (case["role"] + ".xlsx")
            payload = {**actual, "proposed_reviewer_resolutions": proposed, "approval_currently_eligible": not blocking,
                "source_workbook": self.source(workbook, case["worksheet"], "source schema for existing mapping-review command"),
                "source_schema_sha256": actual["request"]["schema_sha256"], "proposals_are_not_decisions": True}
            route = {"type": "mapping-review" if actual["draft"] else "exact_failed_response_rejection_only",
                     "draft_dir": str(Path(actual["response_directory"]) / "draft"), "workbook": str(workbook), "sheet": case["worksheet"],
                     "approval_eligible": not blocking, "note": "Use existing mapping-review command for a real draft; never manufacture a repaired draft for a pre-draft failure."}
            item = self.add("MAP-A" + str(actual["attempt"]).zfill(3), "actual_mapping", case["case_id"] + " repetition " + str(actual["repetition"]) + " / attempt " + str(actual["attempt"]),
                            payload, recorded=actual["existing_decision"], existing_evidence=actual["existing_decision_evidence"], route=route)
            doc.heading(item["item_id"] + " — " + item["title"], item["item_id"])
            doc.text("Protocol: " + actual["protocol"] + "; original response version: " + str(raw.get("version")) + "; mapping version: " + str(raw.get("mapping_version")) + "; contract-usable: " + str(good) + "; approval of proposed mapping currently eligible: " + str(not blocking))
            doc.text("Existing approval of M02 pilot A006 is sufficient for its approved processing mapping; optional reviews of A008/A009 do not repeat or replace that decision." if case["case_id"] == "M02" else self.guidance(case))
            doc.table(["Column", "Literal source header", "ORIGINAL model target", "ORIGINAL ambiguity", "ORIGINAL alternatives", "ORIGINAL confidence", "ORIGINAL evidence", "PROPOSED reviewer target", "Proposal status"], rows)
            if case["case_id"] == "M03":
                doc.table(["Column", "Claims source definition", "Dictionary location", "Proposed choice status"],
                    [[p["source_column"], p["claims_source_definition"]["definition"], "Claims workbook, line " + str(p["claims_source_definition"]["line"]), "pending"] for p in proposed if "claims_source_definition" in p])
            doc.code({"original_model_inventory_fields": {k: raw[k] if k in raw else "NOT PART OF THIS MODEL RESPONSE FORMAT" for k in ("unmapped_columns", "unmapped_fields")},
                "retained_normalized_inventories": {k: actual["draft"]["response"].get(k) for k in ("unmapped_columns", "unmapped_fields")} if actual["draft"] else "NO USABLE NORMALIZED DRAFT",
                "retained_score": actual["score"], "failure": actual["failure"], "issues": actual["draft"]["issues"] if actual["draft"] else []})
            doc.table(["Exact evidence", "Path", "Hash"], [[k, actual[k]["path"], actual[k]["file_sha256"]] for k in ("original_response_file", "provider_envelope", "outbound", "request_file")] +
                      ([["draft", actual["draft_file"]["path"], actual["draft_file"]["file_sha256"]]] if actual["draft_file"] else []))
            doc.text("Original response canonical digest: " + actual["response_json_sha256"] + "; source schema: " + actual["request"]["schema_sha256"])
            doc.code({"human_only_proposed_resolutions_and_independent_evidence": proposed})
            self.decision(doc, item)
        self.sections.append(("04_ACTUAL_MAPPINGS.md", doc))

    def actual_explanations(self, actuals):
        doc = Document("5. Every actual explanation and repetition beside deterministic evidence")
        doc.text("Full actual prose is reproduced as untrusted text, not instructions. Claims and their exact deterministic fact values are beside each response. Software flags and candidate-reference scores are shown without certifying free prose. Approve means you explicitly reviewed full text and factual consistency; the existing explanation-review command still rejects unsupported/inconsistent claims. No later mapped-dataset narrative is included.")
        doc.text("Unit check: 45,000 CAD cents equals CAD 450.00, not CAD 45,000. Some actual prose uses cent-valued inputs as dollar amounts. Compare units explicitly; preserve the original text and warnings rather than silently correcting them.")
        for actual in actuals:
            response, request = actual["original_model_response"], actual["request"]
            facts = {f["evidence_id"]: f for f in request["facts"]}
            run_directory = self.root / "runs/phase5bc-packet/cases" / actual["case_id"] / "deterministic/run"
            evidence_files = []
            for name, expected_hash in request["artifact_sha256"].items():
                evidence = self.source(run_directory / name, role="retained deterministic evidence, not an independent oracle")
                if evidence["file_sha256"] != "sha256:" + expected_hash:
                    raise ValueError("Deterministic evidence differs from the exact explanation input.")
                evidence_files.append(evidence)
            payload = {**actual, "deterministic_evidence_files": evidence_files, "full_prose": response["draft_text"],
                       "candidate_reference_item": "REF-" + actual["case_id"], "full_text_review_pending": True}
            item = self.add("EXP-A" + str(actual["attempt"]).zfill(3), "actual_explanation", actual["case_id"] + " repetition " + str(actual["repetition"]) + " / attempt " + str(actual["attempt"]), payload,
                recorded=actual["existing_decision"], existing_evidence=actual["existing_decision_evidence"],
                route={"type": "explanation-review", "draft_dir": str(Path(actual["response_directory"]) / "draft"), "run_dir": str(run_directory),
                       "requires_explicit_full_text_and_facts_review": True})
            doc.heading(item["item_id"] + " — " + item["title"], item["item_id"])
            doc.text("Original response version: " + str(response["version"]) + "; retained draft version: " + str(actual["draft"]["version"]) + "; exact original response digest: " + actual["response_json_sha256"])
            doc.heading("Original actual explanation — full text")
            doc.code(response["draft_text"])
            doc.heading("Returned claims beside their submitted deterministic evidence")
            doc.table(["Evidence ID", "Field", "Actual model claim", "Deterministic value", "Matches exactly", "Source locations"],
                [[c["evidence_id"], c["field"], c["value"], facts.get(c["evidence_id"], {}).get("values", {}).get(c["field"], "ABSENT"),
                  type(c["value"]) is type(facts.get(c["evidence_id"], {}).get("values", {}).get(c["field"])) and c["value"] == facts.get(c["evidence_id"], {}).get("values", {}).get(c["field"]),
                  facts.get(c["evidence_id"], {}).get("sources", [])] for c in response["claims"]])
            doc.heading("All submitted facts, including facts omitted from the model response")
            doc.table(["Evidence ID", "Kind", "Deterministic facts", "Source provenance"], [[f["evidence_id"], f["kind"], f["values"], f["sources"]] for f in request["facts"]])
            doc.code({"retained_score": actual["score"], "software_issues": actual["draft"]["issues"] if actual["draft"] else [],
                      "evidence_sha256": request["evidence_sha256"], "request_artifact_hashes": request["artifact_sha256"]})
            doc.table(["Exact file path", "Hash"], [[e["path"], e["file_sha256"]] for e in evidence_files + [actual["draft_file"], actual["original_response_file"], actual["request_file"]]])
            self.decision(doc, item)
        obtained = {(a["case_id"], a["repetition"]) for a in actuals}
        missing = [(c, n, "No model output; no actual explanation to approve/reject") for c in self.explanations for n in range(1, 4 if c in self.spec["repeat_cases"] else 2) if (c, n) not in obtained]
        doc.heading("Unsubmitted repetitions — not fabricated or available for model-output review")
        doc.table(["Case", "Repetition", "Availability"], missing)
        self.sections.append(("05_ACTUAL_EXPLANATIONS.md", doc))

    def m03_review_choices(self):
        doc = Document("8. Corrected M03 reference labels beside MAP-A011 approval choices")
        actual = next(i for i in self.items if i["item_id"] == "MAP-A011")
        proposals = {p["source_column"]: p for p in actual["reviewed_value"]["proposed_reviewer_resolutions"]}
        raw = actual["reviewed_value"]["original_model_response"]["suggestions"]
        suggestions = raw.values() if isinstance(raw, dict) else raw
        observed = {p["source_column"]: p for p in suggestions}
        doc.prose("Reference-label approval and workbook-mapping approval are separate decisions. All rows below remain `pending`. The original model suggestions/ambiguity flags are untouched; ambiguous tentative financial targets remain unresolved. Only verified source evidence plus explicit owner approval can establish a processing mapping.")
        rows = []
        for item in self.items:
            if not item["item_id"].startswith("REF-M03-C"):
                continue
            ref = item["reviewed_value"]
            n, target = ref["source_column"], ref["expected_target"]
            definition = self.m03["column_definitions"][self.m03["original"]["headers"][n-1]]
            model, proposal = observed[n], proposals[n]
            rows.append([item["item_id"], n, ref["source_header"], definition["definition"],
                "Claims workbook, line " + str(definition["line"]), CodeText("null" if target is None else target),
                CodeText(json.dumps(ref["expected_ambiguity"])), CodeText("null" if model["canonical_field"] is None else model["canonical_field"]),
                CodeText(json.dumps(model["ambiguous"])), CodeText(proposal["proposed_reviewer_target"]), "pending"])
        doc.table(["Reference item ID", "Column", "Source header", "Exact Claims definition", "Dictionary location", "Expected AI established target", "Expected AI ambiguity", "Original A011 model suggestion", "Original A011 ambiguity", "Proposed MAP-A011 human choice", "Decision"], rows)
        doc.prose("`MAP-A011 approve` would approve the eleven displayed proposed human choices for this exact retained pilot draft/source schema. It does not approve the independent expected labels or revise the model score. `REF-M03-C01` through `REF-M03-C11` address the separate reference expectations. No decision is inferred from this packet.")
        doc.code({"MAP-A011_reviewed_value_sha256": actual["reviewed_value_sha256"],
            "source_schema_sha256": actual["reviewed_value"]["source_schema_sha256"],
            "original_draft_file": actual["reviewed_value"]["draft_file"],
            "reference_items": {i["item_id"]: i["reviewed_value_sha256"] for i in self.items if i["item_id"].startswith("REF-M03-C")}})
        self.sections.append(("08_M03_REFERENCE_AND_MAPPING_CHOICES.md", doc))

    def finish(self):
        counts = Counter(i["category"] for i in self.items)
        expected = {"mapping_reference": 72, "explanation_reference": 8, "finding_crosswalk": 26, "actual_mapping": 12, "actual_explanation": 6}
        if dict(counts) != expected or len({i["item_id"] for i in self.items}) != 124:
            raise ValueError("Review coverage differs from the retained Phase 5 evidence; inspect instead of inventing items.")
        decisions = Document("6. Existing decisions and remaining review boundaries")
        completed = [i for i in self.items if i["recorded_decision"] != "pending"]
        decisions.table(["Item", "Existing owner decision", "Evidence paths", "New review needed"],
            [[i["item_id"], i["recorded_decision"], [e["path"] for e in i["existing_decision_evidence"]], False] for i in completed])
        decisions.text("A005: original incomplete M02 rejected. A006: exact revised M02 pilot approved. A010: original inconsistent M03 rejected without approving either financial mapping. Those decisions are carried forward, not re-created or extended to other drafts. Original scores and the M02 ambiguity false positive remain unchanged.")
        decisions.text("D15 accepted the five Phase 1C baseline reference cases on 2026-12-21. Historical pending wording in their preparation JSON is not a new request to approve those originals. The new AI expected labels/crosswalks are a separate review. No independent AI-reference or actual-explanation approval is currently recorded. Phase 4 finding-mapping, owner-held blind evaluation, D16/D18 eligibility and dataset-release gates remain separate pending decisions.")
        decision_source = self.source("docs/DECISION_LOG.md", "D15, D16, D18, D28, D30, D32 and current offline review scope", "existing owner decisions, not new approvals")
        decisions.text("Historical decision source: " + decision_source["path"] + " — " + decision_source["file_sha256"])
        decisions.table(["Group", "Item count", "New proposed decision"], [[k, v, "pending"] for k, v in expected.items()])
        decisions.text("There are 124 indexed items, including three completed decisions and 121 pending items. A mapping-reference approval is not a workbook-mapping approval; a finding-crosswalk approval does not by itself close the wider Phase 4 gate. Approval of expected facts is not approval of generated prose. A future aggregate reference gate must not be inferred from partial approvals.")
        self.sections.append(("06_EXISTING_DECISIONS.md", decisions))
        sheet = Document("Decision table — reply by item ID; do not edit JSON")
        sheet.text("Use approve, reject or pending in your reply, e.g. REF-M01-C01 approve; REF-E01 pending; MAP-A011 approve proposed resolution; EXP-A016 reject — reason. Completed rows need no repeat decision. For a mapping, approve refers to the separately displayed proposed reviewer choices and requires source evidence; unresolved/incomplete mappings cannot be approved as-is. For an explanation, approve includes explicit full-text and fact review. You may give alternative field choices in plain language. No proposed decision has been recorded.")
        sheet.table(["Item ID", "Category", "What is reviewed", "Existing recorded decision", "Your proposed decision"],
            [[i["item_id"], i["category"], i["title"], i["recorded_decision"], "pending" if i["recorded_decision"] == "pending" else "completed — no repeat review"] for i in self.items])
        self.sections.append(("DECISIONS.md", sheet))
        changes = Document("7. Corrections, local formatting observations and pending attachment check")
        previous = read_json(self.root / "runs/phase5-human-review-D37/M03_EVIDENCE_CHAIN.json")
        changes.prose("D38 v3 corrects the D37 M03 definition lookup and citations only. D37 is preserved. The lookup now reads the Claims field table without overwriting shared names from Controls or citing Policies. Expected labels, model responses, scores, workbook data, item IDs and recorded decisions are unchanged.")
        changes.table(["Column / field", "D37 definition (incorrect role)", "D37 requirement", "D38 Claims definition", "D38 requirement", "Exact Claims location"],
            [[str(n) + " / " + self.m03["original"]["headers"][n-1],
              previous["column_definitions"][self.m03["original"]["headers"][n-1]]["definition"],
              previous["column_definitions"][self.m03["original"]["headers"][n-1]]["required"],
              self.m03["column_definitions"][self.m03["original"]["headers"][n-1]]["definition"],
              self.m03["column_definitions"][self.m03["original"]["headers"][n-1]]["required"],
              "Claims workbook, line " + str(self.m03["column_definitions"][self.m03["original"]["headers"][n-1]]["line"])] for n in (5, 6, 7, 8)])
        changes.table(["Review finding", "Previous presentation", "Corrected v2 presentation"], [
            ["M03 evidence", "Standalone layout assertion and source pointers", "D13 acceptance, reference/hash identities, definitions, all four full original/staged records and typed row/position verification; approval still pending"],
            ["Ambiguity", "False could be mistaken for a valid mapping", "Competing / unknown / out-of-schema distinctions; null/false is permitted; M04's frozen null/false and historical scores unchanged"],
            ["M07 blanks", "Conditionally blank was underspecified", "Metric/basis/applicable requirements; never convert blanks to zero; distinguish column meaning from cell validity"],
            ["M06 consequence", "Budget mismatch stated without full processing consequence", "Required earned_premium source remains unestablished; complete processing blocked; unmapped columns/instructions unchanged"],
            ["Formatting", "Repository guide contained literal question marks in separators/placeholders; some generated identifiers/paths were plain text", "Selective syntax repair, semantic headings/tables, safe inline code, local source links, standalone embedded evidence and identical HTML export"],
        ])
        changes.text("Observed local facts do not establish where damage in an unavailable export originated. The attachment named Pasted markdown(20261227-164050).md was not supplied to this workspace. Its comparison is pending; its location and damage origin are not guessed.")
        changes.table(["Check needing the missing attachment", "Status"], [
            ["Compare actual attachment bytes/Unicode and literal source-header text", "pending: copy not supplied"],
            ["Compare heading markers, table pipes, code fences/inline backticks and link syntax with the source versions", "pending: copy not supplied"],
            ["Determine whether any additional flattening, escaping or rendering damage exists in that attachment", "pending: copy not supplied; no origin conclusion"],
        ])
        changes.prose("The replacement `" + EXPORT_NAME + "` contains the same bytes as `REVIEW.html`. The complete `STANDALONE_REVIEW.md` is also supplied. All decision evidence is present in the packet body; source links and snapshots supplement it rather than substitute for the M03 proof or case evidence.")
        self.sections.append(("07_CORRECTIONS_AND_PENDING_CHECKS.md", changes))
        self.m03_review_choices()
        manifest = {"version": 1, "pack_version": VERSION, "classification": "offline_human_review_preparation",
            "prepared_at": datetime.now(timezone.utc).isoformat(), "counts": dict(counts), "total_items": len(self.items),
            "existing_completed_decisions": len(completed), "pending_items": len(self.items)-len(completed),
            "new_recorded_decisions": [], "API_calls": 0, "items": self.items, "source_catalog": self.catalog,
            "phase5_complete": False, "API_resume_authorized": False,
            "project_ledger_attempts": len(read_json(self.root / "runs/phase5-shared-budget/budget.json")["attempts"]),
            "budget_halt": self.source("runs/phase5-shared-budget/budget_halt.json", role="unchanged persistent API halt"),
            "budget_baseline": self.source("runs/phase5-shared-budget/budget_controls.json", role="unchanged financial controls"),
            "ledger": self.source("runs/phase5-shared-budget/budget.json", role="unchanged spending ledger"),
            "M03_evidence_chain": self.m03,
            "previous_pack": self.source("runs/phase5-human-review-D37/PACK_BINDING.json", role="previous review packet retained unchanged"),
            "corrected_reference_guide": self.source("docs/AI_REFERENCE_REVIEW_GUIDE.md", role="corrected human-review guide, not a reference revision"),
            "missing_attachment": {"name": "Pasted markdown(20261227-164050).md", "comparison_status": "pending_local_copy_not_supplied", "damage_origin": "not_determined"},
            "recording_rule": "Wait for the owner's actual decisions; generate review inputs on their behalf and use existing mapping-review/explanation-review commands. References/crosswalks need exact per-item evidence records; no existing per-label reference CLI or partial-to-global approval is assumed."}
        manifest["source_catalog"] = self.catalog
        self.snapshot_sources()
        index = Document("Exact source paths, versions and hashes")
        index.table(["Original absolute source path", "Frozen reviewed snapshot path", "Version / reference", "File SHA-256", "Canonical JSON SHA-256"],
            [[FileLink(p), FileLink(info["snapshot_path"], snapshot=True), {k: info[k] for k in ("version", "manifest_version", "reference_id", "specification_id", "prepared_on") if k in info},
              info["file_sha256"], info.get("json_sha256", "not a JSON document")] for p, info in sorted(self.catalog.items())])
        self.sections.append(("SOURCE_INDEX.md", index))
        self.verify_sources()
        write_json(self.output / "review_items.json", manifest)
        self.render(manifest)
        return manifest

    def verify_sources(self):
        for path, info in self.catalog.items():
            if "sha256:" + sha256(Path(path).read_bytes()).hexdigest() != info["file_sha256"]:
                raise ValueError("Source changed during review preparation; do not mix reviewed versions.")

    def snapshot_sources(self):
        directory = self.output / "SOURCE_SNAPSHOTS"
        directory.mkdir()
        for path, info in self.catalog.items():
            data = Path(path).read_bytes()
            if "sha256:" + sha256(data).hexdigest() != info["file_sha256"]:
                raise ValueError("Source changed before its reviewed snapshot was frozen.")
            target = directory / (info["file_sha256"].removeprefix("sha256:") + Path(path).suffix)
            if not target.exists():
                with target.open("xb") as handle:
                    handle.write(data)
            elif target.read_bytes() != data:
                raise ValueError("Snapshot identity collision; stop without replacing evidence.")
            info["snapshot_path"] = str(target.resolve())

    def render(self, manifest):
        for filename, doc in self.sections:
            (self.output / filename).write_text("\n".join(doc.md), encoding="utf-8")
        with (self.output / "DECISIONS.tsv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream, delimiter="\t")
            writer.writerow(["item_id", "category", "label", "existing_decision", "your_decision", "your_rationale"])
            for item in self.items:
                # Labels are prefixed by trusted case/item identifiers, preventing spreadsheet formulas.
                writer.writerow([item["item_id"], item["category"], item["item_id"] + ": " + item["title"], item["recorded_decision"],
                                 "pending" if item["recorded_decision"] == "pending" else "completed", ""])
        nav = "<nav>" + " ".join('<a href="#section-' + str(n) + '">' + html.escape(filename.removesuffix('.md')) + '</a>' for n, (filename, _) in enumerate(self.sections, 1)) + "</nav>"
        body = []
        for n, (filename, doc) in enumerate(self.sections, 1):
            section = "\n".join(doc.html).replace("<h2", "<h3").replace("</h2>", "</h3>").replace("<h1>", "<h2>").replace("</h1>", "</h2>")
            body.append('<section id="section-' + str(n) + '">' + section + "</section>")
        rows = []
        for item in self.items:
            pending = item["recorded_decision"] == "pending"
            select = ('<select data-review="' + item["item_id"] + '" aria-label="Decision for ' + item["item_id"] + '"><option value="pending">pending</option><option value="approve">approve</option><option value="reject">reject</option></select>') if pending else html.escape(item["recorded_decision"] + " — already recorded")
            rows.append('<tr><td><a href="#' + item["item_id"] + '">' + item["item_id"] + '</a></td><td>' + html.escape(item["title"]) + '</td><td>' + select + '</td><td><input data-rationale="' + item["item_id"] + '" aria-label="Rationale or field changes for ' + item["item_id"] + '"' + (" disabled" if not pending else "") + '></td></tr>')
        controls = '<h2>Decision worksheet</h2><p>Selections are unrecorded drafts in this browser tab only. Copy the text and send your actual decisions in this conversation. Nothing calls an API, submits a review or changes project evidence. Existing completed decisions are locked here to avoid duplicate review.</p><button id="export">Prepare my decision text</button><textarea id="decision-text" rows="10" aria-label="Plain decision text"></textarea><table><tr><th scope="col">Item</th><th scope="col">Review</th><th scope="col">Your draft decision</th><th scope="col">Rationale / explicit field changes</th></tr>' + "".join(rows) + '</table>'
        js = r"""document.getElementById('export').addEventListener('click',function(){const lines=[];document.querySelectorAll('select[data-review]').forEach(function(s){if(s.value!=='pending'){const id=s.dataset.review;const r=document.querySelector('input[data-rationale="'+id+'"]').value;lines.push(id+'\t'+s.value+'\t'+r);}});document.getElementById('decision-text').value=lines.length?lines.join('\n'):'No approve/reject decisions selected. Pending items remain pending.';});"""
        style = "body{font:16px/1.5 system-ui;max-width:1600px;margin:30px auto;padding:16px;color:#14202a}nav{position:sticky;top:0;background:#eef3f8;padding:12px;z-index:2}nav a{margin-right:12px}table{border-collapse:collapse;width:100%;font-size:14px;margin:12px 0}td,th{border:1px solid #aebdca;padding:8px;vertical-align:top;text-align:left;overflow-wrap:anywhere}th{background:#eef3f8}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f4f6f8;padding:12px}.scroll{overflow:auto}section{margin-top:40px}textarea{display:block;width:98%;margin:12px 0}input{max-width:250px}h2{scroll-margin-top:80px}@media print{nav,button,select,input,textarea{display:none}section{break-before:page}}"
        csp = '<meta http-equiv="Content-Security-Policy" content="default-src &#39;none&#39;; style-src &#39;unsafe-inline&#39;; script-src &#39;unsafe-inline&#39;; connect-src &#39;none&#39;; base-uri &#39;none&#39;; form-action &#39;none&#39;">'
        document = '<!doctype html><html lang="en"><meta charset="utf-8">' + csp + '<title>Phase 5 consolidated human review D38 v3</title><style>' + style + '</style><h1>Phase 5 consolidated human review</h1><p>' + VERSION + ' — 72 mapping labels, 8 explanation references, 26 crosswalk labels, 12 actual mapping responses, 6 actual explanations. Three prior decisions are retained; all new decisions remain pending. References precede model outputs to support independent checking.</p>' + nav + "".join(body) + controls + '<script>' + js + '</script></html>'
        (self.output / "REVIEW.html").write_text(document, encoding="utf-8")
        (self.output / EXPORT_NAME).write_bytes((self.output / "REVIEW.html").read_bytes())
        (self.output / "STANDALONE_REVIEW.md").write_text("# Complete standalone Phase 5 review packet v3\n\n" + "\n\n".join("\n".join(doc.md) for _, doc in self.sections), encoding="utf-8")
        if getattr(self, "m03", None):
            write_json(self.output / "M03_EVIDENCE_CHAIN.json", self.m03)
        (self.output / "REVIEW.md").write_text("# Consolidated Phase 5 human-review pack\n\nOpen [REVIEW.html](REVIEW.html) for the complete local review book and optional decision selectors, or use the Markdown sections below. No network or API call is involved.\n\n" + "\n".join("- [" + name + "](" + name + ")" for name, _ in self.sections) + "\n\nReply in this conversation with item IDs and approve/reject/pending. You do not need to hand-edit JSON. Only your actual decisions will be recorded later, against this pack's exact values and source hashes. No new decision is recorded by opening this pack or selecting a provisional browser option. API execution remains halted.\n", encoding="utf-8")
        (self.output / "RECORDING_GUIDE.md").write_text("""# Recording after actual owner decisions

No command is run by preparing this pack. The owner can reply using item IDs and plain-language decisions, rationales and field choices, or paste the HTML worksheet's text. No JSON editing is required.

PACK_BINDING.json fixes the reviewed item values and rendered book. SOURCE_INDEX.md links each live source to its frozen byte-identical SOURCE_SNAPSHOTS copy, with file/canonical hashes and versions. Before recording, verify the pack binding, relevant item digest and exact draft/schema/expected-reference hashes. Later appended decision logs or regenerated summary reports do not erase the frozen reviewed version. If a draft, schema or expected value actually changed, explain the difference rather than applying an old approval to new contents.

For actual mapping drafts, the assistant will generate the existing review-template input with the exact draft/schema/mapping version and only explicitly approved choices, then invoke `.venv-ai/Scripts/python.exe -m src.actucheck.ai_cli mapping-review --draft-dir ... --review-file ... --workbook ... --sheet ... --output-dir ...`. The existing strict command may reject an incomplete/ambiguous/duplicate financial mapping; no failed draft will be repaired to force approval.

For actual explanations, the assistant will generate the exact review input and invoke the existing `explanation-review --draft-dir ... --review-file ... --run-dir ... --output-dir ...` command. Approval requires explicit full-text/factual review and passes the existing deterministic-evidence check. Software-flagged unsupported prose cannot be silently accepted.

Pre-draft failed responses have no valid mapping-review draft. A real rejection is bound to the retained packet/request/wire/raw-response hashes using the existing failed-response review record/validator; never create a normalized draft merely to get an approval command to run.

The project currently has no existing per-label reference/crosswalk review CLI. Those item decisions must be preserved as explicit, hash-bound per-item owner evidence; do not pretend the mapping/explanation command approves a reference. No aggregate reference_review.json approval or Phase 4 gate change follows from partial item decisions. The assistant will prepare the necessary local records, never ask the owner to edit JSON, and only use commands appropriate to the review type.

Pending means no approve/reject decision. Completed historical reviews stay intact. If a requested approval is blocked by a strict safeguard, retain the owner's actual instruction separately and explain the missing evidence; do not misrecord it as an approved mapping or dataset release. Existing API authorizations and the financial halt are unaffected.
""", encoding="utf-8")
        files = {p.name: "sha256:" + sha256(p.read_bytes()).hexdigest() for p in self.output.iterdir() if p.is_file()}
        self.verify_sources()
        write_json(self.output / "PACK_BINDING.json", {"version": 1, "pack_version": VERSION,
            "review_items_sha256": digest(manifest), "files": files,
            "source_snapshots": {info["snapshot_path"]: info["file_sha256"] for info in self.catalog.values()}, "new_owner_decisions": []})


def prepare_human_review(root, output):
    output = Path(output)
    if output.exists():
        raise ValueError("Use a fresh review-pack directory; do not overwrite owner review work.")
    output.mkdir(parents=True)
    book = ReviewBook(root, output)
    book.corrections_evidence()
    book.mapping_references()
    book.explanation_references()
    book.findings()
    mappings, explanations = book.actuals()
    book.actual_mappings(mappings)
    book.actual_explanations(explanations)
    return book.finish()
