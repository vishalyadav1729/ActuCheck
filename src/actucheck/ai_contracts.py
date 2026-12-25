"""Version 1 local AI contracts. No provider SDK, network client or execution tools."""

import json
import math
from hashlib import sha256
from pathlib import Path
from typing import Protocol

from .approvals import check_review, invalid_constant, unique_object


CONTRACT_VERSION = 1
MAX_DOCUMENT_BYTES = 2_000_000


def digest(value):
    return "sha256:" + sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                                         separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def read_json(path):
    return parse_json(Path(path).read_bytes())


def parse_json(contents):
    if len(contents) > MAX_DOCUMENT_BYTES:
        raise ValueError("The local AI document exceeds the 2 MB limit.")
    return json.loads(contents.decode("utf-8-sig"), object_pairs_hook=unique_object,
                      parse_constant=invalid_constant)


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(value, ensure_ascii=True, indent=2, allow_nan=False) + "\n")


def fields(value, names):
    if not isinstance(value, dict) or set(value) != set(names.split()):
        raise ValueError("Unexpected or missing fields in the versioned AI document.")


def text(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 20_000:
        raise ValueError("Use nonblank text of at most 20000 characters.")


def envelope(value, kind, names):
    fields(value, "version kind " + names)
    if type(value["version"]) is not int or value["version"] != CONTRACT_VERSION or value["kind"] != kind:
        raise ValueError("Unknown AI document kind or version.")


def seal_request(payload):
    return {**payload, "request_id": digest(payload)}


def validate_request_id(request):
    if request["request_id"] != digest({k: v for k, v in request.items() if k != "request_id"}):
        raise ValueError("The request content differs from its request_id.")


def review_metadata(review):
    check_review(review)
    if review["decision"] not in ("approve", "reject"):
        raise ValueError("An explicit approve or reject decision is required.")


class LocalResponseProvider(Protocol):
    """Future adapters must return data only. Phase 5A has no live implementation."""

    def respond(self, request: dict) -> tuple[dict, dict]: ...


class FileResponseDouble:
    """Explicit offline test double; returns a submitted file without AI inference."""

    def __init__(self, path):
        self.path = Path(path)

    def respond(self, request):
        return read_json(self.path), {"provider": "offline_test_double", "model": "file-response-v1",
                                      "execution_mode": "offline_workflow_test", "live_ai_quality": "not_evaluated"}


def validate_metadata(metadata):
    allowed = {"provider", "model", "execution_mode", "live_ai_quality", "provider_request_id", "usage",
               "prompt_version", "generation_settings", "latency_ms", "cost_nano_usd", "cost_kind", "input_token_estimate"}
    if not isinstance(metadata, dict) or set(metadata) - allowed:
        raise ValueError("Unknown model metadata fields.")
    for name, value in metadata.items():
        if name == "usage":
            fields(value, "input_tokens output_tokens")
            if any(type(count) is not int or count < 0 for count in value.values()):
                raise ValueError("Token usage must be nonnegative integers.")
        elif name in ("latency_ms", "cost_nano_usd", "input_token_estimate"):
            if type(value) is not int or value < 0:
                raise ValueError("Timing, cost and estimated token counts must be nonnegative integers.")
        elif name == "generation_settings":
            fields(value, "max_output_tokens reasoning_effort store background sdk_retries manual_retries timeout_seconds")
            if any(type(value[k]) is not int or value[k] < 0 for k in ("max_output_tokens", "sdk_retries", "manual_retries", "timeout_seconds")):
                raise ValueError("Invalid generation limits.")
            if type(value["store"]) is not bool or type(value["background"]) is not bool:
                raise ValueError("Invalid generation storage settings.")
            text(value["reasoning_effort"])
        else:
            text(value)


def scalar_equal(left, right):
    return type(left) is type(right) and left == right


def confidence(value):
    if value is not None and (type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1):
        raise ValueError("Confidence is null or an uncalibrated number from zero to one.")


