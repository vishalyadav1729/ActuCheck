"""Prepare/review/evaluate AI output artifacts; live execution requires explicit authorization."""

import sys
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.actucheck.cli import ArgumentParser
from evaluation.ai_prepare import prepare
from evaluation.ai_report import report, safe_path
from evaluation.ai_e2e import stage_workbooks, process_reviewed, derived_packet
from evaluation.ai_remaining import prepare_remaining
from evaluation.ai_mapping_v3 import prepare_m03_pilot
from src.actucheck.ai_contracts import read_json, write_json
from src.actucheck.ai_workflow import save_draft
from src.actucheck.provider_openai import OpenAIResponseProvider, ProviderFailure, packet_manifest, authorization
from src.actucheck.provider_execution import execution_policy, may_continue


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    command = sub.add_parser("prepare")
    command.add_argument("--output-dir", type=Path, required=True)
    command = sub.add_parser("report")
    command.add_argument("--packet-dir", type=Path, required=True)
    command = sub.add_parser("prepare-remaining")
    command.add_argument("--parent-packet", type=Path, required=True)
    command.add_argument("--pilot-packet", type=Path, required=True)
    command.add_argument("--output-dir", type=Path, required=True)
    command = sub.add_parser("prepare-m03-v3")
    command.add_argument("--parent-packet", type=Path, required=True)
    command.add_argument("--proposal-dir", type=Path, required=True)
    command.add_argument("--output-dir", type=Path, required=True)
    command = sub.add_parser("run")
    command.add_argument("--packet-dir", type=Path, required=True)
    command.add_argument("--authorization", type=Path, required=True)
    command.add_argument("--retry-failed", action="store_true")
    command.add_argument("--max-new-outputs", type=int, help="Pause after this many newly validated outputs.")
    command.add_argument("--continue-output-validation", action="store_true", help="Requires an exact owner continuation decision; transport/accounting/scope failures still stop.")
    command = sub.add_parser("stage-workbooks")
    command.add_argument("--packet-dir", type=Path, required=True)
    command = sub.add_parser("process-reviewed")
    command.add_argument("--packet-dir", type=Path, required=True)
    command.add_argument("--output-dir", type=Path, required=True)
    for role in ("policies", "claims", "controls"):
        command.add_argument("--" + role + "-mapping", type=Path, required=True)
    command = sub.add_parser("derived-packet")
    command.add_argument("--parent-packet", type=Path, required=True)
    command.add_argument("--run-dir", type=Path, required=True)
    command.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            prepare(args.output_dir)
            report(args.output_dir)
        elif args.command == "report":
            result = report(args.packet_dir)
            print("Actual outputs evaluated: " + str(result["evaluated_outputs"]))
            return 1
        elif args.command == "stage-workbooks":
            stage_workbooks(args.packet_dir)
        elif args.command == "prepare-remaining":
            _, costs = prepare_remaining(args.parent_packet, args.pilot_packet, args.output_dir)
            print("Prepared " + str(costs["planned_new_calls"]) + " new calls; explicit outbound authorization is still required.")
        elif args.command == "prepare-m03-v3":
            _, costs = prepare_m03_pilot(args.parent_packet, args.proposal_dir, args.output_dir)
            print("Prepared one M03 v3 pilot; no API call authorized or made. Wire: " + costs["wire_sha256"])
        elif args.command == "process-reviewed":
            checks = process_reviewed(args.packet_dir, {role: getattr(args, role.lower() + "_mapping") for role in ("Policies", "Claims", "Controls")}, args.output_dir)
            return 0 if all(checks.values()) else 2
        elif args.command == "derived-packet":
            derived_packet(args.parent_packet, args.run_dir, args.output_dir)
        else:
            if args.max_new_outputs is not None and args.max_new_outputs < 1:
                raise ValueError("--max-new-outputs must be positive.")
            directory = args.packet_dir.resolve()
            packet = packet_manifest(directory)
            authorization(read_json(args.authorization), packet)
            policy = execution_policy(directory, packet)
            if args.continue_output_validation and policy is None:
                raise ValueError("Owner-bound continuation policy required.")
            completed = 0
            for entry in packet["entries"]:
                if policy is not None and entry not in policy["allowed_entries"]:
                    print("Outside resumed subset; preserving prior evidence: " + entry["case_id"] + "-" + str(entry["repetition"]), flush=True)
                    continue
                folder = directory / "responses" / (entry["case_id"] + "-" + str(entry["repetition"]))
                if folder.exists():
                    if args.retry_failed and (folder / "failure.json").exists():
                        archive = directory / "archived_failures"
                        archive.mkdir(exist_ok=True)
                        target = archive / (folder.name + "-" + str(len(list(archive.iterdir())) + 1))
                        if not folder.resolve().is_relative_to(directory) or not target.resolve().is_relative_to(directory):
                            raise ValueError("Retry archive must remain within the packet.")
                        folder.rename(target)
                    else:
                        print("Retaining prior attempt: " + folder.name, flush=True)
                        continue
                print("Requesting actual output: " + folder.name, flush=True)
                folder.mkdir(parents=True)
                try:
                    provider = OpenAIResponseProvider(directory, args.authorization, folder / "provider")
                    draft = save_draft(folder / "draft", read_json(safe_path(directory, entry["request_path"])), provider)
                    if not draft["response_valid"]:
                        raise ProviderFailure("invalid_structured_output")
                    if "usage" not in draft["model_metadata"]:
                        raise ProviderFailure("missing_usage_evidence")
                except Exception as error:
                    code = getattr(error, "code", "setup_or_provider_failure")
                    recoverable = args.continue_output_validation and may_continue(policy, folder, entry, packet, code)
                    write_json(folder / "failure.json", {"error_type": type(error).__name__, "code": code,
                        "continuation": "unrelated_authorized_cases_only" if recoverable else "stop"})
                    result = report(directory)
                    if recoverable:
                        print("Retained output-validation failure and score; continuing unrelated authorized cases.", flush=True)
                        continue
                    # Stop after a failure rather than silently exhausting the batch budget.
                    if getattr(error, "code", "").startswith("project_budget"):
                        print("Budget halt; no further project request. " + json.dumps(result.get("project_budget", {"status": "accounting_unavailable"})), file=sys.stderr)
                    print("AI batch stopped; deterministic results and prior outputs retained.", file=sys.stderr)
                    return 2
                report(directory)
                completed += 1
                if args.max_new_outputs is not None and completed >= args.max_new_outputs:
                    print("Controlled output limit reached; no further request submitted.", flush=True)
                    return 1
            report(directory)
            return 1
        return 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        print("AI evaluation preparation failed: " + type(error).__name__ + ": " + str(error), file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
