"""Reviewed v3 candidate: derive redundant inventories for future responses.

Selectable only by a new exact packet authorization. Never accepts or repairs retained v2 output.
The builder accepts only the existing header/dictionary request, not source rows,
reference answers, model results or reviewer layout evidence.
"""

from copy import deepcopy

from src.actucheck.ai_contracts import fields
from src.actucheck.ai_mapping import validate_request, validate_response
from src.actucheck.provider_mapping_v2 import candidate_schema, candidate_wire_request


PROPOSED_PROMPT_VERSION = "actucheck-mapping-derived-inventory-v3-candidate"
PROPOSED_MAPPING_VERSION = "mapping-by-column-v3-candidate"


def proposed_schema(request):
    schema = deepcopy(candidate_schema(request))
    properties = schema["properties"]
    properties["version"]["enum"] = [3]
    properties["kind"]["enum"] = ["mapping_response_by_column_v3"]
    properties["mapping_version"]["enum"] = [PROPOSED_MAPPING_VERSION]
    for name in ("unmapped_columns", "unmapped_fields"):
        del properties[name]
        schema["required"].remove(name)
    return schema


def proposed_wire_request(request):
    wire = deepcopy(candidate_wire_request(request))
    for obsolete in (
        "List unmapped_columns (null or ambiguous columns) and unmapped_fields (without an unambiguous target), sorted. ",
        "Listing a column in unmapped_columns does not replace its suggestion. ",
    ):
        if wire["instructions"].count(obsolete) != 1:
            raise ValueError("The reviewed base prompt changed; reassess this proposal.")
        wire["instructions"] = wire["instructions"].replace(obsolete, "", 1)
    wire["instructions"] = wire["instructions"].replace("Mapping response protocol v2:", "Mapping response protocol v3:", 1)
    wire["instructions"] += (
        " Return per-column suggestions only; do not return unmapped_columns or unmapped_fields. "
        "The application derives those inventories. A column is unresolved if canonical_field is null OR "
        "ambiguous is true. A canonical field is established only by a non-null, unambiguous suggestion. "
        "Uncertainty is valid: use explicit null with ambiguous=true and role-compatible alternatives "
        "when meanings compete. Do not guess financial meanings from column order. No mapping is approved by you."
    )
    wire["text"]["format"]["name"] = "mapping_response_by_column_v3_candidate"
    wire["text"]["format"]["schema"] = proposed_schema(request)
    return wire


def normalize_proposed_response(request, response):
    """Derive bookkeeping only for complete new-format input; never choose a target."""
    validate_request(request)
    fields(response, "version kind request_id schema_sha256 mapping_version suggestions")
    if (type(response["version"]) is not int or response["version"] != 3 or
            response["kind"] != "mapping_response_by_column_v3" or
            response["mapping_version"] != PROPOSED_MAPPING_VERSION):
        raise ValueError("Only new v3 proposal responses are accepted; retained v2 remains invalid.")
    columns = request["source_schema"]["columns"]
    keys = ["column_" + str(column["column"]) for column in columns]
    if not isinstance(response["suggestions"], dict) or set(response["suggestions"]) != set(keys):
        raise ValueError("Every exact source column requires one explicit suggestion.")
    suggestions, unresolved, established = [], [], set()
    for key, column in zip(keys, columns):
        item = response["suggestions"][key]
        fields(item, "source_column source_name canonical_field evidence ambiguous alternatives confidence")
        target = item["canonical_field"]
        if (type(item["source_column"]) is not int or item["source_column"] != column["column"] or
                item["source_name"] != column["name"] or type(item["ambiguous"]) is not bool or
                target is not None and target not in request["canonical_fields"]):
            raise ValueError("Invalid source identity, ambiguity flag or role-compatible target.")
        suggestions.append(deepcopy(item))
        if target is None or item["ambiguous"]:
            unresolved.append(column["column"])
        else:
            established.add(target)
    normalized = {**deepcopy(response), "version": 1, "kind": "mapping_response", "suggestions": suggestions,
                  "unmapped_columns": sorted(unresolved),
                  "unmapped_fields": sorted(set(request["canonical_fields"]) - established)}
    validate_response(request, normalized)  # Unchanged validation and later human approval remain mandatory.
    return normalized
