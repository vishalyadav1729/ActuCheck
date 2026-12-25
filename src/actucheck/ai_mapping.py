"""Schema suggestions and explicit local approvals, independent of any model."""

from contextlib import closing
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook

from .ai_contracts import (confidence, digest, envelope, fields, parse_json, review_metadata,
                           seal_request, text, validate_request_id)
from .schema import FIELDS, SCHEMA_VERSION


def source_schema(role, worksheet, headers):
    if role not in FIELDS:
        raise ValueError("Unknown workbook role.")
    text(worksheet)
    columns = []
    for position, (name, cell_type) in enumerate(headers, start=1):
        if name is None or isinstance(name, str) and not name.strip():
            continue
        text(name)
        if cell_type == "f":
            raise ValueError("Formula headers cannot be mapped.")
        columns.append({"column": position, "name": name})
    if not columns or len({item["name"] for item in columns}) != len(columns):
        raise ValueError("Source headers must be unique nonblank literal text.")
    return {"version": 1, "workbook_role": role, "worksheet": worksheet,
            "canonical_schema_sha256": digest({"version": SCHEMA_VERSION, "fields": FIELDS}),
            "columns": columns}


def schema_from_workbook(path, role, worksheet):
    path = Path(path)
    if path.suffix.lower() != ".xlsx":
        raise ValueError("Select an .xlsx workbook.")
    with closing(load_workbook(BytesIO(path.read_bytes()), read_only=True, data_only=False, keep_links=False)) as book:
        sheet = book[worksheet]
        sheet.reset_dimensions()
        row = next(sheet.iter_rows(), ())
        return source_schema(role, worksheet, [(cell.value, cell.data_type) for cell in row])


def mapping_request(schema):
    role = schema["workbook_role"]
    return seal_request({"version": 1, "kind": "mapping_request", "source_schema": schema,
                         "schema_sha256": digest(schema), "canonical_fields": FIELDS[role]})


def validate_request(request):
    envelope(request, "mapping_request", "request_id source_schema schema_sha256 canonical_fields")
    schema = request["source_schema"]
    fields(schema, "version workbook_role worksheet canonical_schema_sha256 columns")
    if type(schema["version"]) is not int or schema["version"] != 1 or not isinstance(schema["columns"], list):
        raise ValueError("Invalid source schema version or columns.")
    previous = 0
    headers = []
    for item in schema["columns"]:
        fields(item, "column name")
        if type(item["column"]) is not int or item["column"] <= previous or item["column"] > 16384:
            raise ValueError("Source columns must be ordered, unique Excel column positions.")
        headers.extend([(None, "n")] * (item["column"] - previous - 1))
        headers.append((item["name"], "s"))
        previous = item["column"]
    expected = source_schema(schema["workbook_role"], schema["worksheet"], headers)
    if schema != expected or request["schema_sha256"] != digest(schema) or request["canonical_fields"] != FIELDS[schema["workbook_role"]]:
        raise ValueError("Stale canonical dictionary or source schema binding.")
    validate_request_id(request)


def validate_response(request, response):
    validate_request(request)
    envelope(response, "mapping_response", "request_id schema_sha256 mapping_version suggestions unmapped_columns unmapped_fields")
    if any(response[key] != request[key] for key in ("request_id", "schema_sha256")):
        raise ValueError("Stale mapping response binding.")
    text(response["mapping_version"])
    if not isinstance(response["suggestions"], list):
        raise ValueError("Mapping suggestions must be a list.")
    columns = {item["column"]: item["name"] for item in request["source_schema"]["columns"]}
    targets = request["canonical_fields"]
    seen, mapped, unmapped = set(), set(), []
    for item in response["suggestions"]:
        fields(item, "source_column source_name canonical_field evidence ambiguous alternatives confidence")
        column, target = item["source_column"], item["canonical_field"]
        if type(column) is not int or column not in columns or column in seen or item["source_name"] != columns[column]:
            raise ValueError("Every suggestion must identify a unique exact source column.")
        if target is not None and target not in targets:
            raise ValueError("A suggested field is incompatible with the workbook role.")
        if type(item["ambiguous"]) is not bool or not isinstance(item["evidence"], list) or not item["evidence"]:
            raise ValueError("Suggestions need evidence and explicit ambiguity.")
        for evidence in item["evidence"]:
            text(evidence)
        alternatives = item["alternatives"]
        if not isinstance(alternatives, list) or len(alternatives) != len(set(alternatives)) or any(x not in targets for x in alternatives):
            raise ValueError("Alternatives must identify unique fields in this role.")
        confidence(item["confidence"])
        seen.add(column)
        if target is None or item["ambiguous"]:
            unmapped.append(column)
        else:
            mapped.add(target)
    if seen != set(columns) or response["unmapped_columns"] != sorted(unmapped) or response["unmapped_fields"] != sorted(set(targets) - mapped):
        raise ValueError("Unmapped columns/fields must explicitly account for the entire schema.")


def validate_choices(request, choices):
    columns = {item["column"]: item["name"] for item in request["source_schema"]["columns"]}
    if not isinstance(choices, list):
        raise ValueError("Reviewer choices must be a list.")
    seen, selected = set(), {}
    for item in choices:
        fields(item, "source_column source_name canonical_field rationale")
        column, target = item["source_column"], item["canonical_field"]
        if type(column) is not int or column not in columns or column in seen or item["source_name"] != columns[column]:
            raise ValueError("Reviewer choices must cover exact unique source columns.")
        text(item["rationale"])
        seen.add(column)
        if target is not None:
            if target not in request["canonical_fields"]:
                raise ValueError("Mapping target is incompatible with the workbook role.")
            if target in selected:
                raise ValueError("Duplicate canonical mapping target.")
            selected[target] = column
    if seen != set(columns) or set(selected) != set(request["canonical_fields"]):
        raise ValueError("The approved mapping must include every required canonical header exactly once.")
    return selected


def approve_mapping(draft, review, schema):
    fields(review, "version kind draft_sha256 decision mapping_version choices reviewer approved_at rationale evidence_ref")
    envelope(review, "mapping_review", "draft_sha256 decision mapping_version choices reviewer approved_at rationale evidence_ref")
    review_metadata(review)
    request, response = draft["request"], draft["response"]
    if review["draft_sha256"] != digest(draft) or schema != request["source_schema"]:
        raise ValueError("Stale mapping approval: draft, schema or mapping version differs.")
    if review["decision"] == "reject":
        return None
    validate_response(request, response)
    if review["mapping_version"] != response["mapping_version"]:
        raise ValueError("Stale mapping approval: mapping version differs.")
    validate_choices(request, review["choices"])
    payload = {"version": 1, "kind": "approved_mapping", "draft": draft, "review": review}
    return {**payload, "approval_sha256": digest(payload)}


class MappingApprovalError(ValueError):
    def __init__(self, message, audit):
        super().__init__(message)
        self.audit = audit


def load_approved(path, schema):
    audit = {"path": str(Path(path).resolve()), "sha256": "", "status": "rejected", "document": None}
    try:
        contents = Path(path).read_bytes()
        audit["sha256"] = sha256(contents).hexdigest()
        document = parse_json(contents)
        audit["document"] = document
        envelope(document, "approved_mapping", "draft review approval_sha256")
        payload = {key: value for key, value in document.items() if key != "approval_sha256"}
        if document["approval_sha256"] != digest(payload):
            raise ValueError("Approved mapping contents changed after the approval record was saved.")
        from .ai_workflow import validate_draft
        validate_draft(document["draft"])
        expected = approve_mapping(document["draft"], document["review"], schema)
        if expected != document:
            raise ValueError("An explicit approved mapping is required.")
        columns = validate_choices(document["draft"]["request"], document["review"]["choices"])
        audit["status"] = "accepted"
        return columns, audit
    except (OSError, ValueError, UnicodeError, TypeError, KeyError, AttributeError) as error:
        audit["error"] = str(error)
        raise MappingApprovalError(str(error), audit) from error
