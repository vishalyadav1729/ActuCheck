"""Offline HTML presentation of actual evaluation evidence."""

import html
import json


def escaped(value):
    if value is None:
        return "—"
    if isinstance(value, (dict, list)):
        value = json.dumps(value, ensure_ascii=False, indent=2)
    return html.escape(str(value))


def table(headers, rows):
    return (
        "<table><thead><tr>" + "".join(f"<th>{escaped(value)}</th>" for value in headers)
        + "</tr></thead><tbody>"
        + "".join("<tr>" + "".join(f"<td>{escaped(value)}</td>" for value in row) + "</tr>" for row in rows)
        + "</tbody></table>"
    )


def ratio(item, name):
    numerator, denominator = item[name + "_numerator"], item[name + "_denominator"]
    value = item[name]
    return f"undefined ({numerator}/{denominator})" if value is None else f"{100 * value:.2f}% ({numerator}/{denominator})"


def render(report):
    overall = report["metrics"]["overall"]
    body = [
        "<h1>ActuCheck validation report</h1>",
        f"<p class='status'>Evaluation gates {escaped(report['status'])}</p>",
        "<p>Finding metrics measure agreement with the versioned candidate labels on the executed cases. "
        "Independent mapping approval and blind evaluation are separate gates.</p>",
        "<h2>Acceptance targets</h2>",
        table(("Target", "Status", "Evidence and limits"), [
            (item["target"], item["status"], item["detail"]) for item in report["acceptance_targets"]
        ]),
        "<h2>Software and reference identity</h2>",
        table(("Item", "Value"), [
            ("Candidate fingerprint", report["software"]["candidate_version"]),
            ("Application fingerprint", report["software"]["application_version"]),
            ("Git HEAD", report["software"]["git_head"]),
            ("Uncommitted changes", report["software"]["git_dirty"]),
            ("Specification", report["specification_id"]),
            ("Specification SHA-256", report["specification_sha256"]),
            ("Mapping review", report["mapping_review"]["status"]),
            ("Source and input integrity", report["source_integrity"]),
            ("Started UTC", report["started_at"]), ("Finished UTC", report["finished_at"]),
            ("Elapsed seconds", report["elapsed_seconds"]),
            ("Environment", report["environment"]), ("Evaluation command", report["command"]),
        ]),
        "<h2>Case scope</h2>",
        table(("Case", "Cohort", "Policy rows", "Claim rows", "Control rows", "Result"), [
            (item["case_id"], item["classification"], item["dataset_sizes"]["Policies"],
             item["dataset_sizes"]["Claims"], item["dataset_sizes"]["Controls"], item["status"])
            for item in report["cases"]
        ]),
        "<p>Sizes count each case execution. Some cases reuse the same source records. "
        "They form a constructed sample with a declared rule mix.</p>",
        table(("Cohort", "Cases", "Executed physical rows"), [
            (name, item["cases"], item["physical_rows"]) for name, item in report["dataset_sizes"].items()
        ]),
        "<h2>Candidate finding agreement</h2>",
        table(("Cohort", "TP", "FP", "FN", "Precision", "Recall", "Severity errors", "Extra emissions"), [
            (name, item["tp"], item["fp"], item["fn"], ratio(item, "precision"), ratio(item, "recall"),
             item["severity_errors"], item["duplicate_extra_count"])
            for name, item in report["metrics"].items() if name != "blind" or item["completed_cases"]
        ]),
        table(("Finding stage", "TP", "FP", "FN", "Precision", "Recall"), [
            (name, item["tp"], item["fp"], item["fn"], ratio(item, "precision"), ratio(item, "recall"))
            for name, item in overall["by_stage"].items()
        ]),
        f"<p>Expected positive coverage spans {overall['expected_rules_covered']} of "
        f"{overall['catalog_rules']} catalog rules. Zero-denominator rows preserve undefined metrics. "
        "Additional rules are exercised by software tests and approval/failure probes.</p>",
        table(("Rule", "TP", "FP", "FN", "Precision", "Recall"), [
            (name, item["tp"], item["fp"], item["fn"], ratio(item, "precision"), ratio(item, "recall"))
            for name, item in overall["by_rule"].items()
        ]),
        "<h2>Exact comparisons and finding differences</h2>",
    ]
    for case in report["cases"]:
        body.append(f"<details><summary>{escaped(case['case_id'])} — {escaped(case['status'])}</summary>")
        if "error" in case:
            body.append(f"<pre>{escaped(case['error'])}</pre>")
        else:
            body.append(table(("Metric", "Expected", "Actual"), [
                (item["metric"], item["expected"], item["actual"]) for item in case["financial_comparisons"]
            ]))
            body.append(table(("Population", "Expected", "Actual"), [
                (item["metric"], item["expected"], item["actual"]) for item in case["population_comparisons"]
            ]))
            body.append(table(("Check", "Expected", "Actual", "Passed"), [
                (item["check"], item["expected"], item["actual"], item["passed"])
                for item in case["checks"]
                if item["check"] in ("coverage_links", "policy_membership", "claim_membership") or not item["passed"]
            ]))
            defects = case["detection"]
            body.append(table(("Finding evidence", "Details"), [
                ("False positives", defects["false_positives"]), ("False negatives", defects["false_negatives"]),
                ("Severity errors", defects["severity_errors"]),
                ("Duplicate emissions", defects["duplicate_emissions"]),
                ("Affected-record errors", defects["related_record_errors"]),
            ]))
            body.append(f"<p><a href='cases/{escaped(case['case_id'])}/run/Exception_Report.xlsx'>Exception workbook</a> · "
                        f"<a href='cases/{escaped(case['case_id'])}/run/Reconciliation_Report.xlsx'>Reconciliation workbook</a></p>")
        body.append("</details>")
    body.extend([
        "<h2>Mutation verification</h2>",
        table(("Outcome", "Count"), report["mutation_counts"].items()),
        table(("Mutation", "Behavior", "Baseline", "Outcome", "Independent oracle evidence"), [
            (item["mutation_id"], item["name"],
             all(check["passed"] for check in item.get("baseline", {}).get("checks", []))
             if item.get("baseline") else "unavailable",
             item["status"], item.get("oracle_checks", item.get("error")))
            for item in report["mutations"]
        ]),
        "<p>A surviving selected oracle does not establish equivalence. Equivalent mutations require "
        "independent justification. Execution errors and baseline failures are separate outcomes.</p>",
        "<h2>Corrections, approval and recovery</h2>",
        table(("Probe", "Status", "Checks"), [
            (item["probe_id"], item["status"], item.get("checks", item.get("error"))) for item in report["probes"]
        ]),
        f"<pre>{escaped(report['failure_recovery'])}</pre>",
        "<h2>Reproducibility</h2>",
        table(("Case", "Status", "Checks", "Excluded metadata"), [
            (item["case_id"], item["status"], item.get("checks", item.get("error")),
             item.get("excluded_metadata")) for item in report["reproducibility"]
        ]),
        "<h2>Full software tests</h2>",
        table(("Item", "Value"), [
            ("Status", report["test_suite"]["status"]),
            ("Counts", report["test_suite"].get("counts")),
            ("Command", report["test_suite"].get("execution", {}).get("command")),
            ("Seconds", report["test_suite"].get("execution", {}).get("elapsed_seconds")),
        ]),
        table(("Required behavior test", "Passed", "Executions"), [
            (item["function"], item["passed"], item["executions"])
            for item in report["test_suite"].get("required_checks", [])
        ]),
        "<p>Per-test outcomes and commands are retained in results.json and tests/pytest.xml.</p>",
        "<h2>Input and reference hashes</h2>",
        table(("Reference", "Expected SHA-256", "Observed SHA-256"), [
            (item["path"], item["sha256"], item["actual_sha256"]) for item in report["references"]
        ]),
        table(("Case", "Input role", "Before", "After"), [
            (case["case_id"], role, digest, case["execution"]["input_hashes_after"].get(role))
            for case in report["cases"] if "execution" in case
            for role, digest in case["execution"]["input_hashes_before"].items()
        ]),
        "<h2>Blind evaluation and outstanding decisions</h2>",
        f"<pre>{escaped(report['blind_evaluation'])}</pre>",
        "<ul>" + "".join(f"<li>{escaped(item)}</li>" for item in report["scope_limits"]) + "</ul>",
        "<p>D16/D18 eligibility for negative cumulative paid, negative ending reserves and negative exposure "
        "remains pending owner decision. AI validation and productivity benchmarking belong to later phases.</p>",
    ])
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>ActuCheck validation report</title><style>"
        "body{font:16px/1.55 system-ui,sans-serif;color:#17283a;background:#f6f8fb;margin:0}"
        "main{max-width:1240px;margin:auto;padding:40px 24px}h1{font-size:36px;line-height:1.2}"
        "h2{margin-top:38px}table{border-collapse:collapse;width:100%;background:white;margin:16px 0}"
        "th,td{text-align:left;vertical-align:top;padding:10px 12px;border:1px solid #dce3ec;"
        "overflow-wrap:anywhere;white-space:pre-wrap;font-size:14px}th{background:#e9eff6}"
        "summary{cursor:pointer;font-weight:650;padding:12px 0}details{border-bottom:1px solid #dce3ec}"
        "pre{white-space:pre-wrap;overflow-wrap:anywhere;padding:16px;background:#e9eff6;font-size:13px}"
        ".status{font-size:21px;font-weight:650;color:#865a12}a{color:#154d91}"
        "</style></head><body><main>" + "".join(body) + "</main></body></html>"
    )


def publish(report, directory):
    from .application import file_hash
    from .runner import write_json
    write_json(directory / "results.json", report)
    temporary = directory / ".Validation_Report.html"
    temporary.write_text(render(report), encoding="utf-8")
    temporary.replace(directory / "Validation_Report.html")
    write_json(directory / "evaluation_receipt.json", {
        "processing_status": "completed", "evaluation_status": report["status"],
        "candidate_version": report["software"]["candidate_version"],
        "specification_sha256": report["specification_sha256"],
        "artifacts": {name: file_hash(directory / name) for name in ("results.json", "Validation_Report.html", "evaluation_spec.json")},
    })
