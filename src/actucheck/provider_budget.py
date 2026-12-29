"""Persistent project spending controls. No network, credentials or automatic resets."""

from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import json
import os

from .ai_contracts import digest, read_json, review_metadata
from .provider_formats import LIMITS, PRICES


CAPS = {"shared_nano_usd": 2_000_000_000, "project_nano_usd": 5_000_000_000,
        "allowance_nano_usd": 420_000_000, "attempts": 40}
PROJECT_LEDGER = Path(__file__).resolve().parents[2] / "runs/phase5-shared-budget"


class BudgetFailure(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def atomic_json(path, document):
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(document, handle, ensure_ascii=True, indent=2, allow_nan=False)
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)


def maximum_reservation():
    return PRICES["model_context_tokens"] * PRICES["input_nano_usd_per_token"] + LIMITS["output_tokens"] * PRICES["output_nano_usd_per_token"]


def controls_document(state, baseline_attempts, evidence):
    """Build explicitly reviewed controls; never infer a baseline from current time."""
    if type(baseline_attempts) is not int or not 0 <= baseline_attempts <= len(state["attempts"]):
        raise ValueError("Invalid explicit allowance baseline")
    review_metadata(evidence)
    if evidence["decision"] != "approve":
        raise ValueError("Explicit baseline approval required")
    return {"version": 1, "kind": "project_api_budget_controls", "budget_id": state["budget_id"],
            "caps": deepcopy(CAPS), "allowance_baseline_attempts": deepcopy(state["attempts"][:baseline_attempts]),
            "opening_attempts": deepcopy(state["attempts"]), "baseline_review": deepcopy(evidence),
            "allowance_scope": "Every later project attempt across packets, retries and separately authorized narratives",
            "initial_ledger_sha256": digest(state), "prices": deepcopy(PRICES),
            "invoice_unavailable_is_not_a_hold": True}


class ProjectBudget:
    def __init__(self, directory):
        self.directory = Path(directory)

    @property
    def installed(self):
        return (self.directory / "budget_controls.json").exists() or (self.directory / "budget_checkpoint.json").exists()

    def _read(self, name):
        try:
            return read_json(self.directory / name)
        except (OSError, ValueError, TypeError):
            raise BudgetFailure("project_budget_evidence_missing_or_invalid") from None

    def _billing(self):
        path = self.directory / "billing_evidence.json"
        return self._read(path.name) if path.exists() else {"confirmed_attempt_charges": [], "known_fees": []}

    def _archive_read(self, reference):
        path = (self.directory / reference["path"]).resolve()
        if not path.is_relative_to(self.directory.resolve()):
            raise BudgetFailure("project_budget_amendment_path_invalid")
        document = read_json(path)
        if digest(document) != reference["sha256"]:
            raise BudgetFailure("project_budget_amendment_binding_invalid")
        return document

    def _caps(self, controls, state):
        if controls["version"] == 1:
            return CAPS
        if controls["version"] != 2:
            raise BudgetFailure("project_budget_controls_version_invalid")
        ref = controls["allowance_amendment"]
        amendment = self._archive_read(ref)
        review_metadata(amendment)
        previous = self._archive_read(amendment["previous_controls"])
        checkpoint = self._archive_read(amendment["previous_checkpoint"])
        old_state = checkpoint["state"]
        cap = {**CAPS, "allowance_nano_usd": 560_000_000}
        expected = {**previous, "version": 2, "caps": cap, "allowance_amendment": ref}
        if (amendment["decision"] != "approve" or amendment["kind"] != "project_allowance_amendment" or
                amendment["new_total_allowance_nano_usd"] != 560_000_000 or
                previous["version"] != 1 or previous["caps"] != CAPS or controls != expected or
                checkpoint["controls_sha256"] != digest(previous) or
                amendment["ledger_sha256_at_amendment"] != digest(old_state) or
                state["attempts"][:len(old_state["attempts"])] != old_state["attempts"] or
                amendment["baseline_attempts_sha256"] != digest(previous["allowance_baseline_attempts"])):
            raise BudgetFailure("project_budget_amendment_invalid")
        return cap

    def _halt_resumed(self):
        try:
            resume = self._read("budget_halt_resume.json")
            review_metadata(resume)
            return (resume["decision"] == "approve" and resume["resume_api"] is True and
                    resume["halt_sha256"] == digest(self._read("budget_halt.json")) and
                    resume["controls_sha256"] == digest(self._read("budget_controls.json")))
        except (OSError, ValueError, TypeError, KeyError):
            return False

    def _validated(self, state):
        controls, checkpoint = self._read("budget_controls.json"), self._read("budget_checkpoint.json")
        caps = self._caps(controls, state)
        baseline, opening = controls["allowance_baseline_attempts"], controls["opening_attempts"]
        if (type(controls["version"]) is not int or controls["version"] not in (1, 2) or checkpoint["version"] != 1 or
                controls["kind"] != "project_api_budget_controls" or
                controls["caps"] != caps or controls["prices"] != PRICES or
                controls["budget_id"] != state["budget_id"] or state["limits"] != LIMITS or state["prices"] != PRICES or
                checkpoint["controls_sha256"] != digest(controls) or checkpoint["state"] != state or
                controls["initial_ledger_sha256"] != digest({**state, "attempts": opening}) or
                opening[:len(baseline)] != baseline or state["attempts"][:len(opening)] != opening):
            raise BudgetFailure("project_budget_baseline_or_checkpoint_mismatch")
        review_metadata(controls["baseline_review"])
        if controls["baseline_review"]["decision"] != "approve":
            raise BudgetFailure("project_budget_baseline_not_approved")
        for index, item in enumerate(state["attempts"], 1):
            if (type(item["attempt"]) is not int or item["attempt"] != index or
                    type(item["charged_nano_usd"]) is not int or item["charged_nano_usd"] < 0):
                raise BudgetFailure("project_budget_invalid_ledger")
            if "usage" in item:
                usage = item["usage"]
                if (set(usage) != {"input_tokens", "output_tokens"} or
                        any(type(value) is not int or value < 0 for value in usage.values()) or
                        item["charged_nano_usd"] != usage["input_tokens"] * PRICES["input_nano_usd_per_token"] +
                        usage["output_tokens"] * PRICES["output_nano_usd_per_token"]):
                    raise BudgetFailure("project_budget_invalid_usage_estimate")
            elif item["charged_nano_usd"] != maximum_reservation():
                raise BudgetFailure("project_budget_unknown_reservation_changed")
        billing = self._billing()
        if set(billing) != {"confirmed_attempt_charges", "known_fees"}:
            raise BudgetFailure("project_budget_invalid_billing_evidence")
        for key in billing:
            prior = checkpoint["billing"][key]
            if not isinstance(billing[key], list) or billing[key][:len(prior)] != prior:
                raise BudgetFailure("project_budget_billing_evidence_removed")
        seen_attempts, seen_fees = set(), set()
        for charge in billing["confirmed_attempt_charges"]:
            if (set(charge) != {"attempt", "nano_usd", "evidence_ref"} or
                    type(charge["attempt"]) is not int or not 1 <= charge["attempt"] <= len(state["attempts"]) or
                    charge["attempt"] in seen_attempts or type(charge["nano_usd"]) is not int or charge["nano_usd"] < 0 or
                    not isinstance(charge["evidence_ref"], str) or not charge["evidence_ref"].strip()):
                raise BudgetFailure("project_budget_invalid_billing_evidence")
            seen_attempts.add(charge["attempt"])
        for fee in billing["known_fees"]:
            if (set(fee) != {"nano_usd", "evidence_ref"} or type(fee["nano_usd"]) is not int or fee["nano_usd"] < 0 or
                    not isinstance(fee["evidence_ref"], str) or not fee["evidence_ref"].strip() or fee["evidence_ref"] in seen_fees):
                raise BudgetFailure("project_budget_invalid_billing_evidence")
            seen_fees.add(fee["evidence_ref"])
        return controls, billing

    def summary(self, state):
        controls, billing = self._validated(state)
        billed = {item["attempt"]: item["nano_usd"] for item in billing["confirmed_attempt_charges"]}
        effective = [max(item["charged_nano_usd"], billed.get(item["attempt"], 0)) for item in state["attempts"]]
        fees = sum(item["nano_usd"] for item in billing["known_fees"])
        baseline = len(controls["allowance_baseline_attempts"])
        shared, allowance = sum(effective), sum(effective[baseline:]) + fees
        return {"caps": controls["caps"], "allowance_baseline_attempt_count": baseline,
                "allowance_counted_attempts": [item["attempt"] for item in state["attempts"][baseline:]],
                "reported_usage_estimate_nano_usd": sum(item["charged_nano_usd"] for item in state["attempts"] if "usage" in item),
                "unknown_usage_reservations_nano_usd": sum(item["charged_nano_usd"] for item in state["attempts"] if "usage" not in item),
                "confirmed_charges_nano_usd": sum(billed.values()) if billed else None,
                "confirmed_charge_coverage_attempts": sorted(billed),
                "known_taxes_and_fees_nano_usd": fees if billing["known_fees"] else None,
                "unverified_amounts": "Final invoice and unreported taxes/fees are not verified or assumed zero; checks use retained estimates, reservations and all supplied billing evidence.",
                "shared_accounted_nano_usd": shared, "project_accounted_nano_usd": shared + fees,
                "allowance_accounted_nano_usd": allowance,
                "allowance_remaining_nano_usd": controls["caps"]["allowance_nano_usd"] - allowance,
                "maximum_next_attempt_reservation_nano_usd": maximum_reservation(), "attempt_count": len(state["attempts"]),
                "persistent_halt": (self.directory / "budget_halt.json").exists() and not self._halt_resumed(),
                "api_resume_present": (self.directory / "project_api_resume.json").exists()}

    def stop(self, code, summary=None):
        path = self.directory / "budget_halt.json"
        if not path.exists() or self._halt_resumed():
            # Called under the shared ledger lock. Preserve the first stop evidence.
            atomic_json(path, {"version": 1, "decision": "halt", "code": code,
                "recorded_at": datetime.now(timezone.utc).isoformat(), "accounting": summary,
                "resume_requires": "Explicit owner instruction and resolved budget cause; no automatic reset or resume",
                "unfinished": "Remaining evaluation, human mapping/reference reviews, mapped processing, separately authorized narrative and final Phase 5 evidence"})
        raise BudgetFailure(code)

    def check(self, state, *, reserve=0, new_attempt=False, packet_sha256=None):
        try:
            summary = self.summary(state)
        except (OSError, ValueError, KeyError, TypeError) as error:
            self.stop(getattr(error, "code", "project_budget_accounting_invalid"))
        if summary["persistent_halt"]:
            raise BudgetFailure("project_budget_halted_pending_owner_instruction")
        for scope in ("shared", "project", "allowance"):
            if summary[scope + "_accounted_nano_usd"] + reserve > summary["caps"][scope + "_nano_usd"]:
                self.stop("project_budget_" + scope + "_cap", summary)
        if summary["attempt_count"] + int(new_attempt) > CAPS["attempts"]:
            self.stop("project_budget_attempt_cap", summary)
        if new_attempt:
            path = self.directory / "project_api_resume.json"
            if not path.exists():
                raise BudgetFailure("project_api_calls_paused")
            review = self._read(path.name)
            review_metadata(review)
            if (review["decision"] != "approve" or review.get("resume_api") is not True or
                    review.get("controls_sha256") != digest(self._read("budget_controls.json")) or
                    review.get("packet_sha256") != packet_sha256):
                raise BudgetFailure("project_api_calls_paused")
        return summary

    def checkpoint(self, state):
        """Write ahead of the ledger. Interrupted writes fail closed on next access."""
        atomic_json(self.directory / "budget_checkpoint.json", {"version": 1,
            "controls_sha256": digest(self._read("budget_controls.json")),
            "state": state, "billing": self._billing()})
