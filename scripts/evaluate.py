"""Run the versioned real-application evaluation and publish its evidence."""

import argparse
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from evaluation.html_report import publish
from evaluation.runner import DEFAULT_SPEC, evaluate, load_spec, source_snapshot


class EvaluationParser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(3, f"Evaluation arguments: {message}\n")


def main(argv=None):
    parser = EvaluationParser(description=__doc__)
    parser.add_argument("--spec", type=Path, default=DEFAULT_SPEC)
    parser.add_argument("--data-root", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--case", action="append", default=[])
    parser.add_argument("--cases-only", action="store_true", help="Limited case execution with other gates not evaluated.")
    parser.add_argument("--fingerprint", action="store_true", help="Print the exact candidate code fingerprint.")
    parser.add_argument("--frozen-version")
    parser.add_argument("--blind", action="store_true")
    args = parser.parse_args(argv)
    try:
        fingerprint = source_snapshot()["candidate_version"]
        if args.fingerprint:
            print(fingerprint)
            return 0
        if args.output_dir is None:
            parser.error("--output-dir is required for evaluation.")
        if args.frozen_version is not None and args.frozen_version != fingerprint:
            raise ValueError("The frozen candidate version differs. No evaluation data was read.")
        if args.blind:
            if args.frozen_version is None or args.data_root is None:
                raise ValueError("Blind evaluation requires --frozen-version and --data-root.")
            for path in (args.spec, args.data_root, args.output_dir):
                if path.resolve().is_relative_to(ROOT):
                    raise ValueError("Blind specification, data and output must remain outside the coding workspace.")
        spec = load_spec(args.spec.resolve())
        if args.blind:
            review = spec["mapping_review"]
            if spec.get("evaluation_kind") != "blind" or review.get("status") != "independently_approved":
                raise ValueError("Blind data requires independently approved external expectations.")
            if not all(isinstance(review.get(name), str) and review[name].strip()
                       for name in ("reviewer", "reviewed_at", "evidence_ref")):
                raise ValueError("Independent blind-reference review metadata is incomplete.")
            if any(item["classification"] != "blind" for item in spec["cases"]):
                raise ValueError("Blind cases require explicit blind classification.")
            args.cases_only = True
        data_root = args.data_root.resolve() if args.data_root else (ROOT / spec["data_root"]).resolve()
        output = args.output_dir.resolve()
        report = evaluate(spec, args.spec.resolve(), data_root, output, args)
        publish(report, output)
        print(f"Validation report written to {output / 'Validation_Report.html'}")
        overall = report["metrics"]["overall"]
        print(f"Candidate labels TP {overall['tp']}, FP {overall['fp']}, FN {overall['fn']}.")
        print(f"Evaluation gates {report['status']}.")
        return {"passed": 0, "pending": 1, "failed": 2}[report["status"]]
    except (OSError, ValueError, KeyError) as error:
        print(f"Evaluation could not complete: {error}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
