"""Local Phase 2 command."""

import argparse
import calendar
import re
import sys
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

from .intake import read_input
from .linkage import link_claims
from .models import Scope
from .reporting import write_reports
from .validation import validate_inputs


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(3, f"ActuCheck arguments: {message}\n")


def month_scope(portfolio, month):
    if not portfolio.strip():
        raise ValueError("The portfolio label must be nonblank.")
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}", month):
        raise ValueError("The reporting month must use YYYY-MM.")
    start = date.fromisoformat(month + "-01")
    end = start + timedelta(days=calendar.monthrange(start.year, start.month)[1])
    return Scope(portfolio, start, end, end - timedelta(days=1))


@contextmanager
def output_workspace(directory):
    directory.mkdir(parents=True, exist_ok=True)
    lock = directory / ".actucheck.lock"
    lock.open("x").close()
    try:
        for name in ("Exception_Report.xlsx", "evidence.json"):
            if (directory / name).exists():
                raise FileExistsError(f"{directory / name} already exists. Select another output directory.")
        yield
    finally:
        lock.unlink()


def main(argv=None):
    parser = ArgumentParser(description="Validate local synthetic workbooks and report coverage links.")
    for role in ("policies", "claims", "controls"):
        parser.add_argument(f"--{role}", type=Path, required=True)
        parser.add_argument(f"--{role}-sheet", default=role.title())
    parser.add_argument("--portfolio", required=True)
    parser.add_argument("--month", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        scope = month_scope(args.portfolio, args.month)
    except (ValueError, OverflowError) as error:
        parser.error(str(error))
    try:
        with output_workspace(args.output_dir):
            findings = []
            inputs = {
                role: read_input(
                    role, getattr(args, role.lower()), getattr(args, f"{role.lower()}_sheet"), findings,
                ) for role in ("Policies", "Claims", "Controls")
            }
            validate_inputs(inputs, scope, findings)
            links = link_claims(inputs, findings)
            status, counts = write_reports(args.output_dir, scope, inputs, findings, links)
    except (OSError, ValueError) as error:
        print(f"ActuCheck could not complete the run: {error}", file=sys.stderr)
        return 3
    print(f"Exception report written to {args.output_dir / 'Exception_Report.xlsx'}")
    print(f"Validation {status}. Blocking findings {counts['blocking']}. Review findings {counts['review']}.")
    return {"clean": 0, "review_required": 1, "blocked": 2}[status]
