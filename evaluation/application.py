"""Execute the real application and compare its published evidence independently."""

import json
import os
import subprocess
import sys
import time
from contextlib import closing
from hashlib import sha256
from pathlib import Path

from openpyxl import load_workbook

from .metrics import compare_findings


ROLES = ("Policies", "Claims", "Controls")
REPORTS = ("Exception_Report.xlsx", "Reconciliation_Report.xlsx", "Cleaned_Policies.xlsx",
           "Cleaned_Claims.xlsx", "Audit_Trail.xlsx")


def file_hash(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def json_text(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def worksheet_rows(path):
    with closing(load_workbook(path, read_only=True, data_only=False)) as workbook:
        result = {}
        for sheet in workbook:
            rows = list(sheet.values)
            if not rows or len(set(rows[0])) != len(rows[0]):
                raise ValueError(f"Invalid report headers in {path.name}/{sheet.title}.")
            result[sheet.title] = [dict(zip(rows[0], row, strict=True)) for row in rows[1:]]
            if any(cell.data_type == "f" for row in sheet for cell in row):
                raise ValueError(f"An active spreadsheet formula was exported in {path.name}/{sheet.title}.")
        return result


def read_bundle(directory):
    receipt = json.loads((directory / "run_receipt.json").read_text(encoding="utf-8"))
    if receipt.get("processing_status") != "completed":
        raise ValueError("The application did not publish a completed processing receipt.")
    required = {*REPORTS, "evidence.json"}
    if set(receipt["artifacts"]) != required:
        raise ValueError("The published artifact set is incomplete.")
    for name, expected in receipt["artifacts"].items():
        if Path(name).name != name or file_hash(directory / name) != expected:
            raise ValueError(f"Published artifact hash mismatch for {name}.")
    return {
        "receipt": receipt,
        "evidence": json.loads((directory / "evidence.json").read_text(encoding="utf-8")),
        "tables": {name: worksheet_rows(directory / name) for name in REPORTS},
    }


def execute(command, cwd, log_directory, timeout=180):
    log_directory.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    try:
        completed = subprocess.run(command, cwd=cwd, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=timeout,
                                   env={**os.environ, "PYTHONUTF8": "1"})
        result = {"command": command, "cwd": str(cwd), "returncode": completed.returncode,
                  "elapsed_seconds": time.perf_counter() - start}
        stdout, stderr = completed.stdout, completed.stderr
    except (OSError, subprocess.TimeoutExpired) as error:
        result = {"command": command, "cwd": str(cwd), "returncode": None,
                  "elapsed_seconds": time.perf_counter() - start, "execution_error": str(error)}
        stdout, stderr = "", str(error)
    (log_directory / "stdout.txt").write_text(stdout, encoding="utf-8")
    (log_directory / "stderr.txt").write_text(stderr, encoding="utf-8")
    result["stdout_log"] = str(log_directory / "stdout.txt")
    result["stderr_log"] = str(log_directory / "stderr.txt")
    return result


def case_paths(case, data_root):
    directory = (data_root / case["data_directory"]).resolve()
    paths = {
        role: (directory / case.get("workbooks", {}).get(role, role + ".xlsx")).resolve()
        for role in ROLES
    }
    if any(not path.is_relative_to(data_root.resolve()) for path in paths.values()):
        raise ValueError("Case workbook paths must stay inside the explicit data root.")
    return paths


def command_for(case, paths, output, extras=(), fault=False):
    command = [sys.executable, "-m", "evaluation.fault_probe" if fault else "src.actucheck"]
    for role, path in paths.items():
        command += ["--" + role.lower(), str(path), "--" + role.lower() + "-sheet",
                    case.get("worksheets", {}).get(role, role)]
    command += ["--portfolio", case["portfolio"], "--month", case.get("month", "2025-01"),
                "--reconcile", "--output-dir", str(output), *extras]
    return command


def run_application(case, data_root, workspace, code_root, extras=(), fault=False):
    paths = case_paths(case, data_root)
    before = {role: file_hash(path) if path.is_file() else None for role, path in paths.items()}
    if before != case["input_sha256"]:
        raise ValueError("Input bytes differ from the frozen evaluation specification.")
    output = workspace / "run"
    result = execute(command_for(case, paths, output, extras, fault), code_root, workspace / "logs")
    result["input_hashes_before"] = before
    result["input_hashes_after"] = {role: file_hash(path) if path.is_file() else None for role, path in paths.items()}
    result["inputs_preserved"] = result["input_hashes_before"] == result["input_hashes_after"]
    result["output_directory"] = str(output)
    if result["returncode"] in (0, 1, 2):
        result["bundle"] = read_bundle(output)
    return result


def record_index(evidence):
    return {
        (item["source"]["role"], item["source"]["sha256"], item["source"]["worksheet"], item["source"]["row"]): item
        for item in evidence["records"]
    }


def source_record(source, index, value=None):
    record = index.get((source["role"], source["sha256"], source["worksheet"], source["row"]))
    if record:
        values = {**record["raw"], **record["values"]}
        if source["role"] == "Policies":
            return [values.get("policy_id"), values.get("term_id")]
        if source["role"] == "Claims":
            return values.get("claim_id")
        return values.get("metric")
    if source["field"] == "claim_ids" and isinstance(value, list) and len(value) == 1:
        return value[0]
    if source["field"] == "policy_terms":
        return value
    return source["field"]


def affected_records(sources, index):
    records = {}
    for source in sources:
        item = {"role": source["role"], "worksheet": source["worksheet"], "row": source["row"],
                "record": source_record(source, index)}
        records[json_text(item)] = item
    return [records[key] for key in sorted(records)]


def actual_findings(bundle):
    exported = bundle["tables"]["Exception_Report.xlsx"]["Findings"]
    evidence = bundle["evidence"]
    if len(exported) != len(evidence["findings"]):
        raise ValueError("Finding counts disagree between XLSX and JSON exports.")
    index = record_index(evidence)
    labels = []
    for row, item in zip(exported, evidence["findings"], strict=True):
        source = item["source"]
        actual = (row["rule_id"], row["severity"], row["workbook_role"], row["worksheet"] or "",
                  row["excel_row"] or 0, row["field"] or "")
        recorded = (item["rule_id"], item["severity"], source["role"], source["worksheet"],
                    source["row"], source["field"])
        if actual != recorded or (row["sha256"] or "") != source["sha256"]:
            raise ValueError("Finding source or severity disagrees between XLSX and JSON exports.")
        full = json.dumps(item["related_sources"], ensure_ascii=False, sort_keys=True)
        exported_related = row["related_sources"]
        if exported_related.endswith(" [full value in evidence.json]"):
            if not full.startswith(exported_related.split(" [full value in evidence.json]")[0]):
                raise ValueError("Truncated related-source preview differs from full evidence.")
        elif json.loads(exported_related) != item["related_sources"]:
            raise ValueError("Related source references disagree between exports.")
        labels.append({
            "rule_id": item["rule_id"], "severity": item["severity"], "role": source["role"],
            "worksheet": source["worksheet"], "row": source["row"], "field": source["field"],
            "record": source_record(source, index, item["source_value"]),
            "related_records": affected_records(item["related_sources"], index),
        })
    return labels


def integer_cell(value):
    if value is None or type(value) is int:
        return value
    if isinstance(value, str) and value.lstrip("-").isdigit():
        return int(value)
    raise ValueError(f"Expected an exact integer cell, received {value!r}.")


def check_value(checks, name, expected, actual):
    checks.append({"check": name, "expected": expected, "actual": actual, "passed": expected == actual})


def compare_case(case, run):
    if "bundle" not in run:
        raise ValueError("The CLI did not publish a usable report bundle.")
    bundle = run["bundle"]
    expected = case["expected"]
    checks = []
    check_value(checks, "exit_code", expected["exit_code"], run["returncode"])
    check_value(checks, "dataset_status", expected["dataset_status"], bundle["receipt"]["dataset_status"])
    check_value(checks, "inputs_preserved", True, run["inputs_preserved"])
    for row in bundle["tables"]["Exception_Report.xlsx"]["Inputs"]:
        role = row["workbook_role"]
        check_value(checks, f"{role}.physical_rows", case["input_counts"][role], row["data_rows_read"])
        check_value(checks, f"{role}.input_hash", case["input_sha256"][role], row["sha256"])
    records = bundle["evidence"]["records"]
    policies = [item for item in records if item["source"]["role"] == "Policies"]
    claims = [item for item in records if item["source"]["role"] == "Claims"]
    policy_keys = sorted(
        [item["values"]["policy_id"], item["values"]["term_id"]] for item in policies
        if "policy_id" in item["values"] and "term_id" in item["values"]
    )
    claim_ids = sorted({item["values"]["claim_id"] for item in claims if "claim_id" in item["values"]})
    check_value(checks, "policy_membership", sorted(expected["policy_terms"]), policy_keys)
    check_value(checks, "claim_membership", sorted(expected["claim_ids"]), claim_ids)
    link_fields = ("claim_row", "claim_id", "policy_id", "term_id", "link_status", "policy_row")
    links = [{name: row[name] for name in link_fields}
             for row in bundle["tables"]["Exception_Report.xlsx"]["Claim_Links"]]
    check_value(checks, "coverage_links", expected["links"], links)
    reconciliation = bundle["tables"]["Reconciliation_Report.xlsx"]
    for sheet_name, expectation_key, key in (("Financial", "financial", "metric"), ("Population", "populations", "metric")):
        actual = {row[key]: row for row in reconciliation[sheet_name]}
        check_value(checks, f"{sheet_name}.metrics", sorted(expected[expectation_key]), sorted(actual))
        for metric, fields in expected[expectation_key].items():
            for name, value in fields.items():
                supplied = actual.get(metric, {}).get(name)
                if name.endswith("_cents") or name in (
                    "input_physical_rows", "active_physical_rows", "observed_distinct_count",
                    "control_count", "verified_count", "variance", "raw_count_variance",
                ):
                    supplied = integer_cell(supplied)
                elif name in ("missing_ids", "unexpected_ids"):
                    supplied = json.loads(supplied)
                check_value(checks, f"{metric}.{name}", value, supplied)
    labels = actual_findings(bundle)
    detection = compare_findings(expected["findings"], labels)
    passed = all(item["passed"] for item in checks) and not any((
        detection["fp"], detection["fn"], detection["severity_errors"],
        detection["duplicate_extra_count"], detection["related_record_errors"],
    ))
    return {"case_id": case["case_id"], "classification": case["classification"],
            "status": "passed" if passed else "failed", "checks": checks,
            "detection": detection, "actual_findings": labels,
            "financial_comparisons": [{"metric": row["metric"], "expected": expected["financial"][row["metric"]],
                                      "actual": row} for row in reconciliation["Financial"]],
            "population_comparisons": [{"metric": row["metric"], "expected": expected["populations"][row["metric"]],
                                       "actual": row} for row in reconciliation["Population"]]}


def check_oracles(bundle, oracles):
    checks = []
    for index, oracle in enumerate(oracles, start=1):
        kind = oracle["kind"]
        if kind == "receipt":
            actual = bundle["receipt"][oracle["field"]]
        elif kind == "finding":
            actual = any(row["rule_id"] == oracle["rule_id"]
                         for row in bundle["tables"]["Exception_Report.xlsx"]["Findings"])
        else:
            rows = bundle["tables"][oracle["file"]][oracle["sheet"]]
            match = oracle.get("match", {})
            selected = [row for row in rows if all(row.get(key) == value for key, value in match.items())]
            if kind == "row_count":
                actual = len(selected)
            elif kind == "row":
                if len(selected) != 1:
                    actual = {"matching_records": len(selected)}
                else:
                    actual = selected[0][oracle["field"]]
                if len(selected) == 1 and oracle["field"].endswith("_cents"):
                    actual = integer_cell(actual)
            else:
                raise ValueError(f"Unknown behavior oracle {kind}.")
        checks.append({"oracle": index, "expected": oracle["equals"], "actual": actual,
                       "passed": oracle["equals"] == actual})
    return checks
