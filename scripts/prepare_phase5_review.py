"""Prepare a complete local Phase 5 review book, without any API call or decision."""

from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from evaluation.ai_human_review import prepare_human_review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    directory = ROOT / "runs/phase5-shared-budget"
    protected = {name: (directory / name).read_bytes() for name in
                 ("budget.json", "budget_checkpoint.json", "budget_controls.json", "budget_halt.json")}
    pack = prepare_human_review(ROOT, args.output_dir)
    if any((directory / name).read_bytes() != original for name, original in protected.items()):
        raise ValueError("Budget evidence changed during preparation; inspect without resetting it.")
    print(json.dumps({"pack": str(args.output_dir.resolve()), "counts": pack["counts"],
        "completed_decisions_carried_forward": pack["existing_completed_decisions"], "pending_items": pack["pending_items"],
        "new_decisions_recorded": 0, "API_calls": 0, "ledger_and_persistent_halt_unchanged": True}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
