"""Execute an explicitly approved fixed sequence without changing older outputs."""
from pathlib import Path
from hashlib import sha256

from src.actucheck.ai_contracts import read_json, write_json, digest, review_metadata
from src.actucheck.ai_workflow import save_draft
from src.actucheck.provider_formats import wire_request
from src.actucheck.provider_openai import OpenAIResponseProvider, ProviderFailure, packet_manifest
from src.actucheck.provider_budget import ProjectBudget, atomic_json, maximum_reservation, BudgetFailure
from src.actucheck.provider_execution import execution_policy, may_continue
from .ai_score import score_explanation, malformed_explanation_score


def verify_sequence(proposal, authority):
    review_metadata(authority)
    if (authority["decision"] != "approve" or authority["proposal_sha256"] != digest(proposal) or
            authority["allowed_entries"] != [r["entry_id"] for r in proposal["sequence"]] or
            authority["allowed_entries"] != ["E05-1", "E06-1", "E06-2", "E06-3", "E07-1", "E08-1", "E2E-1"] or
            authority["max_new_attempts"] != 7 or authority["retries"] != 0):
        raise ValueError("Exact seven-entry no-retry authorization required")


def verify_payload(row):
    for key in ("source_packet", "request", "outbound"):
        ref = row[key]
        if "sha256:" + sha256(Path(ref["path"]).read_bytes()).hexdigest() != ref["file_sha256"]:
            raise ProviderFailure("unexpected_outbound_scope")
    directory = Path(row["source_packet"]["path"]).parent
    packet = packet_manifest(directory)
    request = read_json(row["request"]["path"])
    if (digest(packet) != row["packet_sha256"] or request["request_id"] != row["request_id"] or
            digest(read_json(row["outbound"]["path"])) != row["wire_sha256"] or
            digest(wire_request(request)) != row["wire_sha256"]):
        raise ProviderFailure("unexpected_outbound_scope")
    return directory, packet, request


def execute_sequence(proposal_path, authority_path, output, *, provider_factory=OpenAIResponseProvider):
    proposal, authority = read_json(proposal_path), read_json(authority_path)
    verify_sequence(proposal, authority)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    results = []
    for row in proposal["sequence"]:
        directory, packet, request = verify_payload(row)
        policy = execution_policy(directory, packet)
        if not policy or policy["max_new_attempts"] != (1 if row["entry_id"] == "E2E-1" else 6):
            raise ProviderFailure("unexpected_execution_scope")
        entry = next(e for e in packet["entries"] if e["case_id"] + "-" + str(e["repetition"]) == row["entry_id"])
        guard = ProjectBudget(packet["ledger_directory"])
        resume = read_json(authority["project_resumes"][row["packet_sha256"]])
        atomic_json(Path(packet["ledger_directory"]) / "project_api_resume.json", resume)
        folder = output / row["entry_id"]
        folder.mkdir()
        expected = read_json(directory / entry["expected_path"])["claims"]
        before = guard._read("budget.json")
        result = {"entry_id": row["entry_id"], "packet_sha256": row["packet_sha256"], "wire_sha256": row["wire_sha256"],
                  "output_directory": str(folder.resolve()), "status": "pending", "human_review": "pending"}
        try:
            guard.check(before, reserve=maximum_reservation(), new_attempt=True, packet_sha256=digest(packet))
            provider = provider_factory(directory, authority["api_authorizations"][row["packet_sha256"]], folder / "provider")
            draft = save_draft(folder / "draft", request, provider)
            score = score_explanation(expected, draft)
            write_json(folder / "score.json", score)
            result.update(status="output_received" if draft["response_valid"] else "output_validation_failure", score=score,
                          draft_path=str((folder / "draft/draft.json").resolve()))
            if not draft["response_valid"]:
                raise ProviderFailure("invalid_structured_output")
            if "usage" not in draft["model_metadata"]:
                raise ProviderFailure("missing_usage_evidence")
        except Exception as error:
            code = getattr(error, "code", "local_execution_failure")
            recoverable = may_continue(policy, folder, entry, packet, code)
            failure = {"error_type": type(error).__name__, "code": code,
                       "continuation": "unrelated_authorized_cases_only" if recoverable else "stop"}
            write_json(folder / "failure.json", failure)
            if not (folder / "score.json").exists():
                score = malformed_explanation_score(expected, [failure])
                write_json(folder / "score.json", score)
                result["score"] = score
            result.update(status="output_validation_failure" if recoverable else "stopped", failure=failure)
            if not recoverable:
                try:
                    guard.stop("owner_execution_stopped_" + code, guard.summary(guard._read("budget.json")))
                except BudgetFailure:
                    pass
        after = guard._read("budget.json")
        result["new_attempts"] = after["attempts"][len(before["attempts"]):]
        if len(result["new_attempts"]) > 1:
            raise ValueError("No-retry execution exceeded one attempt")
        write_json(folder / "result.json", result)
        results.append(result)
        atomic_json(output / "results.json", {"results": results, "status": "stopped" if result["status"] == "stopped" else "in_progress"})
        print(row["entry_id"] + ": " + result["status"], flush=True)
        if result["status"] == "stopped":
            return results
    atomic_json(output / "results.json", {"results": results, "status": "sequence_finished_human_review_pending"})
    return results
