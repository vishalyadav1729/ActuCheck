"""Offline persistent limits, rollback and retry controls; fake transport only."""

from copy import deepcopy
from pathlib import Path
import json

import pytest

from src.actucheck.ai_contracts import digest, read_json, write_json
from src.actucheck.provider_budget import CAPS, ProjectBudget, controls_document, maximum_reservation
from src.actucheck.provider_openai import SharedBudget, ProviderFailure, OpenAIResponseProvider
from test_ai_provider import local_packet, ClientDouble, request, response_for, raw_response


REVIEW = {"decision": "approve", "reviewer": "Offline fixture only", "approved_at": "2026-12-27T04:00:00Z",
          "rationale": "Explicit fixture baseline, no network or owner decision", "evidence_ref": "Offline regression"}


def install_controls(packet, *, baseline=0):
    directory = Path(packet["ledger_directory"])
    directory.mkdir(exist_ok=True)
    state = SharedBudget(packet).state()
    if not (directory / "budget.json").exists(): write_json(directory / "budget.json", state)
    controls = controls_document(state, baseline, REVIEW)
    write_json(directory / "budget_controls.json", controls)
    ProjectBudget(directory).checkpoint(state)
    write_json(directory / "project_api_resume.json", {**REVIEW, "resume_api": True,
        "controls_sha256": digest(controls), "packet_sha256": digest(packet)})
    return directory, controls


def guarded(tmp_path):
    req, packet, directory, auth = local_packet(tmp_path)
    ledger, controls = install_controls(packet)
    return req, packet, directory, auth, ledger, controls


def test_no_invoice_does_not_block_reservation_and_unknowns_are_not_charges(tmp_path):
    _, packet, _, _, directory, _ = guarded(tmp_path)
    with SharedBudget(packet).locked() as budget:
        budget.reserve("one", "wire")
    state = SharedBudget(packet).state()
    summary = ProjectBudget(directory).summary(state)
    assert summary["confirmed_charges_nano_usd"] is None
    assert summary["known_taxes_and_fees_nano_usd"] is None
    assert summary["unknown_usage_reservations_nano_usd"] == 313_500_000
    assert summary["allowance_remaining_nano_usd"] == 106_500_000


def test_retry_is_blocked_before_second_submission_and_halt_survives_restart(tmp_path):
    req, packet, directory, auth, ledger, _ = guarded(tmp_path)
    class RateLimitError(Exception): pass
    client = ClientDouble([RateLimitError(), raw_response(response_for(req))])
    provider = OpenAIResponseProvider(directory, auth, tmp_path / "transport", test_client=client,
                                      test_counter=lambda wire: 1000, sleep=lambda delay: None)
    with pytest.raises(ProviderFailure, match="project_budget_allowance_cap"):
        provider.respond(req)
    assert len(client.calls) == 1
    before = (ledger / "budget.json").read_bytes()
    assert read_json(ledger / "budget_halt.json")["accounting"]["unknown_usage_reservations_nano_usd"] == 313_500_000
    with SharedBudget(packet).locked() as restarted:
        with pytest.raises(ProviderFailure, match="halted_pending_owner_instruction"):
            restarted.reserve("retry", "wire")
    assert (ledger / "budget.json").read_bytes() == before


def test_success_releases_only_its_supported_reservation_and_counts_across_packets(tmp_path):
    _, packet, _, _, directory, controls = guarded(tmp_path)
    with SharedBudget(packet).locked() as budget:
        first = budget.reserve("one", "wire")
        budget.finish(first, "response_received", {"input_tokens": 1000, "output_tokens": 500}, 1)
    later = {**deepcopy(packet), "entries": [{"request_id": "narrative", "wire_sha256": "new-wire"}]}
    # A separate mock-only packet approval is required in addition to the same budget.
    (directory / "project_api_resume.json").write_text(json.dumps({**REVIEW, "resume_api": True,
        "controls_sha256": digest(controls), "packet_sha256": digest(later)}))
    with SharedBudget(later).locked() as budget:
        budget.reserve("narrative", "new-wire")
    summary = ProjectBudget(directory).summary(SharedBudget(later).state())
    assert summary["allowance_counted_attempts"] == [1, 2]
    assert summary["allowance_accounted_nano_usd"] == 316_500_000


def test_six_attempt_baseline_counts_four_later_attempts_without_reset(tmp_path):
    _, packet, _, _ = local_packet(tmp_path)
    budget = SharedBudget(packet)
    with budget.locked():
        for _ in range(6):
            index = budget.reserve("old", "old-wire")
            if index > 3: budget.finish(index, "response_received", {"input_tokens": 1000, "output_tokens": 500}, 1)
    initial = deepcopy(budget.state())
    directory, _ = install_controls(packet, baseline=6)
    with SharedBudget(packet).locked() as budget:
        for _ in range(4):
            index = budget.reserve("later", "new-wire")
            budget.finish(index, "response_received", {"input_tokens": 1000, "output_tokens": 1000}, 1)
    summary = ProjectBudget(directory).summary(SharedBudget(packet).state())
    assert summary["allowance_counted_attempts"] == [7, 8, 9, 10]
    assert summary["allowance_accounted_nano_usd"] == 21_000_000
    assert SharedBudget(packet).state()["attempts"][:6] == initial["attempts"]
    assert summary["unknown_usage_reservations_nano_usd"] == 940_500_000


@pytest.mark.parametrize("defect", ["rollback", "reset", "controls", "missing_checkpoint", "missing_ledger"])
def test_missing_or_tampered_persistence_never_resets_spending(tmp_path, defect):
    _, packet, _, _, directory, _ = guarded(tmp_path)
    opening = (directory / "budget.json").read_bytes()
    with SharedBudget(packet).locked() as budget: budget.reserve("one", "wire")
    if defect == "rollback": (directory / "budget.json").write_bytes(opening)
    elif defect == "reset": (directory / "budget.json").write_text(json.dumps({**read_json(directory / "budget.json"), "attempts": []}))
    elif defect == "controls":
        controls = read_json(directory / "budget_controls.json")
        controls["caps"]["allowance_nano_usd"] += 1
        (directory / "budget_controls.json").write_text(json.dumps(controls))
    elif defect == "missing_checkpoint": (directory / "budget_checkpoint.json").unlink()
    else: (directory / "budget.json").unlink()
    with SharedBudget(packet).locked() as budget:
        with pytest.raises(ProviderFailure, match="project_budget"):
            budget.reserve("another", "wire")


def test_interrupted_write_ahead_checkpoint_stops_instead_of_recovering_capacity(tmp_path):
    _, packet, _, _, directory, _ = guarded(tmp_path)
    state = SharedBudget(packet).state()
    next_state = deepcopy(state)
    next_state["attempts"].append({"attempt": 1, "charged_nano_usd": maximum_reservation()})
    ProjectBudget(directory).checkpoint(next_state)  # Simulated crash before ledger replacement.
    with SharedBudget(packet).locked() as budget:
        with pytest.raises(ProviderFailure, match="checkpoint_mismatch"):
            budget.reserve("one", "wire")
    assert not SharedBudget(packet).state()["attempts"]


@pytest.mark.parametrize("kind", ["allowance", "shared", "project"])
def test_reported_billing_and_known_fees_enforce_each_applicable_cap(tmp_path, kind):
    _, packet, _, _, directory, _ = guarded(tmp_path)
    with SharedBudget(packet).locked() as budget:
        index = budget.reserve("one", "wire")
        budget.finish(index, "response_received", {"input_tokens": 1, "output_tokens": 1}, 1)
    charges, fees = [], []
    if kind == "shared":
        charges = [{"attempt": 1, "nano_usd": 2_000_000_001, "evidence_ref": "Offline invoice amount"}]
    elif kind == "project": fees = [{"nano_usd": 5_000_000_001, "evidence_ref": "Offline known fee"}]
    else: fees = [{"nano_usd": 420_000_001, "evidence_ref": "Offline known fee"}]
    write_json(directory / "billing_evidence.json", {"confirmed_attempt_charges": charges, "known_fees": fees})
    with SharedBudget(packet).locked() as budget:
        with pytest.raises(ProviderFailure, match="project_budget_.*_cap"):
            budget.reserve("another", "wire")
    assert len(SharedBudget(packet).state()["attempts"]) == 1
    assert (directory / "budget_halt.json").exists()


def test_exact_allowance_boundary_is_allowed_but_one_more_attempt_is_not(tmp_path):
    _, packet, _, _, directory, _ = guarded(tmp_path)
    write_json(directory / "billing_evidence.json", {"confirmed_attempt_charges": [],
        "known_fees": [{"nano_usd": 106_500_000, "evidence_ref": "Offline exact-boundary fee"}]})
    with SharedBudget(packet).locked() as budget:
        budget.reserve("one", "wire")
        assert ProjectBudget(directory).summary(budget.state())["allowance_remaining_nano_usd"] == 0
        with pytest.raises(ProviderFailure, match="allowance_cap"):
            budget.reserve("another", "wire")


def test_forty_attempt_cap_includes_every_settled_attempt(tmp_path):
    _, packet, _, _, _, _ = guarded(tmp_path)
    with SharedBudget(packet).locked() as budget:
        for _ in range(40):
            index = budget.reserve("one", "wire")
            budget.finish(index, "response_received", {"input_tokens": 1, "output_tokens": 1}, 1)
        with pytest.raises(ProviderFailure, match="project_budget_attempt_cap"):
            budget.reserve("forty-one", "wire")


def test_observed_billing_evidence_cannot_be_removed_after_checkpoint(tmp_path):
    _, packet, _, _, directory, _ = guarded(tmp_path)
    evidence = {"confirmed_attempt_charges": [], "known_fees": [{"nano_usd": 1, "evidence_ref": "Offline fee"}]}
    write_json(directory / "billing_evidence.json", evidence)
    with SharedBudget(packet).locked() as budget: budget.reserve("one", "wire")
    (directory / "billing_evidence.json").unlink()
    with SharedBudget(packet).locked() as budget:
        with pytest.raises(ProviderFailure, match="billing_evidence_removed"):
            budget.reserve("two", "wire")


def test_confirmed_charge_is_not_added_to_the_same_usage_estimate_twice(tmp_path):
    _, packet, _, _, directory, _ = guarded(tmp_path)
    with SharedBudget(packet).locked() as budget:
        index = budget.reserve("one", "wire")
        budget.finish(index, "response_received", {"input_tokens": 1000, "output_tokens": 500}, 1)
    write_json(directory / "billing_evidence.json", {"confirmed_attempt_charges": [{"attempt": 1,
        "nano_usd": 2_000_000, "evidence_ref": "Offline bill"}], "known_fees": []})
    summary = ProjectBudget(directory).summary(SharedBudget(packet).state())
    assert summary["confirmed_charges_nano_usd"] == 2_000_000
    assert summary["shared_accounted_nano_usd"] == 3_000_000


def test_project_resume_required_separately_from_old_packet_authorization(tmp_path):
    _, packet, _, _, directory, _ = guarded(tmp_path)
    (directory / "project_api_resume.json").unlink()
    with SharedBudget(packet).locked() as budget:
        with pytest.raises(ProviderFailure, match="project_api_calls_paused"):
            budget.reserve("one", "wire")
    assert not SharedBudget(packet).state()["attempts"]


def test_usage_exceeding_reservation_is_retained_and_latches_halt(tmp_path):
    _, packet, _, _, directory, _ = guarded(tmp_path)
    usage = {"input_tokens": 500000, "output_tokens": 3000}
    with SharedBudget(packet).locked() as budget:
        index = budget.reserve("one", "wire")
        with pytest.raises(ProviderFailure, match="provider_usage_exceeds_reserved_bound"):
            budget.finish(index, "response_received", usage, 1)
    state = SharedBudget(packet).state()
    assert state["attempts"][0]["usage"] == usage
    assert state["attempts"][0]["charged_nano_usd"] == 388_500_000
    assert (directory / "budget_halt.json").exists()


def test_existing_unknown_usage_reservations_cannot_be_settled_by_new_workflow(tmp_path):
    _, packet, _, _ = local_packet(tmp_path)
    with SharedBudget(packet).locked() as budget:
        budget.reserve("old-unknown", "old-wire")
    directory, _ = install_controls(packet, baseline=1)
    before = (directory / "budget.json").read_bytes()
    with SharedBudget(packet).locked() as budget:
        with pytest.raises(ProviderFailure, match="historical_attempt_immutable"):
            budget.finish(1, "response_received", {"input_tokens": 0, "output_tokens": 0}, 1)
    assert (directory / "budget.json").read_bytes() == before


def test_stale_resume_does_not_restore_api_authority(tmp_path):
    _, packet, _, _, directory, _ = guarded(tmp_path)
    resume = read_json(directory / "project_api_resume.json")
    resume["controls_sha256"] = "stale"
    (directory / "project_api_resume.json").write_text(json.dumps(resume))
    with SharedBudget(packet).locked() as budget:
        with pytest.raises(ProviderFailure, match="project_api_calls_paused"):
            budget.reserve("one", "wire")
    assert not SharedBudget(packet).state()["attempts"]


def test_external_sdk_cannot_select_a_fresh_ledger_to_escape_project_controls(tmp_path, monkeypatch):
    request, _, directory, auth = local_packet(tmp_path)
    provider = OpenAIResponseProvider(directory, auth, tmp_path / "transport")
    monkeypatch.setattr(provider, "initialize", lambda: pytest.fail("No SDK initialization before registered-ledger check"))
    with pytest.raises(ProviderFailure, match="registered_ledger_required"):
        provider.respond(request)
    assert not (tmp_path / "ledger/budget.json").exists()
