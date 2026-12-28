"""Offline evidence rendering and legacy review warnings; no API clients."""

from copy import deepcopy
from pathlib import Path
import json

import pytest

from evaluation.ai_human_review import Document, ReviewBook, FileLink, EXPORT_NAME
from src.actucheck.ai_contracts import digest, seal_request
from src.actucheck.ai_workflow import make_draft, validate_draft, review_template
from src.actucheck.ai_explanations import approve_explanation, check_response


def warned_draft():
    facts = [{"evidence_id": "run", "kind": "run", "values": {"currency": "CAD", "dataset_status": "provisional"}, "sources": []}]
    request = seal_request({"version": 1, "kind": "explanation_request", "dataset_version": "offline-warning-fixture",
        "artifact_sha256": {"evidence.json": "a" * 64}, "facts": facts, "evidence_sha256": digest(facts)})
    response = {"version": 1, "kind": "explanation_response", "request_id": request["request_id"],
        "evidence_sha256": request["evidence_sha256"], "draft_text": "Human review reports variance and CAD 45.",
        "evidence_refs": ["run"], "claims": [{"evidence_id": "run", "field": "currency", "value": "CAD"}]}
    return make_draft(request, response, {"provider": "offline_test_double"})


def test_legacy_warning_order_is_readable_without_modifying_retained_hash():
    legacy = warned_draft()
    legacy["issues"].reverse()
    before = deepcopy(legacy)
    before_hash = digest(legacy)
    validate_draft(legacy)
    assert legacy == before and digest(legacy) == before_hash
    facts = [x["detail"] for x in check_response(legacy["request"], legacy["response"]) if x["code"] == "AI_UNCITED_TEXT_FACT"]
    assert facts == ["review", "variance"]


@pytest.mark.parametrize("tamper", ["remove", "duplicate", "change_detail", "change_code", "change_prose"])
def test_order_fix_does_not_allow_changed_or_missing_warnings_or_text(tamper):
    draft = warned_draft()
    if tamper == "remove": draft["issues"].pop()
    elif tamper == "duplicate": draft["issues"].append(deepcopy(draft["issues"][0]))
    elif tamper == "change_detail": draft["issues"][0]["detail"] = "changed"
    elif tamper == "change_code": draft["issues"][0]["code"] = "AI_MAPPING_REVIEW"
    else: draft["response"]["draft_text"] = "No warning words."
    with pytest.raises(ValueError, match="Draft checks or contents differ"):
        validate_draft(draft)


def test_uncited_prose_still_cannot_be_approved_after_order_fix():
    draft = warned_draft()
    draft["issues"].reverse()
    review = {**review_template(draft), "decision": "approve", "reviewer": "Offline fixture only",
        "approved_at": "2026-12-27T00:00:00Z", "rationale": "Testing a rejected approval, no owner decision",
        "evidence_ref": "Offline software regression", "text_reviewed": True, "facts_reviewed": True}
    with pytest.raises(ValueError, match="Unsupported or inconsistent claims"):
        approve_explanation(draft, review, draft["request"])


def test_existing_review_command_can_record_only_an_explicit_fixture_rejection(tmp_path, monkeypatch):
    from src.actucheck import ai_cli
    draft = warned_draft()
    draft["issues"].reverse()
    directory = tmp_path / "draft"
    directory.mkdir()
    file = directory / "draft.json"
    file.write_text(json.dumps(draft))
    before = file.read_bytes()
    review = {**review_template(draft), "decision": "reject", "reviewer": "Offline fixture only",
        "approved_at": "2026-12-27T00:00:00Z", "rationale": "Explicit test rejection, not an owner decision",
        "evidence_ref": "Temporary local regression"}
    review_path = tmp_path / "review.json"
    review_path.write_text(json.dumps(review))
    monkeypatch.setattr(ai_cli.explanations, "explanation_request", lambda path: draft["request"])
    output = tmp_path / "decision"
    assert ai_cli.main(["explanation-review", "--draft-dir", str(directory), "--review-file", str(review_path),
        "--run-dir", str(tmp_path / "mocked-run"), "--output-dir", str(output)]) == 0
    assert json.loads((output / "review_outcome.json").read_text())["decision"] == "reject"
    assert file.read_bytes() == before


def test_source_hashes_fail_closed_if_evidence_changes_during_pack_build(tmp_path):
    book = ReviewBook.__new__(ReviewBook)
    book.root, book.catalog = tmp_path, {}
    file = tmp_path / "evidence.json"
    file.write_text(json.dumps({"version": 1}))
    source = book.source(file)
    book.verify_sources()
    file.write_text(json.dumps({"version": 2}))
    with pytest.raises(ValueError, match="Source changed"):
        book.verify_sources()
    assert book.catalog[str(file)]["file_sha256"] == source["file_sha256"]


def test_frozen_snapshot_keeps_exact_reviewed_bytes_after_live_source_changes(tmp_path):
    book = ReviewBook.__new__(ReviewBook)
    book.root, book.catalog, book.output = tmp_path, {}, tmp_path / "pack"
    book.output.mkdir()
    source = tmp_path / "source.json"
    original = b'{"version":1,"reviewed":true}'
    source.write_bytes(original)
    book.source(source)
    book.snapshot_sources()
    snapshot = Path(book.catalog[str(source)]["snapshot_path"])
    source.write_bytes(b'{"version":2}')
    assert snapshot.read_bytes() == original
    with pytest.raises(ValueError, match="Source changed"):
        book.verify_sources()


def test_offline_decision_widget_exports_text_without_python_escape_damage(tmp_path):
    book = ReviewBook.__new__(ReviewBook)
    book.output, book.catalog, book.items, book.sections = tmp_path, {}, [], []
    book.render({"version": 1, "items": []})
    result = (tmp_path / "REVIEW.html").read_text(encoding="utf-8")
    assert r"lines.join('\n')" in result
    assert "lines.join('\n')" not in result  # Literal newline inside a JS single-quoted string would be invalid.
    assert "fetch(" not in result and "XMLHttpRequest" not in result
    assert (tmp_path / "REVIEW.html").read_bytes() == (tmp_path / EXPORT_NAME).read_bytes()


def test_untrusted_headers_and_model_text_are_escaped_without_losing_literal_values():
    doc = Document("Offline XSS test")
    unsafe = '=UNTRUSTED() <script>unsafe()</script> | ```'
    doc.table(["Source header"], [[unsafe]])
    doc.code(unsafe)
    rendered = "\n".join(doc.html)
    assert "<script>unsafe()" not in rendered
    assert "&lt;script&gt;unsafe()&lt;/script&gt;" in rendered
    assert "=UNTRUSTED()" in rendered
    assert "&#124;" in "\n".join(doc.md)


def test_frozen_snapshot_links_remain_relative_in_exported_packet(tmp_path):
    doc = Document("Portable evidence")
    path = tmp_path / "SOURCE_SNAPSHOTS/abc.json"
    doc.table(["Frozen source"], [[FileLink(path, snapshot=True)]])
    assert 'href="SOURCE_SNAPSHOTS/abc.json"' in "\n".join(doc.html)
    assert "](<SOURCE_SNAPSHOTS/abc.json>)" in "\n".join(doc.md)


def test_existing_rejection_is_bound_to_exact_reviewed_draft(tmp_path):
    book = ReviewBook.__new__(ReviewBook)
    book.root, book.catalog = tmp_path, {}
    folder = tmp_path / "response"
    (folder / "review").mkdir(parents=True)
    draft = warned_draft()
    review = {**review_template(draft), "decision": "reject", "reviewer": "Offline fixture only",
        "approved_at": "2026-12-27T00:00:00Z", "rationale": "Explicit fixture rejection", "evidence_ref": "Offline regression"}
    submitted = {"draft": draft, "review": review}
    path = folder / "review/submitted_review.json"
    path.write_text(json.dumps(submitted))
    (folder / "review/review_outcome.json").write_text(json.dumps({"status": "recorded", "decision": "reject"}))
    assert book.existing_review(folder, draft, draft["response"], {}, draft["request"], {})[0] == "reject"
    submitted["review"]["draft_sha256"] = "stale"
    path.write_text(json.dumps(submitted))
    with pytest.raises(ValueError, match="Existing owner review does not bind"):
        book.existing_review(folder, draft, draft["response"], {}, draft["request"], {})


@pytest.mark.parametrize("tentative", [None, "paid_loss_to_date"])
@pytest.mark.parametrize("source_verified", [True, False])
def test_proposed_financial_resolution_is_separate_and_pending(tmp_path, tentative, source_verified):
    book = ReviewBook.__new__(ReviewBook)
    book.root, book.sections, book.items = tmp_path, [], []
    book.m03 = {"verification_status": "verified" if source_verified else "unverified"}
    case = {"case_id": "M03", "role": "Claims", "worksheet": "Claims Export", "description": "Offline ambiguity fixture",
        "headers": ["unused"] * 8 + ["Balance A", "Balance B"],
        "expected": [{"source_column": 9, "canonical_field": None, "ambiguous": True},
                     {"source_column": 10, "canonical_field": None, "ambiguous": True}]}
    book.mapping = {"M03": case}
    source = {"path": str(tmp_path / "offline-evidence.json"), "pointer": "literal independent source layout", "file_sha256": "sha256:" + "a" * 64}
    book.source = lambda *a, **k: deepcopy(source)
    book.mapping_evidence = lambda *a: ("Independent layout fixture, not model agreement", [deepcopy(source)])
    response = {"version": 3, "mapping_version": "offline-v3", "suggestions": {
        "column_9": {"source_column": 9, "canonical_field": tentative, "ambiguous": True, "alternatives": ["case_reserve"], "evidence": ["Uncertain header"], "confidence": 0.5},
        "column_10": {"source_column": 10, "canonical_field": None, "ambiguous": True, "alternatives": ["paid_loss_to_date"], "evidence": ["Uncertain header"], "confidence": 0.5}}}
    actual = {"case_id": "M03", "attempt": 11, "repetition": 1, "protocol": "by_column_v3", "original_model_response": response,
        "request": {"schema_sha256": "offline-source-schema"}, "draft": {"response_valid": True,
            "response": {"unmapped_columns": [9, 10], "unmapped_fields": ["paid_loss_to_date", "case_reserve"]}, "issues": []},
        "failure": None, "score": {}, "response_directory": str(tmp_path), "existing_decision": "pending", "existing_decision_evidence": [],
        "response_json_sha256": digest(response), **{k: deepcopy(source) for k in ("original_response_file", "provider_envelope", "outbound", "request_file", "draft_file")}}
    before = deepcopy(actual)
    book.actual_mappings([actual])
    item = book.items[0]
    assert actual == before
    assert item["reviewed_value"]["original_model_response"]["suggestions"]["column_9"]["canonical_field"] == tentative
    assert item["reviewed_value"]["proposed_reviewer_resolutions"][0]["proposed_reviewer_target"] == ("paid_loss_to_date" if source_verified else None)
    assert item["reviewed_value"]["approval_currently_eligible"] is source_verified
    assert item["recorded_decision"] == "pending" and item["proposed_decision"] == "pending"
    assert all(x["decision"] == "pending" for x in item["reviewed_value"]["proposed_reviewer_resolutions"])
