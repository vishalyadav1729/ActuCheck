"""Orchestrate independent CLI evaluation, isolated mutations and release gates."""

import json
import platform
import re
import shutil
import subprocess
import sys
import time
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from xml.etree import ElementTree

from .application import (
    REPORTS, case_paths, check_oracles, compare_case, execute, file_hash,
    run_application, worksheet_rows,
)
from .metrics import aggregate, label_key


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SPEC = ROOT / "evaluation" / "spec_v1.json"


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def source_snapshot():
    paths = [
        *(ROOT / "src" / "actucheck").glob("*.py"),
        *(ROOT / "evaluation").glob("*.py"),
        *(ROOT / "tests").glob("test_*.py"),
        *(ROOT / "scripts").glob("*.py"), ROOT / "requirements.txt", ROOT / "requirements-ai.txt",
        *(ROOT / "tests/fixtures/ai_offline").glob("*.json"),
        ROOT / "evaluation/ai_spec_v1.json", ROOT / "evaluation/AI_SPECIFICATION_v1.md",
        DEFAULT_SPEC, ROOT / "evaluation" / "SPECIFICATION_v1.md",
    ]
    hashes = {path.relative_to(ROOT).as_posix(): file_hash(path) for path in sorted(paths)}
    digest = sha256(json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    application = {key: value for key, value in hashes.items() if key.startswith("src/actucheck/")}
    application_digest = sha256(json.dumps(application, sort_keys=True).encode("utf-8")).hexdigest()
    return {"candidate_version": "sha256:" + digest,
            "application_version": "sha256:" + application_digest, "files": hashes}


def load_spec(path):
    spec = json.loads(path.read_text(encoding="utf-8"))
    if type(spec.get("version")) is not int or spec["version"] != 1 or not isinstance(spec.get("cases"), list) or not spec["cases"]:
        raise ValueError("Use a version 1 evaluation specification with cases.")
    review = spec["mapping_review"]
    if review.get("status") not in ("candidate_pending_independent_review", "independently_approved"):
        raise ValueError("Unknown evaluation reference review status.")
    if review["status"] == "independently_approved":
        if not all(isinstance(review.get(name), str) and review[name].strip()
                   for name in ("reviewer", "reviewed_at", "evidence_ref")):
            raise ValueError("Independent evaluation review requires identity, timestamp and evidence_ref.")
        reviewed_at = datetime.fromisoformat(review["reviewed_at"].replace("Z", "+00:00"))
        if reviewed_at.tzinfo is None or reviewed_at.utcoffset() is None:
            raise ValueError("Independent review timestamp requires an explicit timezone.")
    catalog = {item["rule_id"] for item in spec["rule_catalog"]}
    case_ids = set()
    for case in spec["cases"]:
        identifier = case["case_id"]
        if not re.fullmatch(r"[A-Za-z0-9_-]+", identifier) or identifier in case_ids:
            raise ValueError("Case IDs must be unique safe directory names.")
        case_ids.add(identifier)
        if case["classification"] not in ("acceptance", "development", "blind"):
            raise ValueError("Unknown evaluation classification.")
        if set(case["input_sha256"]) != {"Policies", "Claims", "Controls"}:
            raise ValueError("Every case requires expected input hashes for the three roles.")
        expected = case["expected"]
        for name in ("findings", "financial", "populations", "links", "policy_terms", "claim_ids",
                     "exit_code", "dataset_status"):
            if name not in expected:
                raise ValueError(f"Case {identifier} requires independent '{name}' expectations.")
        labels = expected["findings"]
        if len({label_key(item) for item in labels}) != len(labels):
            raise ValueError("Duplicate expected finding identities.")
        for item in labels:
            if item["rule_id"] not in catalog or item["severity"] not in ("blocking", "review", "informational"):
                raise ValueError("Expected findings must use the versioned rule catalog.")
        case.setdefault("month", spec["scope"]["period_start"][:7])
    return spec


def review_record():
    return {
        "reviewer": "Synthetic evaluation reviewer", "approved_at": "2026-12-24T12:00:00Z",
        "rationale": "Verification-only reviewer assertion for a fixed synthetic scenario.",
        "evidence_ref": "Pre-execution evaluation specification v1 and accepted source reference",
    }


def prepare_extras(spec, case, data_root, directory, scenario="normal"):
    directory.mkdir(parents=True, exist_ok=True)
    extras = []
    inventory = case.get("inventory")
    if inventory is not None:
        path = directory / "inventory.json"
        write_json(path, spec["inventories"][inventory])
        extras += ["--expected-inventory", str(path)]
    if scenario in ("valid_correction", "stale_correction"):
        paths = case_paths(case, data_root)
        document = {
            "version": 1, "corrections": [{
                "action_id": "evaluation-C003-paid", "workbook_role": "Claims",
                "input_sha256": file_hash(paths["Claims"]) if scenario == "valid_correction" else "0" * 64,
                "worksheet": "Claims", "row": 4, "field": "paid_loss_to_date",
                "original_value": 350, "replacement_value": 250, **review_record(),
            }],
        }
        path = directory / "correction.json"
        write_json(path, document)
        extras += ["--corrections", str(path)]
    if scenario == "duplicate_disposition":
        paths = case_paths(case, data_root)
        # Independent source transcription binds the reviewer request to the original cells.
        from openpyxl import load_workbook
        with closing(load_workbook(paths["Claims"])) as workbook:
            sheet = workbook["Claims"]
            headers = [cell.value for cell in sheet[1]]
            rows = [
                {"row": row, "original_values": dict(zip(headers, [cell.value for cell in sheet[row]], strict=True))}
                for row in (2, 6)
            ]
        document = {
            "version": 1, "duplicate_dispositions": [{
                "action_id": "evaluation-retain-C001", "workbook_role": "Claims",
                "input_sha256": file_hash(paths["Claims"]), "worksheet": "Claims",
                "rows": rows, "retained_row": 2, **review_record(),
            }],
        }
        path = directory / "disposition.json"
        write_json(path, document)
        extras += ["--corrections", str(path)]
    if scenario in ("release_exact", "release_wrong"):
        if scenario == "release_exact":
            baseline = run_application(case, data_root, directory / "version-source", ROOT, extras)
            if "bundle" not in baseline:
                raise ValueError("The version-source run did not complete.")
            dataset_version = baseline["bundle"]["receipt"]["dataset_version"]
        else:
            dataset_version = "sha256:" + "0" * 64
        path = directory / "release.json"
        write_json(path, {"version": 1, "decision": "approve", "dataset_version": dataset_version,
                          "acknowledged_reviews": [], **review_record()})
        extras += ["--release-approval", str(path)]
    return extras


def run_case(spec, case, data_root, workspace):
    result = {"case_id": case["case_id"], "classification": case["classification"],
              "dataset_sizes": case["input_counts"]}
    try:
        extras = prepare_extras(spec, case, data_root, workspace / "submitted")
        run = run_application(case, data_root, workspace, ROOT, extras)
        result.update(compare_case(case, run))
        result["execution"] = {key: value for key, value in run.items() if key != "bundle"}
        result["actual_input_sizes"] = {
            row["workbook_role"]: row["data_rows_read"]
            for row in run["bundle"]["tables"]["Exception_Report.xlsx"]["Inputs"]
        }
        context = run["bundle"]["evidence"]["phase3"]
        originals = {sheet["source"]["role"]: sheet for sheet in context["original_inputs"]}
        raw_before = {
            (role, row["source"]["row"]): row["raw"]
            for role, sheet in originals.items() for row in sheet["records"]
        }
        raw_after = {(row["source"]["role"], row["source"]["row"]): row["raw"]
                     for row in run["bundle"]["evidence"]["records"]}
        result["no_automatic_changes"] = not context["audit"] and raw_before == raw_after
        if not result["no_automatic_changes"]:
            result["status"] = "failed"
        return result, run, extras
    except Exception as error:
        result.update(status="execution_error", error=f"{type(error).__name__}: {error}")
        return result, None, []


def run_probe(spec, probe, case, data_root, workspace):
    try:
        extras = prepare_extras(spec, case, data_root, workspace / "submitted", probe["scenario"])
        run = run_application(case, data_root, workspace, ROOT, extras)
        if "bundle" not in run:
            raise ValueError("The probe did not publish a usable bundle.")
        checks = check_oracles(run["bundle"], probe["oracles"])
        passed = run["returncode"] == probe["expected_exit"] and run["inputs_preserved"] and all(item["passed"] for item in checks)
        return {"probe_id": probe["probe_id"], "scenario": probe["scenario"],
                "status": "passed" if passed else "failed", "checks": checks,
                "execution": {key: value for key, value in run.items() if key != "bundle"}}
    except Exception as error:
        return {"probe_id": probe["probe_id"], "status": "execution_error", "error": str(error)}


def run_mutation(spec, mutation, case, data_root, workspace):
    result = {"mutation_id": mutation["mutation_id"], "name": mutation["name"], "case_id": case["case_id"]}
    try:
        extras = prepare_extras(spec, case, data_root, workspace / "submitted", mutation["scenario"])
        baseline = run_application(case, data_root, workspace / "baseline", ROOT, extras)
        if "bundle" not in baseline or not baseline["inputs_preserved"]:
            raise ValueError("Mutation baseline did not complete safely.")
        baseline_checks = check_oracles(baseline["bundle"], mutation["oracles"])
        result["baseline"] = {"execution": {key: value for key, value in baseline.items() if key != "bundle"},
                              "checks": baseline_checks}
        if not all(item["passed"] for item in baseline_checks):
            result.update(status="baseline_failed", error="The independent baseline oracle failed.")
            return result
        code_root = workspace / "isolated"
        package = code_root / "src" / "actucheck"
        shutil.copytree(ROOT / "src" / "actucheck", package, ignore=shutil.ignore_patterns("__pycache__"))
        edited = []
        for edit in mutation["edits"]:
            if Path(edit["file"]).name != edit["file"]:
                raise ValueError("Mutation targets must be package file names.")
            path = package / edit["file"]
            original = path.read_text(encoding="utf-8")
            if original.count(edit["old"]) != 1:
                raise ValueError("The versioned mutation edit did not select exactly one code fragment.")
            path.write_text(original.replace(edit["old"], edit["new"]), encoding="utf-8")
            edited.append({**edit, "original_sha256": sha256(original.encode("utf-8")).hexdigest(),
                           "mutated_sha256": file_hash(path)})
        mutated = run_application(case, data_root, workspace / "mutated", code_root, extras)
        result["edits"] = edited
        result["mutated_execution"] = {key: value for key, value in mutated.items() if key != "bundle"}
        if "bundle" not in mutated or not mutated["inputs_preserved"]:
            raise ValueError("The mutant had an execution or publication error.")
        checks = check_oracles(mutated["bundle"], mutation["oracles"])
        result["oracle_checks"] = checks
        result["status"] = "killed" if any(not item["passed"] for item in checks) else "survived"
        result["equivalence"] = "not_established"
    except Exception as error:
        result.update(status="execution_error", error=f"{type(error).__name__}: {error}")
    return result


def run_failure_recovery(case, data_root, workspace):
    try:
        failed = run_application(case, data_root, workspace / "failed", ROOT, fault=True)
        output = workspace / "failed" / "run"
        partial_hashes = {path.name: file_hash(path) for path in output.iterdir() if path.is_file()}
        # Retry the exact failed output through the real CLI.
        from .application import command_for
        retry_command = command_for(case, case_paths(case, data_root), output)
        retry = execute(retry_command, ROOT, workspace / "same-directory-retry")
        fresh = run_application(case, data_root, workspace / "fresh", ROOT)
        comparisons = compare_case(case, fresh)
        checks = {
            "injected_exit_3": failed["returncode"] == 3,
            "no_completed_receipt": not (output / "run_receipt.json").exists(),
            "partial_attempt_retained": (output / "evidence.json").is_file(),
            "existing_attempt_protected": retry["returncode"] == 3,
            "partial_artifacts_unchanged": partial_hashes == {
                path.name: file_hash(path) for path in output.iterdir() if path.is_file()
            },
            "fresh_retry_matches_reference": comparisons["status"] == "passed",
            "inputs_preserved": failed["inputs_preserved"] and fresh["inputs_preserved"],
        }
        return {"status": "passed" if all(checks.values()) else "failed", "checks": checks,
                "executions": [{key: value for key, value in item.items() if key != "bundle"}
                               for item in (failed, retry, fresh)],
                "fault": "Injected os.replace failure at Reconciliation_Report.xlsx"}
    except Exception as error:
        return {"status": "execution_error", "error": str(error)}


def reproducibility(case, data_root, workspace, original, extras):
    try:
        repeated = run_application(case, data_root, workspace, ROOT, extras)
        checks = {
            "reports_equal": original["bundle"]["tables"] == repeated["bundle"]["tables"],
            "full_evidence_equal": original["bundle"]["evidence"] == repeated["bundle"]["evidence"],
            "dataset_version_equal": original["bundle"]["receipt"]["dataset_version"] == repeated["bundle"]["receipt"]["dataset_version"],
            "inputs_preserved": repeated["inputs_preserved"],
        }
        return {"case_id": case["case_id"], "status": "passed" if all(checks.values()) else "failed",
                "checks": checks, "execution": {key: value for key, value in repeated.items() if key != "bundle"},
                "excluded_metadata": ["XLSX ZIP timestamps", "artifact byte hashes", "elapsed time", "output paths"]}
    except Exception as error:
        return {"case_id": case["case_id"], "status": "execution_error", "error": str(error)}


def test_suite(workspace):
    junit = workspace / "pytest.xml"
    command = [sys.executable, "-m", "pytest", "-q", "--junitxml", str(junit)]
    execution = execute(command, ROOT, workspace, timeout=1800)
    result = {"status": "failed", "execution": execution, "tests": []}
    if junit.is_file():
        tree = ElementTree.parse(junit)
        for item in tree.iter("testcase"):
            status = "passed"
            if item.find("failure") is not None or item.find("error") is not None:
                status = "failed"
            if item.find("skipped") is not None:
                status = "skipped"
            result["tests"].append({"class": item.get("classname"), "name": item.get("name"), "status": status,
                                    "seconds": float(item.get("time", "0"))})
    result["counts"] = {name: sum(item["status"] == name for item in result["tests"])
                        for name in ("passed", "failed", "skipped")}
    if execution["returncode"] == 0 and result["tests"] and not result["counts"]["failed"]:
        result["status"] = "passed"
    return result


def blind_coverage(spec, cases, blind):
    completed = sum(item.get("status") in ("passed", "failed")
                    and "checks" in item and "execution" in item for item in cases) if blind else 0
    declared = len(spec["cases"]) if blind else 0
    status = ("evaluated" if completed == declared and declared else
              "partially_evaluated" if completed else "not_evaluated")
    return {"status": status, "completed_cases": completed, "declared_cases": declared,
            "scope": "Owner-submitted external cases." if blind else
                     "Owner retains private data outside the coding workspace."}


def acceptance_gates(spec, cases, summaries, mutations, probes, recovery, repeats, tests, integrity, blind):
    def gate(name, status, detail, observed=None):
        return {"target": name, "status": status, "detail": detail, "observed": observed}
    cases_pass = bool(cases) and all(item["status"] == "passed" for item in cases)
    reviewed = spec["mapping_review"]["status"] == "independently_approved"
    acceptance = [item for item in cases if item["classification"] in ("acceptance", "blind")]
    metrics = summaries["overall"]
    failed_accuracy = metrics["fp"] or metrics["fn"] or metrics["severity_errors"] or metrics["duplicate_extra_count"]
    observed_accuracy = (metrics["precision"] is not None and metrics["recall"] is not None
                         and metrics["precision"] >= 0.95 and metrics["recall"] >= 0.95)
    full_case_set = len(cases) == len(spec["cases"])
    financial_prefixes = ("earned_premium.", "paid_loss_to_date.", "case_reserve.", "reported_incurred_loss.", "Financial.")
    numeric_checks = [check for item in acceptance for check in item.get("checks", [])
                      if check["check"].startswith(financial_prefixes)]
    numeric_ok = bool(numeric_checks) and all(item["passed"] for item in numeric_checks) and all("checks" in item for item in acceptance)
    mutation_pass = bool(mutations) and all(item["status"] == "killed" for item in mutations)
    selected_ids = {item["case_id"] for item in cases}
    critical_labels = sum(
        item["severity"] == "blocking" for case in spec["cases"]
        if case["case_id"] in selected_ids for item in case["expected"]["findings"]
    )
    valid_ids = {case["case_id"] for case in spec["cases"] if case["expected"]["exit_code"] in (0, 1)}
    valid_results = [item for item in cases if item["case_id"] in valid_ids]
    valid_covered = valid_ids.issubset(selected_ids) and bool(valid_results)
    valid_ok = all("actual_findings" in item and not any(label["severity"] == "blocking" for label in item["actual_findings"])
                   for item in valid_results)
    pending_detail = "Candidate mapping approval and independently reviewed case composition remain pending."
    blind_complete = blind_coverage(spec, cases, blind)["status"] == "evaluated"
    gates = [
        gate("Golden financial results", "passed" if numeric_ok else "failed" if acceptance else "not_evaluated",
             "Exact cents, signed variances, counts, membership and links on the executed accepted data cases."),
        gate("Critical blocking findings", "failed" if failed_accuracy else "passed" if reviewed and full_case_set and critical_labels else "not_evaluated",
             "Every mapped blocking label and its severity is checked. " + (pending_detail if not reviewed else "Reviewed labels used."),
             {"expected_blocking_labels": critical_labels, "fn": metrics["fn"], "severity_errors": metrics["severity_errors"]}),
        gate("Automatic financial corrections", "passed" if cases and all(item.get("no_automatic_changes") for item in cases) else "failed",
             "Source and derived records are compared on runs without submitted correction approvals."),
        gate("Valid records", "passed" if valid_covered and valid_ok else "failed" if valid_results and not valid_ok else "not_evaluated",
             "Valid boundary and signed-adjustment cases retain their mapped findings and links."),
        gate("Critical mutations", "passed" if mutation_pass and len(mutations) == 8 else "failed" if mutations else "not_evaluated",
             "Eight isolated changes require passing baselines and independent behavior assertion failures."),
        gate("Input integrity", "passed" if integrity else "failed", "Pinned workbook/reference hashes and pre/post execution input hashes."),
        gate("Reproducibility", "passed" if repeats and all(item["status"] == "passed" for item in repeats) else "failed" if repeats else "not_evaluated",
             "Normalized worksheets, full evidence and semantic dataset versions."),
        gate("Detection accuracy", "failed" if failed_accuracy else "passed" if reviewed and full_case_set and observed_accuracy else "not_evaluated",
             pending_detail if not reviewed else "Precision and recall must each reach 95% on the stated evaluated sample.",
             {"candidate_precision": metrics["precision"], "candidate_recall": metrics["recall"],
              "candidate_threshold_met": observed_accuracy}),
        gate("Full software test suite", tests["status"], "Actual pytest execution and per-test JUnit evidence.", tests.get("counts")),
        gate("Correction, approval and recovery", "passed" if probes and recovery and all(item["status"] == "passed" for item in probes) and recovery["status"] == "passed"
             else "failed" if probes else "not_evaluated", "Real CLI approval scenarios and injected publication-failure recovery."),
        gate("Independent evaluation mapping approval", "passed" if reviewed else "not_evaluated", pending_detail),
        gate("Blind evaluation", "passed" if blind_complete and cases_pass else "failed" if blind_complete else "not_evaluated",
             "Owner-run independently held inputs after freezing the candidate." if blind else "No independently held blind dataset has been evaluated."),
        gate("Pending business eligibility", "not_evaluated", "D16/D18 negative paid/reserve/exposure eligibility decisions remain pending."),
        gate("AI output validation and productivity", "not_evaluated", "Future required AI integration and matched-workflow benchmarking."),
    ]
    return gates


def evaluate(spec, spec_path, data_root, output, options):
    started_clock = time.perf_counter()
    output.mkdir(parents=True, exist_ok=False)
    (output / "evaluation_spec.json").write_bytes(spec_path.read_bytes())
    before = source_snapshot()
    started = datetime.now(timezone.utc).isoformat()
    references = []
    for item in spec.get("references", []):
        path = (data_root / item["path"]).resolve()
        if not path.is_relative_to(data_root.resolve()):
            raise ValueError("Reference paths must stay inside the explicit data root.")
        references.append({**item, "actual_sha256": file_hash(path), "path": str(path)})
    definitions = {item["case_id"]: item for item in spec["cases"]}
    selected = [item for item in spec["cases"] if not options.case or item["case_id"] in options.case]
    if not selected or any(name not in definitions for name in options.case):
        raise ValueError("Unknown or empty case selection.")
    runs, results = {}, []
    for case in selected:
        print(f"Evaluating {case['case_id']}", flush=True)
        result, run, extras = run_case(spec, case, data_root, output / "cases" / case["case_id"])
        results.append(result)
        if run is not None:
            runs[case["case_id"]] = run, extras
    probes, mutations, repeats, recovery = [], [], [], None
    tests = {"status": "not_evaluated", "reason": "Case-only or private blind execution.", "tests": []}
    if not options.cases_only and not options.blind:
        for probe in spec.get("probes", []):
            print(f"Checking {probe['probe_id']}", flush=True)
            probes.append(run_probe(spec, probe, definitions[probe["case_id"]], data_root, output / "probes" / probe["probe_id"]))
        if "golden" in definitions:
            recovery = run_failure_recovery(definitions["golden"], data_root, output / "failure_recovery")
        for name in spec.get("reproducibility_cases", []):
            if name in runs:
                run, extras = runs[name]
                repeats.append(reproducibility(definitions[name], data_root, output / "repeated" / name, run, extras))
        approved_mutations = json.loads(DEFAULT_SPEC.read_text(encoding="utf-8"))["mutations"]
        if spec.get("mutations", []) != approved_mutations:
            raise ValueError("Executable mutation edits must match the versioned repository specification.")
        for mutation in spec["mutations"]:
            print(f"Mutating {mutation['mutation_id']}", flush=True)
            mutations.append(run_mutation(spec, mutation, definitions[mutation["case_id"]], data_root,
                                          output / "mutations" / mutation["mutation_id"]))
        print("Running the full software test suite", flush=True)
        tests = test_suite(output / "tests")
        tests["required_checks"] = [
            {"function": name,
             "passed": any(item["name"].split("[", 1)[0] == name and item["status"] == "passed"
                           for item in tests["tests"]),
             "executions": sum(item["name"].split("[", 1)[0] == name for item in tests["tests"])}
            for name in spec.get("required_test_functions", [])
        ]
        if not all(item["passed"] for item in tests["required_checks"]):
            tests["status"] = "failed"
    after = source_snapshot()
    references_preserved = all(item["sha256"] == item["actual_sha256"] == file_hash(item["path"]) for item in references)
    input_integrity = all(item.get("execution", {}).get("inputs_preserved", False) for item in results)
    integrity = references_preserved and input_integrity and before == after and file_hash(spec_path) == file_hash(output / "evaluation_spec.json")
    summaries = {"overall": aggregate(results, spec["rule_catalog"])}
    for name in ("development", "acceptance", "blind"):
        summaries[name] = aggregate([item for item in results if item["classification"] == name], spec["rule_catalog"])
    gates = acceptance_gates(spec, results, summaries, mutations, probes, recovery, repeats, tests, integrity, options.blind)
    failed = any(item["status"] == "failed" for item in gates) or any(item["status"] != "passed" for item in results)
    pending = any(item["status"] == "not_evaluated" for item in gates)
    try:
        git_head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        git_dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    except (OSError, subprocess.CalledProcessError):
        git_head, git_dirty = None, []
    report = {
        "report_version": 1, "specification_id": spec["specification_id"],
        "specification_sha256": file_hash(output / "evaluation_spec.json"),
        "mapping_review": spec["mapping_review"], "started_at": started,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": time.perf_counter() - started_clock,
        "software": {**before, "git_head": git_head, "git_dirty": bool(git_dirty), "working_changes": git_dirty},
        "environment": {"python": sys.version, "platform": platform.platform(), "executable": sys.executable,
                        "openpyxl": version("openpyxl"), "pytest": version("pytest")},
        "command": [sys.executable, str(ROOT / "scripts" / "evaluate.py"), *sys.argv[1:]],
        "references": references, "source_integrity": integrity,
        "cases": results, "metrics": summaries, "probes": probes, "failure_recovery": recovery,
        "dataset_sizes": {
            cohort: {
                "cases": sum(item["classification"] == cohort for item in results),
                "physical_rows": {
                    role: sum(item.get("actual_input_sizes", {}).get(role, 0) for item in results if item["classification"] == cohort)
                    for role in ("Policies", "Claims", "Controls")
                },
            } for cohort in ("development", "acceptance", "blind")
        },
        "reproducibility": repeats, "mutations": mutations,
        "mutation_counts": {name: sum(item["status"] == name for item in mutations)
                            for name in ("killed", "survived", "execution_error", "baseline_failed", "equivalent")},
        "test_suite": tests, "acceptance_targets": gates,
        "blind_evaluation": blind_coverage(spec, results, options.blind),
        "scope_limits": [
            "Accuracy is limited to the executed cases and their declared finding mix.",
            "New rule/record mappings remain candidates until independently reviewed.",
            "Development and acceptance cases reuse some source records and are not independent random samples.",
            "Downstream findings share causes; primary and downstream metrics are reported separately.",
            "Blind results, business eligibility decisions, AI verification and productivity remain separate gates.",
        ],
        "status": "failed" if failed else "pending" if pending else "passed",
    }
    return report
