"""Local AI review commands. Only explicit offline file-response doubles exist."""

import json
import sys
from pathlib import Path

from . import ai_explanations as explanations
from . import ai_mapping as mapping
from .ai_contracts import FileResponseDouble, read_json, write_json
from .ai_workflow import load_draft, save_draft
from .cli import ArgumentParser


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    request = sub.add_parser("mapping-request")
    request.add_argument("--workbook", type=Path, required=True)
    request.add_argument("--role", choices=("Policies", "Claims", "Controls"), required=True)
    request.add_argument("--sheet", required=True)
    request.add_argument("--output", type=Path, required=True)
    request = sub.add_parser("explanation-request")
    request.add_argument("--run-dir", type=Path, required=True)
    request.add_argument("--output", type=Path, required=True)
    for name in ("mapping-draft", "explanation-draft"):
        draft = sub.add_parser(name)
        draft.add_argument("--request", type=Path, required=True)
        draft.add_argument("--response-file", type=Path, required=True, help="Explicit offline test-double response.")
        draft.add_argument("--output-dir", type=Path, required=True)
    for name in ("mapping-review", "explanation-review"):
        review = sub.add_parser(name)
        review.add_argument("--draft-dir", type=Path, required=True)
        review.add_argument("--review-file", type=Path, required=True)
        review.add_argument("--output-dir", type=Path, required=True)
        if name == "mapping-review":
            review.add_argument("--workbook", type=Path, required=True)
            review.add_argument("--sheet", required=True)
        else:
            review.add_argument("--run-dir", type=Path, required=True)
    inspect = sub.add_parser("inspect")
    inspect.add_argument("--draft-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "mapping-request":
            write_json(args.output, mapping.mapping_request(mapping.schema_from_workbook(args.workbook, args.role, args.sheet)))
        elif args.command == "explanation-request":
            write_json(args.output, explanations.explanation_request(args.run_dir))
        elif args.command.endswith("-draft"):
            request = read_json(args.request)
            if request["kind"] != args.command.replace("-draft", "_request"):
                raise ValueError("Request kind differs from the selected command.")
            draft = save_draft(args.output_dir, request, FileResponseDouble(args.response_file))
            print("Draft awaiting human review; offline workflow test; live AI quality not evaluated.")
            return 1 if draft["response_valid"] else 2
        elif args.command == "inspect":
            print(json.dumps(load_draft(args.draft_dir), ensure_ascii=True, indent=2))
            return 1
        else:
            draft, review = load_draft(args.draft_dir), read_json(args.review_file)
            args.output_dir.mkdir(parents=True, exist_ok=False)
            write_json(args.output_dir / "submitted_review.json", {"draft": draft, "review": review})
            try:
                if args.command == "mapping-review":
                    role = draft["request"]["source_schema"]["workbook_role"]
                    result = mapping.approve_mapping(draft, review, mapping.schema_from_workbook(args.workbook, role, args.sheet))
                    if result is not None:
                        write_json(args.output_dir / "approved_mapping.json", result)
                else:
                    result = explanations.approve_explanation(draft, review, explanations.explanation_request(args.run_dir))
                    write_json(args.output_dir / "explanation_decision.json", result)
                write_json(args.output_dir / "review_outcome.json", {"decision": review["decision"], "status": "recorded",
                                                                  "dataset_release_approval": False})
            except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
                write_json(args.output_dir / "review_outcome.json", {"status": "rejected_submission", "error": str(error)})
                raise
        return 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError, UnicodeError) as error:
        print("Local AI workflow could not complete: " + json.dumps(str(error), ensure_ascii=True), file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
