"""Reviewed column-keyed mapping format, selected only by exact packet authorization.

The D28 wire format is preserved exactly. Original v1 requests stay unchanged.
"""

from copy import deepcopy

from src.actucheck.ai_contracts import fields
from src.actucheck.ai_mapping import validate_request, validate_response
from src.actucheck.provider_formats import obj, response_schema, wire_request


CANDIDATE_PROMPT_VERSION = "actucheck-mapping-by-column-v2-candidate"
CANDIDATE_MAPPING_VERSION = "mapping-by-column-v2-candidate"
CANDIDATE_INSTRUCTIONS = (
    " Mapping response protocol v2: suggestions is an object with every required column_N key. "
    "Return exactly one complete suggestion under each key, including unmapped extras. "
    "Echo its fixed source_column and source_name. Always include canonical_field: use explicit null "
    "when unmapped; never omit the suggestion or the field. Listing a column in unmapped_columns "
    "does not replace its suggestion. Preserve uncertainty and the existing ambiguity/unmapped rules."
)


def candidate_schema(request):
    validate_request(request)
    schema = deepcopy(response_schema(request))
    properties = schema["properties"]
    item = properties["suggestions"]["items"]
    columns = {}
    for column in request["source_schema"]["columns"]:
        fixed = deepcopy(item)
        # Replace nodes: the v1 schema reuses string/integer node objects, so
        # mutating one in place could also constrain evidence or other fields.
        fixed["properties"]["source_column"] = {"type": "integer", "enum": [column["column"]]}
        fixed["properties"]["source_name"] = {"type": "string", "enum": [column["name"]]}
        columns["column_" + str(column["column"])] = fixed
    properties["version"]["enum"] = [2]
    properties["kind"]["enum"] = ["mapping_response_by_column"]
    properties["mapping_version"]["enum"] = [CANDIDATE_MAPPING_VERSION]
    properties["suggestions"] = obj(columns)
    return schema


def candidate_wire_request(request):
    wire = deepcopy(wire_request(request))
    wire["instructions"] += CANDIDATE_INSTRUCTIONS
    wire["text"]["format"]["name"] = "mapping_response_by_column_v2_candidate"
    wire["text"]["format"]["schema"] = candidate_schema(request)
    return wire


def normalize_candidate_response(request, response):
    """Reformat a complete response, then apply the unchanged strict v1 validator.

    Never add missing entries, choose a field, infer a null or create approvals.
    """
    validate_request(request)
    fields(response, "version kind request_id schema_sha256 mapping_version suggestions unmapped_columns unmapped_fields")
    if (type(response["version"]) is not int or response["version"] != 2 or
            response["kind"] != "mapping_response_by_column" or
            response["mapping_version"] != CANDIDATE_MAPPING_VERSION):
        raise ValueError("Unknown candidate mapping response format.")
    columns = request["source_schema"]["columns"]
    keys = ["column_" + str(item["column"]) for item in columns]
    if not isinstance(response["suggestions"], dict) or set(response["suggestions"]) != set(keys):
        raise ValueError("Every exact source column needs one explicit suggestion.")
    suggestions = []
    for key, column in zip(keys, columns):
        item = response["suggestions"][key]
        if not isinstance(item, dict) or item.get("source_column") != column["column"] or item.get("source_name") != column["name"]:
            raise ValueError("Candidate suggestion identity differs from its required column key.")
        suggestions.append(deepcopy(item))
    normalized = {**deepcopy(response), "version": 1, "kind": "mapping_response", "suggestions": suggestions}
    validate_response(request, normalized)
    return normalized
