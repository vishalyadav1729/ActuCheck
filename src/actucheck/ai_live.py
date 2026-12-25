"""Explicitly authorized live draft creation. No automatic owner approvals."""

import json
from pathlib import Path
import sys

from .ai_contracts import read_json
from .ai_workflow import save_draft
from .cli import ArgumentParser
from .provider_openai import OpenAIResponseProvider


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--packet-dir", type=Path, required=True)
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        provider = OpenAIResponseProvider(args.packet_dir, args.authorization, args.output_dir / "provider")
        draft = save_draft(args.output_dir / "draft", read_json(args.request), provider)
        print("Actual model draft retained; explicit human review is still required.")
        return 1 if draft["response_valid"] else 2
    except Exception as error:
        print(json.dumps({"status": "no_live_draft_completed", "error_type": type(error).__name__,
                          "code": getattr(error, "code", "setup_or_provider_failure")}), file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
