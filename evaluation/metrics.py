"""Finding-level counts preserve undefined denominators and emission defects."""

import json
from collections import Counter, defaultdict


IDENTITY_FIELDS = ("rule_id", "role", "worksheet", "row", "field", "record")


def label_key(label):
    return json.dumps(
        {field: label[field] for field in IDENTITY_FIELDS},
        sort_keys=True, ensure_ascii=False, separators=(",", ":"),
    )


def rates(tp, fp, fn):
    return {
        "tp": tp, "fp": fp, "fn": fn,
        "precision_numerator": tp, "precision_denominator": tp + fp,
        "recall_numerator": tp, "recall_denominator": tp + fn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
    }


def compare_findings(expected, actual):
    expected_by_key = {label_key(item): item for item in expected}
    if len(expected_by_key) != len(expected):
        raise ValueError("Evaluation expectations contain duplicate labels.")
    counts = Counter(label_key(item) for item in actual)
    actual_by_key = {label_key(item): item for item in actual}
    wanted, observed = set(expected_by_key), set(counts)
    true_positive, false_positive, false_negative = wanted & observed, observed - wanted, wanted - observed
    severity_errors = [
        {"label": item, "expected": expected_by_key[label_key(item)]["severity"], "actual": item["severity"]}
        for item in actual if label_key(item) in wanted
        and item["severity"] != expected_by_key[label_key(item)]["severity"]
    ]
    duplicates = [
        {"label": actual_by_key[key], "emissions": count, "extra_emissions": count - 1}
        for key, count in sorted(counts.items()) if count > 1
    ]
    related_errors = []
    for key in sorted(true_positive):
        original, found = expected_by_key[key], actual_by_key[key]
        required = sorted(json.dumps(item, sort_keys=True) for item in original.get("related_records", []))
        supplied = sorted(json.dumps(item, sort_keys=True) for item in found.get("related_records", []))
        if required != supplied:
            related_errors.append({"label": original, "expected": original.get("related_records", []),
                                   "actual": found.get("related_records", [])})
    rule_counts = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    stage_counts = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    for name, keys in (("tp", true_positive), ("fp", false_positive), ("fn", false_negative)):
        for key in keys:
            item = expected_by_key.get(key, actual_by_key.get(key))
            rule_counts[item["rule_id"]][name] += 1
            stage = item.get("stage", "downstream" if item["rule_id"] in ("POP002", "REC002") else "primary")
            stage_counts[stage][name] += 1
    return {
        **rates(len(true_positive), len(false_positive), len(false_negative)),
        "by_rule": {name: rates(**values) for name, values in sorted(rule_counts.items())},
        "by_stage": {name: rates(**values) for name, values in sorted(stage_counts.items())},
        "false_positives": [actual_by_key[key] for key in sorted(false_positive)],
        "false_negatives": [expected_by_key[key] for key in sorted(false_negative)],
        "severity_errors": severity_errors, "duplicate_emissions": duplicates,
        "duplicate_extra_count": sum(item["extra_emissions"] for item in duplicates),
        "related_record_errors": related_errors,
    }


def aggregate(case_results, catalog):
    completed = [item for item in case_results if "detection" in item]
    total = rates(
        sum(item["detection"]["tp"] for item in completed),
        sum(item["detection"]["fp"] for item in completed),
        sum(item["detection"]["fn"] for item in completed),
    )
    by_rule = {}
    rule_ids = sorted({rule["rule_id"] for rule in catalog} | {
        rule_id for item in completed for rule_id in item["detection"]["by_rule"]
    })
    for rule_id in rule_ids:
        values = [item["detection"]["by_rule"].get(rule_id, rates(0, 0, 0)) for item in completed]
        by_rule[rule_id] = rates(
            sum(item["tp"] for item in values), sum(item["fp"] for item in values), sum(item["fn"] for item in values),
        )
    stages = {}
    for stage in ("primary", "downstream"):
        values = [item["detection"]["by_stage"].get(stage, rates(0, 0, 0)) for item in completed]
        stages[stage] = rates(
            sum(item["tp"] for item in values), sum(item["fp"] for item in values), sum(item["fn"] for item in values),
        )
    return {
        **total, "by_rule": by_rule, "by_stage": stages,
        "completed_cases": len(completed),
        "execution_errors": len(case_results) - len(completed),
        "severity_errors": sum(len(item["detection"]["severity_errors"]) for item in completed),
        "duplicate_extra_count": sum(item["detection"]["duplicate_extra_count"] for item in completed),
        "expected_rules_covered": sum(any(item["detection"]["by_rule"].get(rule["rule_id"], {}).get(key, 0)
                                         for item in completed for key in ("tp", "fn")) for rule in catalog),
        "catalog_rules": len(catalog),
    }
